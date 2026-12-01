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
Developer testing utilities for synthetic polygon datasets.

Provides canonical synthetic segmentation fixtures used by integration
tests and ad-hoc pipeline demonstrations.

Public APIs:
    - `generate_dummy_dataset`: Build synthetic 4-layer dataset.
    - `parse_args`: Parse generator command-line arguments.
    - `main`: Execute generator module entry point.
'''

# standard imports
import importlib
import typing

__all__ = [
    # submodules
    "dummy_data",
    # functions
    "generate_dummy_dataset",
    "parse_args",
    "main",
]


# for static type checkers
if typing.TYPE_CHECKING:
    from . import dummy_data
    from .dummy_data import generate_dummy_dataset
    from .dummy_data import main
    from .dummy_data import parse_args


def __getattr__(name: str) -> typing.Any:
    '''Resolve testing subpackage lazy attributes on demand.'''
    if name == "dummy_data":
        return importlib.import_module(".dummy_data", __package__)

    if name in {"generate_dummy_dataset", "parse_args", "main"}:
        module = importlib.import_module(".dummy_data", __package__)
        return getattr(module, name)

    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
