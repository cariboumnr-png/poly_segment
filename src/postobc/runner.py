# =========================================================================== #
#            Copyright © His Majesty the King in right of Ontario,            #
#         as represented by the Minister of Natural Resources, 2026.          #
#                                                                             #
#                      © King's Printer for Ontario, 2026.                    #
#                                                                             #
#       Licensed under the Apache License, Version 2.0 (the 'License');       #
#          you may not use this file except in compliance with the            #
#                                  License.                                   #
#                  You may obtain a copy of the License at:                   #
#                                                                             #
#                  http://www.apache.org/licenses/LICENSE-2.0                 #
#                                                                             #
#    Unless required by applicable law or agreed to in writing, software      #
#     distributed under the License is distributed on an 'AS IS' BASIS,       #
#      WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or        #
#                                   implied.                                  #
#       See the License for the specific language governing permissions       #
#                       and limitations under the License.                    #
# =========================================================================== #

'''
Unified pipeline stage execution runner for postobc.

Provides a single surface-agnostic dispatcher (`run_stage`) returning
a structured `RunResult` for CLI, local notebooks, and programmatic use.

Public APIs:
    - `RunResult`: Immutable execution summary and artifact container.
    - `configure_logging`: Configure loggers for CLI or notebook runs.
    - `run_stage`: Validate configuration and run a pipeline stage.
'''

# standard imports
import dataclasses
import logging
import os
import pathlib
import sys
import time
import typing
# local imports
import postobc.configs as configs

LOGGER = logging.getLogger("postobc")

_PACKAGE_LOGGER_NAMES: tuple[str, ...] = (
    "postobc",
    "post_obc_neighbour_analysis",
    "poly_segment_merge",
    "poly_segment_sweep",
    "poly_segment_visualize",
)


# ----- public dataclasses
# pylint: disable=too-many-instance-attributes
@dataclasses.dataclass(frozen=True, slots=True)
class RunResult:
    '''Immutable container for pipeline stage execution outputs.'''
    stage: str
    config: configs.RootConfig
    stage1_dataset: pathlib.Path | None = None
    stage2_dataset: pathlib.Path | None = None
    merged_gdf: typing.Any = None
    sweep_report: dict[str, typing.Any] | None = None
    output_image: pathlib.Path | None = None
    output_html: pathlib.Path | None = None
    summary_json: pathlib.Path | None = None
    elapsed_seconds: float = 0.0

    def to_summary_dict(self) -> dict[str, typing.Any]:
        '''
        Serialize execution metrics and artifact paths to a dictionary.

        Returns:
            dict[str, typing.Any]:
                JSON-serializable execution summary dictionary.
        '''
        summary: dict[str, typing.Any] = {
            "stage": self.stage,
            "mu": self.config.common.mu,
            "output_format": self.config.common.output_format,
            "elapsed_seconds": self.elapsed_seconds,
            "stage1_dataset": (
                str(self.stage1_dataset) if self.stage1_dataset else None
            ),
            "stage2_dataset": (
                str(self.stage2_dataset) if self.stage2_dataset else None
            ),
            "output_image": (
                str(self.output_image) if self.output_image else None
            ),
            "output_html": (
                str(self.output_html) if self.output_html else None
            ),
            "summary_json": (
                str(self.summary_json) if self.summary_json else None
            ),
        }

        if self.merged_gdf is not None and hasattr(self.merged_gdf, "geometry"):
            total_ha = float(self.merged_gdf.geometry.area.sum() / 10_000.0)
            mean_ha = (
                float(self.merged_gdf.geometry.area.mean() / 10_000.0)
                if not self.merged_gdf.empty
                else 0.0
            )
            summary["polygon_count"] = len(self.merged_gdf)
            summary["total_area_ha"] = round(total_ha, 3)
            summary["mean_stand_area_ha"] = round(mean_ha, 3)

        if self.sweep_report is not None:
            trials = self.sweep_report.get("summary")
            if isinstance(trials, list):
                summary["total_trials"] = len(trials)
                summary["trials"] = trials
            else:
                trial_map = self.sweep_report.get("trials")
                if isinstance(trial_map, dict):
                    summary["total_trials"] = len(trial_map)

        return summary


# ----- public functions
def configure_logging(
    verbose: bool = False,
    *,
    force_stdout: bool = False,
) -> None:
    '''
    Configure logging handlers for CLI or interactive notebook runs.

    When ``force_stdout`` is True, package loggers are wired directly to
    a single stdout ``StreamHandler`` without propagating duplicate
    lines across repeated notebook cell executions.

    Args:
        verbose:
            Whether to enable debug-level logging.
        force_stdout:
            Whether to bind clean stdout handlers for notebook cells.
    '''
    level = logging.DEBUG if verbose else logging.INFO
    formatter = logging.Formatter(
        fmt="%(asctime)s %(levelname)s [%(name)s]: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    if not force_stdout:
        logging.basicConfig(
            level=level,
            format="%(asctime)s %(levelname)s [%(name)s]: %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        for name in _PACKAGE_LOGGER_NAMES:
            logging.getLogger(name).setLevel(level)
        return

    for name in _PACKAGE_LOGGER_NAMES:
        pkg_logger = logging.getLogger(name)
        pkg_logger.setLevel(level)
        pkg_logger.propagate = False
        existing = [
            h for h in pkg_logger.handlers
            if getattr(h, "_postobc_stdout", False)
        ]
        if existing:
            handler = existing[0]
            handler.setLevel(level)
        else:
            handler = logging.StreamHandler(sys.stdout)
            handler.setLevel(level)
            handler.setFormatter(formatter)
            setattr(handler, "_postobc_stdout", True)
            pkg_logger.addHandler(handler)


def run_stage(
    config: configs.RootConfig,
    stage: str,
    *,
    visualize: bool | None = None,
) -> RunResult:
    '''
    Validate configuration and execute a pipeline stage.

    Args:
        config:
            Resolved ``RootConfig`` instance.
        stage:
            Stage identifier (``intersect``, ``merge``, ``sweep``,
            or ``e2e``).
        visualize:
            Optional visualization override; ``None`` defers to
            ``config.visual``.

    Returns:
        RunResult:
            Structured execution result with dataset and visual paths.
    '''
    configs.validate_stage_config(config, stage=stage)
    if "ipykernel" not in sys.modules:
        os.environ.setdefault("MPLBACKEND", "Agg")
    start_time = time.perf_counter()

    if stage == "intersect":
        stage1_dataset = _execute_intersect(config)
        return RunResult(
            stage=stage,
            config=config,
            stage1_dataset=stage1_dataset,
            elapsed_seconds=round(time.perf_counter() - start_time, 3),
        )

    if stage == "merge":
        stage2_dataset, merged_gdf, png_path, html_path = _execute_merge(
            config,
            visualize=visualize,
        )
        return RunResult(
            stage=stage,
            config=config,
            stage2_dataset=stage2_dataset,
            merged_gdf=merged_gdf,
            output_image=png_path,
            output_html=html_path,
            elapsed_seconds=round(time.perf_counter() - start_time, 3),
        )

    if stage == "sweep":
        report = _execute_sweep(config, visualize=visualize)
        return RunResult(
            stage=stage,
            config=config,
            stage2_dataset=report.get("destination_dataset"),
            sweep_report=report,
            output_image=report.get("output_image"),
            output_html=report.get("output_html"),
            summary_json=report.get("summary_json"),
            elapsed_seconds=round(time.perf_counter() - start_time, 3),
        )

    stage1_dataset = _execute_intersect(config)
    stage2_dataset, merged_gdf, png_path, html_path = _execute_merge(
        config,
        visualize=visualize,
        is_e2e=True,
    )
    return RunResult(
        stage=stage,
        config=config,
        stage1_dataset=stage1_dataset,
        stage2_dataset=stage2_dataset,
        merged_gdf=merged_gdf,
        output_image=png_path,
        output_html=html_path,
        elapsed_seconds=round(time.perf_counter() - start_time, 3),
    )


# ----- private helpers
def _execute_intersect(config: configs.RootConfig) -> pathlib.Path:
    '''Run Stage 1 geometric intersection and return dataset path.'''
    import postobc.intersect.executor as executor

    stage1_config = config.to_stage1_config()
    LOGGER.info("Starting Stage 1 intersection for mu %d", config.common.mu)
    executor.run_workflow(stage1_config)
    LOGGER.info("Stage 1 intersection completed successfully.")
    return pathlib.Path(stage1_config.destination_dataset)


def _execute_merge(
    config: configs.RootConfig,
    *,
    visualize: bool | None,
    is_e2e: bool = False,
) -> tuple[
    pathlib.Path,
    typing.Any,
    pathlib.Path | None,
    pathlib.Path | None,
]:
    '''Run Stage 2 polygon merge and optional comparison visuals.'''
    import postobc.merge.executor as executor

    stage2_config = config.to_stage2_config()
    label = "E2E Pipeline [Stage 2: Merge]" if is_e2e else "Stage 2 merge"
    LOGGER.info("Starting %s (threshold=%.4f)", label, stage2_config.threshold)
    merged_gdf = executor.run_merge(stage2_config)
    LOGGER.info(
        "Stage 2 merge completed: %d stands generated.",
        len(merged_gdf),
    )

    png_path: pathlib.Path | None = None
    html_path: pathlib.Path | None = None
    if _should_render_visuals(config, visualize):
        png_path, html_path = _render_visuals(config, stage2_config, merged_gdf)

    return (
        pathlib.Path(stage2_config.destination_dataset),
        merged_gdf,
        png_path,
        html_path,
    )


def _execute_sweep(
    config: configs.RootConfig,
    *,
    visualize: bool | None,
) -> dict[str, typing.Any]:
    '''Run Stage 2 parameter sweep and return execution report.'''
    import postobc.merge.sweep as sweep

    trial_count = len(config.sweep.trials) if config.sweep else 0
    LOGGER.info("Starting Stage 2 sweep with %d trials.", trial_count)
    report = sweep.run_merge_sweep(config, visualize=visualize)
    LOGGER.info("Stage 2 sweep completed: %d trials.", len(report["trials"]))
    return report


def _should_render_visuals(
    config: configs.RootConfig,
    visualize: bool | None,
) -> bool:
    '''Determine whether single-run visuals should be rendered.'''
    if visualize is False:
        return False
    if visualize is True:
        return True
    return config.visual is not None and config.visual.visualize


def _render_visuals(
    config: configs.RootConfig,
    stage2_config: typing.Any,
    merged_gdf: typing.Any,
) -> tuple[pathlib.Path | None, pathlib.Path | None]:
    '''Render workflow visual comparison graphics and HTML.'''
    import postobc.visual.renderer as renderer

    raw_gdb = config.visual.raw_gdb if config.visual else None
    if raw_gdb is None and config.intersect is not None:
        raw_gdb = config.to_stage1_config().source_dataset

    output_png = config.visual.output_image if config.visual else None
    output_html = config.visual.output_html if config.visual else None

    return renderer.render_workflow_visualizations(
        base_config=stage2_config,
        merged_input=merged_gdf,
        raw_source_gdb=raw_gdb,
        output_png=output_png,
        output_html=output_html,
    )
