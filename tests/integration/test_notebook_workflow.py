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
Integration tests for the local notebook runner on synthetic data.

Validates end-to-end and sweep execution via `postobc.notebook.run`,
runtime override application, artifact generation, and summary reports.
'''

# standard imports
import json
import pathlib
# local imports
import postobc.notebook as notebook


# ----- test cases
def test_notebook_e2e_with_overrides(
    synthetic_data: tuple[pathlib.Path, pathlib.Path],
) -> None:
    '''
    Validate end-to-end notebook run with runtime overrides.

    Given:
        A synthetic 4-layer dataset and a base JSON config file.
    When:
        `postobc.notebook.run` executes `e2e` with custom threshold and
        output paths.
    Then:
        Stage 1/2 datasets, visuals, and summary table are produced.
    '''
    tmp_dir, source_gdb = synthetic_data
    output_dir = tmp_dir / "notebook_e2e_out"
    cfg_file = tmp_dir / "nb_e2e_config.json"
    cfg_file.write_text(
        json.dumps(
            {
                "common": {
                    "mu": 780,
                    "output_format": "filegdb",
                    "overwrite": True,
                },
                "intersect": {
                    "source_folder": str(tmp_dir),
                    "source_gdb_name": "test_segmentation",
                    "source_layer_prefix": "segmented_objects",
                    "object_level_merge": 3,
                    "destination_folder": str(output_dir),
                    "gdb_version": "nb_001",
                    "table_version": "nb_001",
                },
                "merge": {
                    "threshold": 0.15,
                    "gdb_version": "nb_001",
                    "layer_version": "nb_001",
                },
                "visual": {
                    "visualize": True,
                    "raw_gdb": str(source_gdb),
                    "output_image": str(output_dir / "nb_e2e.png"),
                    "output_html": str(output_dir / "nb_e2e.html"),
                },
            }
        ),
        encoding="utf-8",
    )

    result = notebook.run(
        stage="e2e",
        config_path=cfg_file,
        display_outputs=False,
        threshold=0.08,
        metrics=("zq95", "vci_1m"),
    )

    assert result.stage == "e2e"
    assert result.stage1_dataset is not None and result.stage1_dataset.exists()
    assert result.stage2_dataset is not None and result.stage2_dataset.exists()
    assert result.merged_gdf is not None and not result.merged_gdf.empty
    assert result.output_image is not None and result.output_image.exists()
    assert result.output_html is not None and result.output_html.exists()

    summary_dict = result.to_summary_dict()
    assert summary_dict["polygon_count"] == len(result.merged_gdf)
    assert summary_dict["mu"] == 780

    summary_df = notebook.summary_dataframe(result)
    assert len(summary_df) == 1
    assert summary_df.iloc[0]["stage"] == "e2e"


def test_notebook_sweep_with_overrides(
    synthetic_data: tuple[pathlib.Path, pathlib.Path],
) -> None:
    '''
    Validate notebook sweep execution on synthetic data.

    Given:
        A synthetic dataset and JSON config containing sweep trials.
    When:
        `postobc.notebook.run` runs Stage 1 then Stage 2 `sweep`.
    Then:
        Sweep GDB, summary JSON, and multi-row summary DataFrame are
        generated.
    '''
    tmp_dir, source_gdb = synthetic_data
    output_dir = tmp_dir / "notebook_sweep_out"
    cfg_file = tmp_dir / "nb_sweep_config.json"
    cfg_file.write_text(
        json.dumps(
            {
                "common": {"mu": 780, "overwrite": True},
                "intersect": {
                    "source_folder": str(tmp_dir),
                    "source_gdb_name": "test_segmentation",
                    "source_layer_prefix": "segmented_objects",
                    "destination_folder": str(output_dir),
                    "gdb_version": "nbs_001",
                    "table_version": "nbs_001",
                },
                "merge": {
                    "gdb_version": "nbs_001",
                    "layer_version": "nbs_001",
                },
                "sweep": {
                    "output_summary": str(output_dir / "sweep_summary.json"),
                    "output_image": str(output_dir / "sweep.png"),
                    "output_html": str(output_dir / "sweep.html"),
                    "trials": [
                        {"name": "std", "threshold": 0.10},
                        {
                            "name": "strict",
                            "threshold": 0.02,
                            "metrics": ["zq95"],
                        },
                    ],
                },
                "visual": {
                    "visualize": True,
                    "raw_gdb": str(source_gdb),
                },
            }
        ),
        encoding="utf-8",
    )

    notebook.run(
        stage="intersect",
        config_path=cfg_file,
        display_outputs=False,
    )
    sweep_result = notebook.run(
        stage="sweep",
        config_path=cfg_file,
        display_outputs=False,
    )

    assert sweep_result.stage == "sweep"
    assert (
        sweep_result.stage2_dataset is not None
        and sweep_result.stage2_dataset.exists()
    )
    assert (
        sweep_result.summary_json is not None
        and sweep_result.summary_json.exists()
    )
    assert (
        sweep_result.output_image is not None
        and sweep_result.output_image.exists()
    )
    assert (
        sweep_result.output_html is not None
        and sweep_result.output_html.exists()
    )

    summary_df = notebook.summary_dataframe(sweep_result)
    assert list(summary_df["trial_name"]) == ["std", "strict"]
