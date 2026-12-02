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
Interactive ipywidgets control panel for local Jupyter notebooks.

Lazily imports ``ipywidgets`` and ``IPython.display`` so core package
workflows remain free of notebook UI dependencies.

Public APIs:
    - `NotebookUI`: Container holding widget panel and latest result.
    - `launch_ui`: Build and return an interactive notebook UI panel.
'''

# standard imports
import dataclasses
import importlib
import pathlib
import traceback
import typing
# local imports
import postobc.configs as configs
import postobc.notebook.display as display
import postobc.notebook.runner as notebook_runner
import postobc.runner as runner

_METRIC_OPTIONS: tuple[str, ...] = (
    "all",
    "zq95",
    "vci_1m",
    "LMoment1",
    "LMoment2",
    "LMoment3",
    "LMoment4",
)


# ----- public dataclasses
@dataclasses.dataclass
class NotebookUI:
    '''Container holding the widget layout and last execution result.'''
    container: typing.Any
    last_result: runner.RunResult | None = None

    def _ipython_display_(self) -> None:
        '''Display the widget container inside IPython environments.'''
        ipython_display = importlib.import_module("IPython.display")
        ipython_display.display(self.container)


# ----- public functions
def launch_ui(
    config_path: pathlib.Path | str | None = None,
    *,
    default_stage: str = "e2e",
    iframe_height: int = 720,
) -> NotebookUI:
    '''
    Construct an interactive ``ipywidgets`` control panel for postobc.

    Args:
        config_path:
            Optional path to base JSON configuration file. When
            omitted, auto-discovers ``postobc_config.json``.
        default_stage:
            Initial stage selected in the stage dropdown.
        iframe_height:
            Height in pixels for the embedded interactive HTML map.

    Returns:
        NotebookUI:
            UI wrapper whose ``last_result`` updates on each run.

    Raises:
        ImportError:
            If ``ipywidgets`` or ``IPython`` is not installed.
    '''
    widgets, ipython_display = _import_widget_dependencies()

    discovered = (
        pathlib.Path(config_path)
        if config_path is not None
        else notebook_runner.find_default_config()
    )
    defaults = _load_ui_defaults(discovered)

    stage_widget = widgets.Dropdown(
        options=["e2e", "intersect", "merge", "sweep"],
        value=default_stage,
        description="Stage:",
    )
    cfg_widget = widgets.Text(
        value=str(discovered) if discovered else "",
        placeholder="Path to postobc_config.json",
        description="Config:",
        layout=widgets.Layout(width="520px"),
    )
    mu_widget = widgets.IntText(
        value=defaults["mu"],
        description="MU:",
    )
    format_widget = widgets.Dropdown(
        options=["filegdb", "geopackage"],
        value=defaults["output_format"],
        description="Format:",
    )
    overwrite_widget = widgets.Checkbox(
        value=defaults["overwrite"],
        description="Overwrite outputs",
    )
    threshold_widget = widgets.FloatSlider(
        value=defaults["threshold"],
        min=0.0,
        max=1.0,
        step=0.01,
        readout_format=".2f",
        description="Threshold:",
    )
    metrics_widget = widgets.SelectMultiple(
        options=_METRIC_OPTIONS,
        value=defaults["metrics"],
        description="Metrics:",
        rows=5,
    )
    min_shared_widget = widgets.FloatText(
        value=defaults["min_shared_length"],
        description="Min Shared:",
    )
    visualize_widget = widgets.Checkbox(
        value=defaults["visualize"],
        description="Render visuals",
    )
    verbose_widget = widgets.Checkbox(
        value=defaults["verbose"],
        description="Verbose logs",
    )
    run_button = widgets.Button(
        description="Run Pipeline",
        button_style="primary",
        icon="play",
    )
    output_area = widgets.Output()

    controls = widgets.VBox(
        [
            widgets.HBox([stage_widget, format_widget, mu_widget]),
            cfg_widget,
            widgets.HBox([threshold_widget, min_shared_widget]),
            widgets.HBox(
                [
                    metrics_widget,
                    widgets.VBox(
                        [overwrite_widget, visualize_widget, verbose_widget]
                    ),
                ]
            ),
            run_button,
            output_area,
        ]
    )
    ui = NotebookUI(container=controls)

    def _on_run_clicked(_btn: typing.Any) -> None:
        '''Execute selected pipeline stage and render outputs inline.'''
        run_button.disabled = True
        output_area.clear_output(wait=True)
        raw_values = {
            "stage": stage_widget.value,
            "config_path": cfg_widget.value.strip() or None,
            "mu": mu_widget.value,
            "output_format": format_widget.value,
            "overwrite": overwrite_widget.value,
            "threshold": threshold_widget.value,
            "metrics": metrics_widget.value,
            "min_shared_length": min_shared_widget.value,
            "visualize": visualize_widget.value,
            "verbose": verbose_widget.value,
        }
        try:
            overrides = _collect_widget_overrides(raw_values)
            stage_val = str(raw_values["stage"])
            cfg_val = raw_values["config_path"]
            with output_area:
                result = notebook_runner.run(
                    stage=stage_val,
                    config_path=cfg_val,
                    display_outputs=False,
                    **overrides,
                )
                ui.last_result = result
                display.display_result(
                    result,
                    iframe_height=iframe_height,
                )
                ipython_display.display(
                    ipython_display.HTML(
                        "<p><strong>Done:</strong> Access results via "
                        "<code>ui.last_result</code>.</p>"
                    )
                )
        except Exception:  # pylint: disable=broad-exception-caught
            with output_area:
                traceback.print_exc()
        finally:
            run_button.disabled = False

    run_button.on_click(_on_run_clicked)
    return ui


# ----- private helpers
def _import_widget_dependencies() -> tuple[typing.Any, typing.Any]:
    '''Lazily import ipywidgets and IPython.display with guidance.'''
    try:
        import ipywidgets
        import IPython.display as ipython_display
    except ImportError as err:
        raise ImportError(
            "ipywidgets and IPython are required for launch_ui(). "
            'Install notebook extras with: pip install -e ".[notebook]"'
        ) from err
    return ipywidgets, ipython_display


def _load_ui_defaults(
    config_path: pathlib.Path | None,
) -> dict[str, typing.Any]:
    '''Extract initial widget defaults from an optional config file.'''
    defaults: dict[str, typing.Any] = {
        "mu": 780,
        "output_format": "filegdb",
        "overwrite": True,
        "threshold": 0.10,
        "metrics": ("all",),
        "min_shared_length": 0.0,
        "visualize": True,
        "verbose": False,
    }
    if config_path is None or not config_path.is_file():
        return defaults

    try:
        cfg = configs.load_config(config_path, stage="merge")
    except (ValueError, TypeError, OSError):
        try:
            cfg = configs.load_config(config_path, stage="intersect")
        except (ValueError, TypeError, OSError):
            return defaults

    defaults["mu"] = cfg.common.mu
    defaults["output_format"] = cfg.common.output_format
    defaults["overwrite"] = cfg.common.overwrite
    defaults["verbose"] = cfg.common.verbose

    if cfg.merge is not None:
        defaults["threshold"] = cfg.merge.threshold
        defaults["min_shared_length"] = cfg.merge.min_shared_length
        if cfg.merge.metrics:
            defaults["metrics"] = tuple(
                m for m in cfg.merge.metrics if m in _METRIC_OPTIONS
            ) or ("all",)

    if cfg.visual is not None:
        defaults["visualize"] = cfg.visual.visualize

    return defaults


def _collect_widget_overrides(
    values: typing.Mapping[str, typing.Any],
) -> dict[str, typing.Any]:
    '''Normalize widget control values into runner kwargs.'''
    collected: dict[str, typing.Any] = {}

    for key in (
        "mu",
        "output_format",
        "overwrite",
        "threshold",
        "min_shared_length",
        "visualize",
        "verbose",
    ):
        if key in values and values[key] is not None:
            collected[key] = values[key]

    metrics = values.get("metrics")
    if metrics:
        items = [str(item).strip() for item in metrics if str(item).strip()]
        if any(item.lower() == "all" for item in items):
            collected["metrics"] = "all"
        elif items:
            collected["metrics"] = tuple(items)

    return collected
