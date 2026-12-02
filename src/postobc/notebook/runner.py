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
Notebook execution helpers for running postobc pipelines locally.

Auto-discovers default repository configuration, layers programmatic
overrides, configures clean notebook logging, and displays artifacts.

Public APIs:
    - `find_default_config`: Search upward for postobc_config.json.
    - `run`: Resolve overrides, run a stage, and display outputs.
'''

# standard imports
import pathlib
import typing
# local imports
import postobc.configs as configs
import postobc.notebook.display as display
import postobc.runner as runner


# ----- public functions
def find_default_config(
    start_dir: pathlib.Path | None = None,
    max_depth: int = 3,
) -> pathlib.Path | None:
    '''
    Search upward from ``start_dir`` for ``postobc_config.json``.

    Supports notebooks launched from subdirectories such as
    ``notebooks/`` by inspecting the starting directory and up to
    ``max_depth`` parent directories.

    Args:
        start_dir:
            Directory from which to begin searching; defaults to CWD.
        max_depth:
            Maximum number of parent levels to traverse upward.

    Returns:
        pathlib.Path | None:
            Resolved path to ``postobc_config.json`` if found, else
            ``None``.
    '''
    current = (start_dir or pathlib.Path.cwd()).resolve()
    for step in range(max_depth + 1):
        candidate = current / "postobc_config.json"
        if candidate.is_file():
            return candidate
        if current.parent == current or step == max_depth:
            break
        current = current.parent
    return None


# pylint: disable=too-many-arguments
def run(
    stage: str = "e2e",
    *,
    config_path: pathlib.Path | str | None = None,
    config_dict: dict[str, typing.Any] | None = None,
    visualize: bool | None = None,
    display_outputs: bool = True,
    verbose: bool | None = None,
    base_dir: pathlib.Path | None = None,
    **overrides: typing.Any,
) -> runner.RunResult:
    '''
    Execute a postobc pipeline stage interactively inside a notebook.

    When neither ``config_path`` nor ``config_dict`` is supplied, looks
    for ``postobc_config.json`` via ``find_default_config``. Keyword
    arguments matching ``postobc.configs.PARAM_MAP`` override the base
    configuration.

    Args:
        stage:
            Target pipeline stage (``intersect``, ``merge``, ``sweep``,
            or ``e2e``).
        config_path:
            Optional path to base JSON configuration file.
        config_dict:
            Optional in-memory base configuration dictionary.
        visualize:
            Optional override controlling visual exports.
        display_outputs:
            Whether to render inline notebook outputs on completion.
        verbose:
            Optional logging verbosity override.
        base_dir:
            Optional directory for resolving relative override paths.
        **overrides:
            Flat parameter overrides mapped via ``PARAM_MAP``.

    Returns:
        runner.RunResult:
            Structured execution result with datasets and visuals.
    '''
    merged_overrides = dict(overrides)
    if verbose is not None:
        merged_overrides["verbose"] = verbose
    if visualize is not None and "visualize" not in merged_overrides:
        merged_overrides["visualize"] = visualize

    resolved_cfg_path: pathlib.Path | str | None = config_path
    if resolved_cfg_path is None and config_dict is None:
        resolved_cfg_path = find_default_config(base_dir)

    config = configs.resolve_config(
        stage=stage,
        config_path=resolved_cfg_path,
        config_dict=config_dict,
        overrides=merged_overrides or None,
        base_dir=base_dir,
    )

    runner.configure_logging(
        verbose=config.common.verbose,
        force_stdout=True,
    )
    result = runner.run_stage(config, stage=stage, visualize=visualize)

    if display_outputs:
        display.display_result(result)

    return result
