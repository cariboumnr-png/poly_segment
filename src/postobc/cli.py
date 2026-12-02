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
Command-line interface and orchestrator for postobc pipelines.

Provides subcommands to execute Stage 1 (intersect), Stage 2 (merge),
a Stage 2 parameter sweep, or the complete end-to-end workflow from a
unified JSON configuration.

Public APIs:
    - `DEFAULT_CONFIG_PATH`: Default configuration file path.
    - `build_parser`: Construct command-line argument parser.
    - `run_intersect`: Programmatic Stage 1 execution entry point.
    - `run_merge`: Programmatic Stage 2 execution entry point.
    - `run_sweep`: Programmatic Stage 2 sweep entry point.
    - `run_e2e`: Programmatic end-to-end execution entry point.
    - `main`: Command-line interface entry point.
'''

# standard imports
import argparse
import pathlib
import typing
# local imports
import postobc.configs as configs
import postobc.runner as runner

DEFAULT_CONFIG_PATH = pathlib.Path("postobc_config.json")


# ----- public functions
def build_parser() -> argparse.ArgumentParser:
    '''
    Construct command-line argument parser with stage subcommands.

    Returns:
        argparse.ArgumentParser:
            Configured top-level argument parser.
    '''
    parser = argparse.ArgumentParser(
        prog="postobc",
        description="Multi-scale polygon segmentation and merge CLI.",
    )
    subparsers = parser.add_subparsers(
        dest="command",
        required=True,
        help="Pipeline stage to execute.",
    )

    _add_stage_parser(subparsers, "intersect", "Run Stage 1 intersection.")
    _add_stage_parser(subparsers, "merge", "Run Stage 2 polygon merge.")
    _add_stage_parser(
        subparsers,
        "sweep",
        "Run Stage 2 merge parameter sweep.",
    )
    _add_stage_parser(subparsers, "e2e", "Run full end-to-end pipeline.")

    return parser


def run_intersect(config_path: pathlib.Path) -> None:
    '''
    Execute Stage 1 geometric intersection from configuration file.

    Args:
        config_path:
            Path to JSON configuration file.
    '''
    config = configs.load_config(config_path, stage="intersect")
    runner.run_stage(config, stage="intersect")


def run_merge(
    config_path: pathlib.Path,
    visualize: bool = True,
) -> typing.Any:
    '''
    Execute Stage 2 polygon merging from configuration file.

    Args:
        config_path:
            Path to JSON configuration file.
        visualize:
            Whether to render comparison visuals after merging.

    Returns:
        geopandas.GeoDataFrame:
            Merged polygon GeoDataFrame.
    '''
    config = configs.load_config(config_path, stage="merge")
    result = runner.run_stage(
        config,
        stage="merge",
        visualize=None if visualize else False,
    )
    return result.merged_gdf


def run_sweep(
    config_path: pathlib.Path,
    visualize: bool | None = None,
) -> dict[str, typing.Any]:
    '''
    Execute a Stage 2 merge parameter sweep from configuration file.

    Args:
        config_path:
            Path to JSON configuration file.
        visualize:
            Whether to render sweep visuals; None defers to configuration.

    Returns:
        dict[str, typing.Any]:
            Sweep execution report containing trial results and paths.
    '''
    config = configs.load_config(config_path, stage="sweep")
    result = runner.run_stage(config, stage="sweep", visualize=visualize)
    assert result.sweep_report is not None
    return result.sweep_report


def run_e2e(
    config_path: pathlib.Path,
    visualize: bool = True,
) -> typing.Any:
    '''
    Execute complete end-to-end pipeline (intersect -> merge -> visual).

    Args:
        config_path:
            Path to JSON configuration file.
        visualize:
            Whether to render comparison visuals after merging.

    Returns:
        geopandas.GeoDataFrame:
            Merged polygon GeoDataFrame.
    '''
    config = configs.load_config(config_path, stage="e2e")
    result = runner.run_stage(
        config,
        stage="e2e",
        visualize=None if visualize else False,
    )
    return result.merged_gdf


def main(argv: typing.Sequence[str] | None = None) -> int:
    '''
    Parse command-line arguments and dispatch pipeline execution.

    Args:
        argv:
            Optional sequence of command-line argument strings.

    Returns:
        int:
            Process exit status code.
    '''
    parser = build_parser()
    args = parser.parse_args(argv)

    runner.configure_logging(verbose=args.verbose)
    config_path = args.config or DEFAULT_CONFIG_PATH

    if args.command == "intersect":
        run_intersect(config_path)
    elif args.command == "merge":
        run_merge(config_path, visualize=not args.no_visualize)
    elif args.command == "sweep":
        run_sweep(
            config_path,
            visualize=False if args.no_visualize else None,
        )
    elif args.command == "e2e":
        run_e2e(config_path, visualize=not args.no_visualize)

    return 0


# ----- private helpers
def _add_stage_parser(
    subparsers: typing.Any,
    name: str,
    help_text: str,
) -> None:
    '''Add standardized options to stage subparser.'''
    sub = subparsers.add_parser(name, help=help_text)
    sub.add_argument(
        "--config",
        "-c",
        type=pathlib.Path,
        default=DEFAULT_CONFIG_PATH,
        help="Path to JSON configuration file.",
    )
    sub.add_argument(
        "--verbose",
        "-v",
        action="store_true",
        help="Enable debug-level logging.",
    )
    if name in {"merge", "sweep", "e2e"}:
        sub.add_argument(
            "--no-visualize",
            action="store_true",
            help="Disable automatic generation of comparison visuals.",
        )
