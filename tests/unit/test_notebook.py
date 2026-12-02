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
Unit tests for the local interactive notebook package and notebook file.

Validates config auto-discovery, iframe HTML isolation, summary table
formatting, runner override dispatch, ipywidgets helper normalization,
and structural validity of `notebooks/local_workflow.ipynb`.
'''

# standard imports
import ast
import json
import pathlib
import sys
from unittest import mock
# local imports
import postobc.configs as configs
import postobc.notebook as notebook
import postobc.notebook.display as nb_display
import postobc.notebook.ui as nb_ui
import postobc.runner as runner

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]


# ----- test cases
def test_find_default_config_searches_upward(tmp_path: pathlib.Path) -> None:
    '''
    Validate upward discovery of `postobc_config.json`.

    Given:
        A nested subdirectory beneath a root directory containing
        `postobc_config.json`.
    When:
        `find_default_config` is called from the nested directory.
    Then:
        The parent configuration file is located.
    '''
    cfg = tmp_path / "postobc_config.json"
    cfg.write_text("{}", encoding="utf-8")
    nested = tmp_path / "notebooks" / "experiments"
    nested.mkdir(parents=True)

    found = notebook.find_default_config(start_dir=nested, max_depth=3)
    assert found == cfg.resolve()

    missing = notebook.find_default_config(start_dir=nested, max_depth=1)
    assert missing is None


def test_build_iframe_html_escapes_content() -> None:
    '''
    Validate iframe isolation and HTML attribute escaping.

    Given:
        An HTML viewer document containing quotes and style tags.
    When:
        `build_iframe_html` wraps the document.
    Then:
        The output is an `<iframe srcdoc="...">` with escaped quotes.
    '''
    snippet = notebook.build_iframe_html(
        '<!DOCTYPE html><html><body style="color:#fff">hi</body></html>',
        height=640,
    )
    assert snippet.startswith('<iframe srcdoc="')
    assert "height:640px;" in snippet
    assert "&quot;color:#fff&quot;" in snippet
    assert snippet.endswith("</iframe>")


def test_summary_dataframe_and_fallback_display(
    tmp_path: pathlib.Path,
) -> None:
    '''
    Validate summary DataFrame format and non-IPython fallback.

    Given:
        Single-run and sweep `RunResult` instances.
    When:
        `summary_dataframe` and `display_result` execute without
        IPython installed.
    Then:
        Tabular summaries return and `display_result` exits cleanly.
    '''
    cfg = configs.resolve_config(
        stage="merge",
        overrides={
            "source_folder": tmp_path,
            "merge_source_gdb_name": "src",
            "source_layer": "intersected_001",
        },
        base_dir=tmp_path,
    )
    single_result = runner.RunResult(
        stage="merge",
        config=cfg,
        stage2_dataset=tmp_path / "out.gdb",
        elapsed_seconds=1.25,
    )
    df_single = notebook.summary_dataframe(single_result)
    assert len(df_single) == 1
    assert df_single.iloc[0]["stage"] == "merge"

    sweep_result = runner.RunResult(
        stage="sweep",
        config=cfg,
        sweep_report={
            "summary": [
                {"trial_name": "a", "polygon_count": 5},
                {"trial_name": "b", "polygon_count": 8},
            ]
        },
    )
    df_sweep = notebook.summary_dataframe(sweep_result)
    assert len(df_sweep) == 2

    with mock.patch.dict(
        sys.modules,
        {"IPython": None, "IPython.display": None},
    ):
        nb_display.display_result(single_result)


def test_notebook_run_dispatches_overrides(tmp_path: pathlib.Path) -> None:
    '''
    Validate `notebook.run` merges overrides and invokes executors.

    Given:
        A JSON configuration file and keyword overrides.
    When:
        `postobc.notebook.run` executes `merge` without display.
    Then:
        `run_merge` receives overridden threshold and metrics values.
    '''
    cfg_file = tmp_path / "postobc_config.json"
    cfg_file.write_text(
        json.dumps(
            {
                "common": {"mu": 780},
                "merge": {
                    "source_folder": "in",
                    "source_gdb_name": "inter",
                    "source_layer": "intersected_001",
                    "threshold": 0.10,
                },
            }
        ),
        encoding="utf-8",
    )

    with mock.patch(
        "postobc.merge.executor.run_merge",
        return_value=[],
    ) as mock_merge:
        res = notebook.run(
            stage="merge",
            config_path=cfg_file,
            visualize=False,
            display_outputs=False,
            threshold=0.05,
            metrics=("zq95", "vci_1m"),
        )

    assert res.stage == "merge"
    mock_merge.assert_called_once()
    stage2_cfg = mock_merge.call_args[0][0]
    assert stage2_cfg.threshold == 0.05
    assert stage2_cfg.metrics == ("zq95", "vci_1m")


def test_ui_collect_widget_overrides_and_missing_dependency() -> None:
    '''
    Validate widget override collection and missing `ipywidgets` error.

    Given:
        Raw widget state values and an environment without `ipywidgets`.
    When:
        `_collect_widget_overrides` and `launch_ui` are invoked.
    Then:
        Metric selection `'all'` normalizes cleanly and `launch_ui`
        raises `ImportError` with install guidance.
    '''
    # pylint: disable=protected-access
    collected = nb_ui._collect_widget_overrides(
        {
            "stage": "sweep",
            "config_path": "postobc_config.json",
            "mu": 780,
            "threshold": 0.12,
            "metrics": ("all", "zq95"),
            "visualize": True,
        }
    )
    assert "stage" not in collected
    assert "config_path" not in collected
    assert collected["metrics"] == "all"
    assert collected["threshold"] == 0.12

    collected_subset = nb_ui._collect_widget_overrides(
        {
            "stage": "merge",
            "metrics": ("zq95", "vci_1m"),
        }
    )
    assert collected_subset["metrics"] == ("zq95", "vci_1m")

    with mock.patch.dict(sys.modules, {"ipywidgets": None}):
        try:
            notebook.launch_ui()
        except ImportError as err:
            assert ".[notebook]" in str(err)
        else:
            raise AssertionError("Expected ImportError when ipywidgets absent")


def test_local_workflow_notebook_structure_and_syntax() -> None:
    '''
    Validate `notebooks/local_workflow.ipynb` JSON and code syntax.

    Given:
        The repository's committed local workflow notebook.
    When:
        Parsed as JSON and compiled cell-by-cell with `ast.parse`.
    Then:
        Nbformat is valid, outputs are cleared, and all code cells
        parse cleanly as Python.
    '''
    nb_path = REPO_ROOT / "notebooks" / "local_workflow.ipynb"
    assert nb_path.is_file()

    nb_data = json.loads(nb_path.read_text(encoding="utf-8"))
    assert nb_data["nbformat"] == 4
    cells = nb_data["cells"]
    assert len(cells) >= 8

    has_parameters_tag = False
    for cell in cells:
        if cell["cell_type"] != "code":
            continue
        assert cell["execution_count"] is None
        assert cell["outputs"] == []
        tags = cell.get("metadata", {}).get("tags", [])
        if "parameters" in tags:
            has_parameters_tag = True
        source = "".join(cell["source"])
        ast.parse(source)

    assert has_parameters_tag
