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
Local interactive notebook utilities for postobc workflows.

Provides ergonomic stage execution with inline overrides, isolated
HTML/PNG display helpers, and an optional ipywidgets interactive UI.

Public APIs:
    - `build_iframe_html`: Wrap HTML viewer inside an isolated iframe.
    - `display_result`: Render summary, PNG, and HTML in notebooks.
    - `find_default_config`: Locate postobc_config.json upward.
    - `launch_ui`: Build an interactive ipywidgets execution panel.
    - `run`: Resolve config overrides and execute a workflow stage.
    - `summary_dataframe`: Convert RunResult into a summary DataFrame.
'''

# standard imports
import importlib
import typing

__all__ = [
    "build_iframe_html",
    "display_result",
    "find_default_config",
    "launch_ui",
    "run",
    "summary_dataframe",
]


if typing.TYPE_CHECKING:
    from .display import build_iframe_html
    from .display import display_result
    from .display import summary_dataframe
    from .runner import find_default_config
    from .runner import run
    from .ui import launch_ui


def __getattr__(name: str) -> typing.Any:
    '''Resolve notebook package exports lazily on demand.'''
    if name in {"build_iframe_html", "display_result", "summary_dataframe"}:
        module = importlib.import_module(".display", __package__)
        return getattr(module, name)

    if name in {"find_default_config", "run"}:
        module = importlib.import_module(".runner", __package__)
        return getattr(module, name)

    if name == "launch_ui":
        module = importlib.import_module(".ui", __package__)
        return getattr(module, name)

    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
