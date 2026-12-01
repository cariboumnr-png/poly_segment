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
Parameter sweep orchestration for Stage 2 polygon merging.

Executes an array of parameter combinations (for example, varying
structural metrics and tolerance thresholds) against Stage 1 output and
produces extended multi-panel graphics and interactive HTML viewers
comparing all trials side-by-side.

Public APIs:
    - `DEFAULT_SWEEP_TRIALS`: Predefined demonstration trials.
    - `run_merge_sweep`: Execute merge parameter trials and reports.
'''

# standard imports
import dataclasses
import json
import logging
import pathlib
import time
import typing
# local imports
import postobc.configs.schemas as config_schemas
import postobc.merge.configs as merge_configs

if typing.TYPE_CHECKING:
    import geopandas


LOGGER = logging.getLogger("poly_segment_sweep")

DEFAULT_PNG_PATH = pathlib.Path("sandbox/output/sweep_visualization.png")
DEFAULT_HTML_PATH = pathlib.Path("sandbox/output/sweep_visualization.html")
DEFAULT_SUMMARY_PATH = pathlib.Path("sandbox/output/sweep_summary.json")

DEFAULT_SWEEP_TRIALS: tuple[config_schemas.SweepTrial, ...] = (
    config_schemas.SweepTrial(
        name="all_standard",
        label="Trial 1: All Metrics (Standard)",
        description="All 6 structural metrics at 10% tolerance",
        threshold=0.10,
    ),
    config_schemas.SweepTrial(
        name="canopy_only",
        label="Trial 2: Canopy Height Only",
        description="Canopy height (ZQ95) at 10% tolerance",
        threshold=0.10,
        metrics=("zq95",),
    ),
    config_schemas.SweepTrial(
        name="canopy_strict_vci",
        label="Trial 3: Canopy + Strict VCI",
        description="Relaxed ZQ95 (15%) + strict foliage density (3%)",
        threshold=0.10,
        metrics=("zq95", "vci_1m"),
        per_metric_thresholds={"zq95": 0.15, "vci_1m": 0.03},
    ),
    config_schemas.SweepTrial(
        name="strict_structural",
        label="Trial 4: Strict Structural",
        description="Ultra-tight 2% tolerance preserving sub-stand variations",
        threshold=0.02,
        metrics=("zq95", "vci_1m"),
    ),
)


# ----- private dataclasses
# pylint: disable=too-many-instance-attributes
@dataclasses.dataclass(frozen=True)
class _SweepPlan:
    '''Resolved sweep inputs and output targets.'''
    base: merge_configs.MergeConfig
    trials: tuple[config_schemas.SweepTrial, ...]
    destination_gdb_name: str | None
    visualize: bool
    raw_source_gdb: pathlib.Path | None
    output_image: pathlib.Path | None
    output_html: pathlib.Path | None
    output_summary_json: pathlib.Path | None


# ----- public functions
# pylint: disable=too-many-arguments,too-many-positional-arguments
def run_merge_sweep(
    base_config: merge_configs.MergeConfig | config_schemas.RootConfig,
    trials: typing.Sequence[config_schemas.SweepTrial] | None = None,
    destination_gdb_name: str | None = None,
    visualize: bool | None = None,
    raw_source_gdb: pathlib.Path | None = None,
    output_image: pathlib.Path | None = None,
    output_html: pathlib.Path | None = None,
    output_summary_json: pathlib.Path | None = None,
) -> dict[str, typing.Any]:
    '''
    Execute an array of merge parameter trials over intersected polygons.

    Args:
        base_config:
            Merge configuration or root configuration providing base paths.
        trials:
            Optional trial specifications overriding configured trials.
        destination_gdb_name:
            Optional geodatabase name to store all trial layers.
        visualize:
            Whether to render extended multi-panel PNG and HTML outputs.
        raw_source_gdb:
            Optional path to the raw multi-scale segmentation dataset.
        output_image:
            Optional target path for the exported PNG graphic.
        output_html:
            Optional target path for the interactive HTML viewer.
        output_summary_json:
            Optional target path for summary statistics.

    Returns:
        dict[str, typing.Any]:
            Execution report containing trial statistics, GeoDataFrames,
            and generated artifact paths.

    Raises:
        ValueError:
            If sweep settings or trial definitions are not provided.
    '''
    import postobc.merge.executor as executor

    plan = _resolve_plan(
        base_config=base_config,
        trials=trials,
        destination_gdb_name=destination_gdb_name,
        visualize=visualize,
        raw_source_gdb=raw_source_gdb,
        output_image=output_image,
        output_html=output_html,
        output_summary_json=output_summary_json,
    )
    if not plan.trials:
        raise ValueError("Parameter sweep requires at least one trial.")

    gdb_stem = plan.destination_gdb_name or (
        f"isi_mu{plan.base.mu}_postOBC_merge_sweep_"
        f"ver{plan.base.gdb_version}.gdb"
    )
    destination_path = dataclasses.replace(
        plan.base,
        destination_gdb_name=gdb_stem,
    ).destination_dataset

    LOGGER.info(
        "Starting merge sweep (%d trials) writing into %s",
        len(plan.trials),
        destination_path,
    )

    trial_records: list[dict[str, typing.Any]] = []
    visual_items: list[
        tuple[str, geopandas.GeoDataFrame, str]
    ] = []
    gdfs_by_name: dict[str, geopandas.GeoDataFrame] = {}

    for trial_idx, trial in enumerate(plan.trials, start=1):
        layer_name = trial.output_layer_name or f"merged_trial_{trial.name}"
        LOGGER.info(
            "[%d/%d] Running trial %r -> layer %r",
            trial_idx,
            len(plan.trials),
            trial.name,
            layer_name,
        )

        trial_config = dataclasses.replace(
            plan.base,
            destination_gdb_name=gdb_stem,
            output_layer_name=layer_name,
            threshold=trial.threshold,
            metrics=trial.metrics,
            per_metric_thresholds=trial.per_metric_thresholds,
            overwrite=True,
        )

        start_time = time.perf_counter()
        merged_gdf = executor.run_merge(trial_config)
        elapsed_sec = time.perf_counter() - start_time

        visual_items.append(
            (trial.label, merged_gdf, _format_trial_badge(trial))
        )
        gdfs_by_name[trial.name] = merged_gdf

        area_ha_total = float(merged_gdf.geometry.area.sum() / 10_000.0)
        area_ha_mean = (
            float(merged_gdf.geometry.area.mean() / 10_000.0)
            if not merged_gdf.empty
            else 0.0
        )

        trial_records.append(
            {
                "trial_name": trial.name,
                "label": trial.label,
                "description": trial.description,
                "layer_name": layer_name,
                "threshold": trial.threshold,
                "metrics": (
                    list(trial.metrics) if trial.metrics else "all"
                ),
                "per_metric_thresholds": trial.per_metric_thresholds,
                "polygon_count": len(merged_gdf),
                "total_area_ha": round(area_ha_total, 3),
                "mean_stand_area_ha": round(area_ha_mean, 3),
                "elapsed_seconds": round(elapsed_sec, 2),
            }
        )
        LOGGER.info(
            "Trial %r finished in %.2fs: %d stands (mean %.2f ha)",
            trial.name,
            elapsed_sec,
            len(merged_gdf),
            area_ha_mean,
        )

    summary_path = plan.output_summary_json or DEFAULT_SUMMARY_PATH
    _write_summary(summary_path, destination_path, trial_records)

    png_path = plan.output_image or DEFAULT_PNG_PATH
    html_path = plan.output_html or DEFAULT_HTML_PATH

    if plan.visualize:
        import postobc.visual.renderer as renderer

        renderer.render_workflow_visualizations(
            base_config=plan.base,
            merged_input=visual_items,
            raw_source_gdb=plan.raw_source_gdb,
            output_png=png_path,
            output_html=html_path,
        )

    return {
        "destination_dataset": destination_path,
        "trials": gdfs_by_name,
        "summary": trial_records,
        "output_image": png_path if plan.visualize else None,
        "output_html": html_path if plan.visualize else None,
        "summary_json": summary_path,
    }


# ----- private helpers
# pylint: disable=too-many-arguments,too-many-positional-arguments
def _resolve_plan(
    base_config: merge_configs.MergeConfig | config_schemas.RootConfig,
    trials: typing.Sequence[config_schemas.SweepTrial] | None,
    destination_gdb_name: str | None,
    visualize: bool | None,
    raw_source_gdb: pathlib.Path | None,
    output_image: pathlib.Path | None,
    output_html: pathlib.Path | None,
    output_summary_json: pathlib.Path | None,
) -> _SweepPlan:
    '''Resolve root or merge configuration into a sweep plan.'''
    if isinstance(base_config, config_schemas.RootConfig):
        if base_config.sweep is None:
            raise ValueError(
                "Stage 2 (merge sweep) configuration is not defined."
            )
        sweep = base_config.sweep
        visual = base_config.visual
        return _SweepPlan(
            base=base_config.to_stage2_config(),
            trials=tuple(trials) if trials is not None else sweep.trials,
            destination_gdb_name=(
                destination_gdb_name or sweep.destination_gdb_name
            ),
            visualize=(
                visualize
                if visualize is not None
                else (visual.visualize if visual else True)
            ),
            raw_source_gdb=(
                raw_source_gdb or (visual.raw_gdb if visual else None)
            ),
            output_image=(
                output_image
                or sweep.output_image
                or (visual.output_image if visual else None)
            ),
            output_html=(
                output_html
                or sweep.output_html
                or (visual.output_html if visual else None)
            ),
            output_summary_json=(
                output_summary_json or sweep.output_summary
            ),
        )

    return _SweepPlan(
        base=base_config,
        trials=(
            tuple(trials) if trials is not None else DEFAULT_SWEEP_TRIALS
        ),
        destination_gdb_name=destination_gdb_name,
        visualize=True if visualize is None else visualize,
        raw_source_gdb=raw_source_gdb,
        output_image=output_image,
        output_html=output_html,
        output_summary_json=output_summary_json,
    )


def _write_summary(
    summary_path: pathlib.Path,
    destination_path: pathlib.Path,
    trial_records: list[dict[str, typing.Any]],
) -> None:
    '''Write sweep trial statistics to a JSON summary document.'''
    try:
        summary_path.parent.mkdir(parents=True, exist_ok=True)
        with summary_path.open("w", encoding="utf-8") as stream:
            json.dump(
                {
                    "sweep_dataset": str(destination_path),
                    "total_trials": len(trial_records),
                    "trials": trial_records,
                },
                stream,
                indent=2,
            )
        LOGGER.info("Sweep summary saved to %s", summary_path)
    except OSError as err:
        LOGGER.warning(
            "Could not write summary JSON to %s: %s", summary_path, err
        )


def _format_trial_badge(trial: config_schemas.SweepTrial) -> str:
    '''Format metrics and tolerance legend banner text for subplot.'''
    if trial.per_metric_thresholds:
        threshold_parts = [
            f"{key.upper()}={value:.2f}"
            for key, value in trial.per_metric_thresholds.items()
        ]
        return " | ".join(threshold_parts)
    if trial.metrics:
        metrics_str = ", ".join(m.upper() for m in trial.metrics)
        return f"{metrics_str} | Tol: {trial.threshold:.2f}"
    return f"All Metrics (6) | Tol: {trial.threshold:.2f}"
