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
Unit tests for runtime configuration overrides and coercion.

Validates flat parameter coercion, stage-aware path routing, base JSON
plus override precedence, and stage-decoupled resolution.
'''

# standard imports
import contextlib
import json
import pathlib
import typing
# local imports
import postobc.configs as configs


# ----- test cases
def test_coerce_flat_params_types_and_filtering(
    tmp_path: pathlib.Path,
) -> None:
    '''
    Validate type coercion and blank/None filtering for flat overrides.

    Given:
        A dictionary containing string-encoded, typed, and blank values.
    When:
        `coerce_flat_params` processes the mapping for `e2e`.
    Then:
        Active fields are coerced and blank/None values are ignored.
    '''
    coerced = configs.coerce_flat_params(
        {
            "mu": "810",
            "overwrite": "false",
            "verbose": "yes",
            "threshold": "0.15",
            "metrics": "zq95, vci_1m",
            "per_metric_thresholds": "zq95=0.12,vci_1m=0.04",
            "min_shared_length": 2.5,
            "source_folder": "relative_in",
            "destination_folder": "relative_out",
            "gdb_version": "",
            "raw_gdb": None,
        },
        base_dir=tmp_path,
        stage="e2e",
    )

    assert coerced["common"] == {
        "mu": 810,
        "overwrite": False,
        "verbose": True,
    }
    assert coerced["intersect"]["source_folder"] == str(
        (tmp_path / "relative_in").resolve()
    )
    assert coerced["intersect"]["destination_folder"] == str(
        (tmp_path / "relative_out").resolve()
    )
    assert "gdb_version" not in coerced["intersect"]
    assert "visual" not in coerced

    assert coerced["merge"]["threshold"] == 0.15
    assert coerced["merge"]["metrics"] == ["zq95", "vci_1m"]
    assert coerced["merge"]["per_metric_thresholds"] == {
        "zq95": 0.12,
        "vci_1m": 0.04,
    }
    assert coerced["merge"]["min_shared_length"] == 2.5
    assert coerced["merge"]["destination_folder"] == str(
        (tmp_path / "relative_out").resolve()
    )


def test_coerce_metrics_all_and_json_per_metric(
    tmp_path: pathlib.Path,
) -> None:
    '''
    Validate 'all' metrics sentinel and JSON per-metric tolerances.

    Given:
        `metrics='all'` and a JSON string for `per_metric_thresholds`.
    When:
        `coerce_flat_params` is called.
    Then:
        `metrics` resolves to `None` and JSON tolerances parse cleanly.
    '''
    coerced = configs.coerce_flat_params(
        {
            "metrics": "all",
            "per_metric_thresholds": '{"zq95": 0.2, "vci_1m": 0.05}',
            "trials": '[{"name": "t1", "threshold": 0.05}]',
        },
        base_dir=tmp_path,
        stage="sweep",
    )
    assert coerced["merge"]["metrics"] is None
    assert coerced["merge"]["per_metric_thresholds"] == {
        "zq95": 0.2,
        "vci_1m": 0.05,
    }
    assert coerced["sweep"]["trials"] == [{"name": "t1", "threshold": 0.05}]


def test_stage_aware_path_routing(tmp_path: pathlib.Path) -> None:
    '''
    Validate stage-aware routing for source and destination folders.

    Given:
        Flat `source_folder` and `destination_folder` overrides.
    When:
        Coerced under `intersect` vs `merge` stages.
    Then:
        Paths route to the active stage without creating stray blocks.
    '''
    in_dir = tmp_path / "in"
    out_dir = tmp_path / "out"

    intersect_only = configs.coerce_flat_params(
        {"source_folder": in_dir, "destination_folder": out_dir},
        base_dir=tmp_path,
        stage="intersect",
    )
    assert "intersect" in intersect_only
    assert "merge" not in intersect_only

    merge_only = configs.coerce_flat_params(
        {"source_folder": in_dir, "destination_folder": out_dir},
        base_dir=tmp_path,
        stage="merge",
    )
    assert "merge" in merge_only
    assert "intersect" not in merge_only
    assert merge_only["merge"]["source_folder"] == str(in_dir.resolve())
    assert merge_only["merge"]["destination_folder"] == str(out_dir.resolve())


def test_resolve_config_precedence_and_dual_paths(
    tmp_path: pathlib.Path,
) -> None:
    '''
    Validate base JSON path resolution vs override path resolution.

    Given:
        A JSON config file in `cfg_dir` and overrides relative to
        `override_dir`.
    When:
        `resolve_config` layers overrides onto the JSON file.
    Then:
        JSON-defined paths stay relative to `cfg_dir` while override
        paths resolve relative to `override_dir`, and overrides win.
    '''
    cfg_dir = tmp_path / "cfg_dir"
    override_dir = tmp_path / "work_dir"
    cfg_dir.mkdir()
    override_dir.mkdir()

    cfg_file = cfg_dir / "config.json"
    cfg_file.write_text(
        json.dumps(
            {
                "common": {"mu": 780, "overwrite": True},
                "intersect": {
                    "source_folder": "json_in",
                    "source_gdb_name": "seg",
                    "source_layer_prefix": "obj",
                    "destination_folder": "json_out",
                },
                "merge": {"threshold": 0.10},
                "visual": {"visualize": True},
            }
        ),
        encoding="utf-8",
    )

    resolved = configs.resolve_config(
        stage="e2e",
        config_path=cfg_file,
        overrides={
            "mu": 900,
            "threshold": 0.04,
            "destination_folder": "override_out",
            "visualize": False,
        },
        base_dir=override_dir,
    )

    assert resolved.common.mu == 900
    assert resolved.intersect is not None
    assert resolved.intersect.source_folder == (cfg_dir / "json_in").resolve()
    assert resolved.intersect.destination_folder == (
        override_dir / "override_out"
    ).resolve()
    assert resolved.merge is not None
    assert resolved.merge.threshold == 0.04
    assert resolved.merge.destination_folder == (
        override_dir / "override_out"
    ).resolve()
    assert resolved.visual is not None
    assert resolved.visual.visualize is False


def test_resolve_config_without_json_decoupled_merge(
    tmp_path: pathlib.Path,
) -> None:
    '''
    Validate resolving a standalone merge stage solely from overrides.

    Given:
        No JSON file and only merge overrides.
    When:
        `resolve_config` is called with `stage='merge'`.
    Then:
        A valid `RootConfig` is constructed without an intersect block.
    '''
    resolved = configs.resolve_config(
        stage="merge",
        overrides={
            "source_folder": "stage1_out",
            "merge_source_gdb_name": "isi_mu780_postOBC_intersect_ver001",
            "source_layer": "intersected_001",
            "threshold": 0.06,
        },
        base_dir=tmp_path,
    )

    assert resolved.intersect is None
    assert resolved.merge is not None
    assert resolved.merge.source_folder == (tmp_path / "stage1_out").resolve()
    assert resolved.merge.threshold == 0.06


def test_resolve_config_rejects_invalid_inputs(
    tmp_path: pathlib.Path,
) -> None:
    '''
    Validate error reporting for conflicting sources or invalid values.

    Given:
        Conflicting config sources, unknown override keys, or bad types.
    When:
        `resolve_config` or `coerce_flat_params` is invoked.
    Then:
        Descriptive `ValueError` exceptions are raised.
    '''
    cfg_file = tmp_path / "c.json"
    cfg_file.write_text("{}", encoding="utf-8")

    with _raises(ValueError, match="not both"):
        configs.resolve_config(
            stage="merge",
            config_path=cfg_file,
            config_dict={"merge": {}},
        )

    with _raises(ValueError, match="Unknown configuration override key"):
        configs.coerce_flat_params({"unknown_key": 1}, base_dir=tmp_path)

    with _raises(ValueError, match="must be a boolean"):
        configs.coerce_flat_params({"overwrite": "maybe"}, base_dir=tmp_path)

    with _raises(ValueError, match="must be an integer"):
        configs.coerce_flat_params({"mu": True}, base_dir=tmp_path)


# ----- private helpers
@contextlib.contextmanager
def _raises(
    expected_exc: type[Exception],
    match: str | None = None,
) -> typing.Iterator[None]:
    '''Context manager asserting an exception is raised.'''
    try:
        yield
    except expected_exc as err:
        if match is not None:
            assert match in str(err)
    else:
        raise AssertionError(f"Expected {expected_exc.__name__} was not raised")
