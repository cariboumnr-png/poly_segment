# Configuration Reference

`postobc` is driven by a single JSON configuration document. This guide
documents every field, its type, default, validation rule, and effect.
Because JSON has no comment syntax, keep this page next to your
configuration file when authoring a run.

The repository ships a default configuration at
[`postobc_config.json`](../postobc_config.json). Point the CLI at another
file with `postobc <stage> --config path/to/config.json`; if `--config` is
omitted, the CLI looks for `postobc_config.json` in the current working
directory.

## Contents

1. [How configuration is loaded](#how-configuration-is-loaded)
2. [Stage requirements](#stage-requirements)
3. [`common`](#common)
4. [`intersect`](#intersect)
5. [`merge`](#merge)
6. [`sweep`](#sweep)
7. [`visual`](#visual)
8. [Output naming and artifacts](#output-naming-and-artifacts)
9. [Stage recipes](#stage-recipes)
10. [Validation and error behaviour](#validation-and-error-behaviour)
11. [Programmatic overrides](#programmatic-overrides)
12. [JSON authoring tips](#json-authoring-tips)

---

## How configuration is loaded

The top-level document is a JSON object with up to five sections:

```json
{
  "common": {},
  "intersect": {},
  "merge": {},
  "sweep": {},
  "visual": {}
}
```

The loader (`postobc.configs.load_config`) reads the file, parses each
present section into an immutable dataclass, and validates only the
sections required by the selected stage. This keeps stages decoupled: a
merge-only configuration never needs Stage 1 fields.

Key behaviours:

- **Relative paths are resolved against the directory containing the JSON
  file**, not the current working directory. An absolute path is kept
  as-is.
- **Built-in default artifact paths are relative to the current working
  directory.** This affects only paths that are left out entirely (for
  example the default `sandbox/output/sweep_summary.json`). Configure the
  path explicitly if the working directory is not the repository root.
- **Unrecognised keys are ignored**, both at the top level and inside a
  section. A misspelled key therefore does not raise an error; verify key
  names against this reference.
- **JSON types matter.** Integer fields reject booleans and numeric
  strings; number fields accept integers or floats but reject booleans.
- **Path values are strings.** Tilde expansion is not performed; write
  `$HOME`-style paths in expanded form or use absolute paths.
- **`null` is allowed** wherever an optional value is described and is
  equivalent to omitting the key.

Unknown top-level sections are simply not parsed; they cannot affect a
run.

## Stage requirements

Only these sections must be present for each command:

| Stage | Required sections | Optional sections | Notes |
| :--- | :--- | :--- | :--- |
| `intersect` | `intersect` | `common`, `visual` | Writes Stage 1 intersection and neighbour outputs. |
| `merge` | `merge` | `common`, `visual` | Merges Stage 1 output; auto-visuals need `visual`. |
| `sweep` | `merge`, `sweep` | `common`, `visual`, `intersect` | Uses `merge` as the base trial configuration. |
| `e2e` | `intersect`, `merge` | `common`, `visual` | Does **not** run a sweep. |

`common` is always optional; its documented defaults apply when omitted.
`sweep` is never run implicitly by `e2e`.

If a required section is missing, configuration loading fails with a
message such as:

```text
Stage 'intersect' requires 'intersect' section.
Stage 'sweep' requires 'sweep' section.
```

## `common`

Global settings shared by every stage.

| Key | Type | Default | Description |
| :--- | :--- | :--- | :--- |
| `mu` | integer | `780` | Planning unit identifier. Must be non-negative. Used only in generated dataset names and in Stage 2 source lookup prefixes; it does not filter data. |
| `output_format` | string | `"filegdb"` | Destination format: `"filegdb"` (`.gdb`, `OpenFileGDB`) or `"geopackage"` (`.gpkg`, `GPKG`). Applies to both stages and the sweep. |
| `overwrite` | boolean | `true` | Whether an existing destination may be replaced. With `false`, a complete existing layer is skipped and an incomplete destination raises an error. Stage 2 always overwrites individual sweep trial layers. |
| `verbose` | boolean | `false` | Reserved for future use; CLI log verbosity is controlled by the `--verbose` flag, not by this value. |

Example:

```json
"common": {
  "mu": 780,
  "output_format": "filegdb",
  "overwrite": true,
  "verbose": false
}
```

## `intersect`

Stage 1 intersects the four segmentation levels, identifies neighbours,
and writes the intersection layer and neighbour table.

| Key | Type | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `source_folder` | path | no | `"sandbox/input"` | Folder containing the source File Geodatabase. |
| `source_gdb_name` | string | no | `"segmentation_R1"` | Geodatabase name without the `.gdb` extension. The full source path is `<source_folder>/<source_gdb_name>.gdb`. |
| `source_layer_prefix` | string | no | `"segmented_objects_R1"` | Prefix of the four input layers, which must be named `<prefix>_1` through `<prefix>_4`. |
| `object_level_merge` | integer | no | `3` | Segmentation level (1–4) whose attributes are compared between neighbours. |
| `destination_folder` | path | no | `source_folder` | Folder for the output dataset. |
| `gdb_version` | string | no | `"dummy_001"` | Version suffix used in the default destination dataset name. |
| `table_version` | string | no | `"dummy_001"` | Version suffix used in the intersection layer and neighbour table names. |
| `destination_gdb_name` | string | no | generated | Full destination dataset name. Overrides the generated name; `.gdb` / `.gpkg` extensions are stripped and replaced according to `common.output_format`. |

Generated names for Stage 1:

```text
<destination_folder>/isi_mu<mu>_postOBC_intersect_ver<gdb_version>.gdb
```

Output layers:

```text
intersected_<table_version>
polygon_neighbour_table_<table_version>
```

### Source dataset contract

The source must be a File Geodatabase (`.gdb`) containing four layers named
`<source_layer_prefix>_1` … `<source_layer_prefix>_4`. All four layers
must:

- contain only polygon or multipolygon geometries;
- contain no null or empty geometries;
- use the same projected coordinate reference system;
- have unique OGR feature IDs; and
- overlap spatially.

The layer selected by `object_level_merge` must contain these numeric
fields, which drive the neighbour difference calculations:

```text
Mean_S2_Peak2
Mean_S2_PreLeaf
Mean_S2_Senes
Mean_TPI
Mean_vci_1m
Mean_ZQ95
```

The intersection output retains source feature IDs (`FID_*` columns) and
prefixes copied attributes by segmentation level (`L1_`, `L2_`, `L3_`,
`L4_`). Stage 2 reads these prefixed columns.

Minimal example:

```json
"intersect": {
  "source_folder": "sandbox/input",
  "source_gdb_name": "segmentation_R1",
  "source_layer_prefix": "segmented_objects_R1",
  "object_level_merge": 3,
  "destination_folder": "sandbox/output",
  "gdb_version": "dummy_001",
  "table_version": "dummy_001"
}
```

## `merge`

Stage 2 reads the Stage 1 intersection layer (chained mode), evaluates
candidate neighbour pairs against merge rules, and writes one merged layer.

| Key | Type | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `source_folder` | path | no | Stage 1 destination folder | Folder containing the pre-intersected dataset. |
| `source_gdb_name` | string | no | Stage 1 destination stem | Source dataset name, with or without `.gdb` / `.gpkg`. |
| `source_layer` | string | no | `intersected_<table_version>` | Name of the pre-intersected layer to merge. |
| `destination_folder` | path | no | resolved source folder | Folder for the merged dataset. |
| `gdb_version` | string | no | `"dummy_001"` | Version suffix in the default Stage 2 dataset name. |
| `layer_version` | string | no | `"dummy_001"` | Version suffix in the default merged layer name. |
| `output_layer_name` | string | no | `merged_polygons_<layer_version>` | Explicit merged layer name. |
| `destination_gdb_name` | string | no | generated | Explicit Stage 2 dataset name (`.gdb` / `.gpkg` extension optional). |
| `threshold` | number | no | `0.10` | Default absolute tolerance used for every selected metric. Must be non-negative. |
| `metrics` | array of strings, or `null` | no | all six standard metrics | Metric names compared when deciding whether neighbours may merge. |
| `per_metric_thresholds` | object | no | `null` | Mapping of metric name to a non-negative tolerance. Overrides `threshold` for the listed metrics. |
| `min_shared_length` | number | no | `0.0` | Minimum shared boundary length in metres for a neighbour pair to qualify. Must be non-negative. |

The standard metrics are:

```text
zq95, vci_1m, LMoment1, LMoment2, LMoment3, LMoment4
```

The rules module also recognises `S2_Peak2`, `S2_PreLeaf`, `S2_Senes`, and
`TPI` when matching source attribute columns. Metric names must ultimately
resolve to columns present in the intersected dataset; a missing column
causes the merge evaluation to fail rather than silently ignoring the
metric.

### Merge semantics

- Neighbour pairs are evaluated only where polygons share a boundary or a
  point.
- A pair may merge when **all** selected metrics satisfy their tolerance:

  ```text
  |value_source - value_neighbour| <= tolerance
  ```

- A `null` or `NaN` attribute value blocks the merge.
- `per_metric_thresholds` entries override `threshold` for those metrics;
  entries for metrics not listed in `metrics` are unused.
- `min_shared_length` filters pairs by shared boundary length before the
  metric comparison.
- Rules are combined in `all` mode: every configured rule must pass.

Generated names for Stage 2:

```text
<destination_folder>/isi_mu<mu>_postOBC_merge_ver<gdb_version>.gdb
```

Output layer: `merged_polygons_<layer_version>` unless `output_layer_name`
is supplied.

### Source resolution

When a `merge` block is used with an `intersect` block in the same file
(for example the default end-to-end configuration), Stage 2 fills missing
source settings from Stage 1:

1. `merge.source_folder`, if set; otherwise the Stage 1
   `destination_folder`, falling back to the Stage 1 `source_folder`.
2. `merge.source_gdb_name`, if set; otherwise the Stage 1 destination
   stem, e.g. `isi_mu780_postOBC_intersect_verdummy_001`.
3. `merge.source_layer`, if set; otherwise the Stage 1 intersection layer,
   e.g. `intersected_dummy_001`.

For a stand-alone merge-only configuration, provide `source_folder` and
`source_gdb_name` explicitly; otherwise loading fails with an unresolved
source error.

The raw four-layer fallback path used by earlier releases is available only
through the programmatic `postobc.merge.configs.MergeConfig` API. JSON
configuration always describes chained Stage 1 → Stage 2 execution.

Minimal example:

```json
"merge": {
  "source_folder": "sandbox/output",
  "source_gdb_name": "isi_mu780_postOBC_intersect_verdummy_001",
  "source_layer": "intersected_dummy_001",
  "destination_folder": "sandbox/output",
  "gdb_version": "dummy_001",
  "layer_version": "dummy_001",
  "threshold": 0.10,
  "metrics": ["zq95", "vci_1m"],
  "per_metric_thresholds": {
    "zq95": 0.15,
    "vci_1m": 0.05
  }
}
```

## `sweep`

The sweep stage runs several merge parameter combinations against the same
Stage 1 output and writes every trial into one multi-layer dataset.

The `merge` section supplies the base source, destination, and version
settings. The `sweep` section adds trial-specific overrides and artifact
paths.

| Key | Type | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `trials` | array of objects | **yes** | — | At least one trial; trial names must be unique. |
| `destination_gdb_name` | string | no | `isi_mu<mu>_postOBC_merge_sweep_ver<gdb_version>.gdb` | Name of the geodatabase holding all trial layers. |
| `output_summary` | path | no | `sandbox/output/sweep_summary.json` | JSON summary of trial statistics. |
| `output_image` | path | no | falls back to `visual.output_image`, then `sandbox/output/sweep_visualization.png` | Multi-panel sweep PNG. |
| `output_html` | path | no | falls back to `visual.output_html`, then `sandbox/output/sweep_visualization.html` | Interactive sweep HTML. |

### Trial objects

| Key | Type | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `name` | string | **yes** | — | Unique, non-empty trial identifier. Used in layer names, the summary, and logs. |
| `label` | string | no | `"Trial: <name>"` | Display label used in figures and the HTML viewer. |
| `description` | string | no | `""` | Free-text description stored in the summary. |
| `threshold` | number | no | `0.10` | Global metric tolerance for this trial. Must be non-negative. |
| `metrics` | array of strings, or `null` | no | all six standard metrics | Metric subset compared for this trial. |
| `per_metric_thresholds` | object or `null` | no | `null` | Per-metric tolerances overriding `threshold`. |
| `output_layer_name` | string | no | `merged_trial_<name>` | Explicit output layer name for this trial. |

Trial behaviour:

- Each trial inherits the `merge` section's source and destination folders,
  then replaces threshold, metrics, and output layer name.
- All trial layers are written into the sweep dataset, and layers from
  earlier trials are preserved.
- Sweep execution always overwrites its own trial layers.
- Validation rejects empty trial arrays, duplicate names, empty names, and
  negative thresholds.

Generated artifacts:

```text
<resolved merge destination folder>/<destination_gdb_name>
<sweep.output_summary>
<sweep.output_image>       (when visuals are enabled)
<sweep.output_html>        (when visuals are enabled)
```

Summary structure:

```json
{
  "sweep_dataset": "path/to/sweep.gdb",
  "total_trials": 4,
  "trials": [
    {
      "trial_name": "all_standard",
      "label": "Trial 1: All Metrics (Standard)",
      "description": "All 6 structural metrics at 10% tolerance",
      "layer_name": "merged_trial_all_standard",
      "threshold": 0.1,
      "metrics": "all",
      "per_metric_thresholds": null,
      "polygon_count": 4,
      "total_area_ha": 100.0,
      "mean_stand_area_ha": 25.0,
      "elapsed_seconds": 0.42
    }
  ]
}
```

Example:

```json
"sweep": {
  "destination_gdb_name": "isi_mu780_postOBC_merge_sweep_verdummy_001.gdb",
  "output_summary": "sandbox/output/sweep_summary.json",
  "output_image": "sandbox/output/sweep_visualization.png",
  "output_html": "sandbox/output/sweep_visualization.html",
  "trials": [
    {
      "name": "all_standard",
      "label": "Trial 1: All Metrics (Standard)",
      "description": "All 6 structural metrics at 10% tolerance",
      "threshold": 0.10
    },
    {
      "name": "canopy_only",
      "label": "Trial 2: Canopy Height Only",
      "threshold": 0.10,
      "metrics": ["zq95"]
    },
    {
      "name": "canopy_strict_vci",
      "label": "Trial 3: Canopy + Strict VCI",
      "threshold": 0.10,
      "metrics": ["zq95", "vci_1m"],
      "per_metric_thresholds": {"zq95": 0.15, "vci_1m": 0.03}
    }
  ]
}
```

## `visual`

Visualization settings are shared by the `merge`, `sweep`, and `e2e`
commands.

| Key | Type | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `visualize` | boolean | no | `true` | Whether to render visual artifacts when the stage supports them. |
| `raw_gdb` | path | no | `sandbox/input/segmentation_R1.gdb` | Raw four-layer File Geodatabase used for the segmentation panels. If it does not exist, the renderer tries `<resolved Stage 2 source folder>/segmentation_R1.gdb`. |
| `output_image` | path | no | `sandbox/output/workflow_visualization.png` | Destination PNG comparison graphic. |
| `output_html` | path | no | `sandbox/output/workflow_visualization.html` | Destination interactive HTML viewer. |

Rendering behaviour:

- `merge` and `e2e` render only when a `visual` section exists and
  `visual.visualize` is `true`. The `--no-visualize` flag always wins.
- `sweep` renders by default even without a `visual` section, using the
  default raw dataset and artifact paths. Set `visual.visualize` to
  `false` or pass `--no-visualize` to skip it.
- The renderer needs the raw dataset and a Stage 1 intersection layer. If
  either is missing it logs a warning and skips rendering without failing
  the pipeline.
- Raw layers are matched by level suffix (`_1` … `_4` or `level_1` …
  `level_4`), falling back to `segmented_objects_R1_<level>`.
- A single run renders a six-panel figure. A sweep renders one panel per
  trial in addition to the raw and intersection panels, and the HTML viewer
  gains a tab per trial.

Example:

```json
"visual": {
  "visualize": true,
  "raw_gdb": "sandbox/input/segmentation_R1.gdb",
  "output_image": "sandbox/output/e2e_visualization.png",
  "output_html": "sandbox/output/e2e_visualization.html"
}
```

## Output naming and artifacts

Names below assume the corresponding version fields keep their defaults
and `common.output_format` is `"filegdb"`. A `"geopackage"` run replaces
the `.gdb` extension with `.gpkg`.

| Stage | Destination | Contents |
| :--- | :--- | :--- |
| `intersect` | `isi_mu<mu>_postOBC_intersect_ver<gdb_version>.gdb` | `intersected_<table_version>`, `polygon_neighbour_table_<table_version>` |
| `merge` | `isi_mu<mu>_postOBC_merge_ver<gdb_version>.gdb` | `merged_polygons_<layer_version>`, or `output_layer_name` |
| `sweep` | `<destination_gdb_name>` | `merged_trial_<name>` per trial, or per-trial `output_layer_name` |

Visual artifacts are written to the configured `output_image` /
`output_html` paths, or to the defaults listed in the `visual` section.
Sweep summary data is written to `sweep.output_summary`.

Explicit `destination_gdb_name` values participate in the same extension
handling: a supplied `.gdb` or `.gpkg` suffix is stripped and the suffix
for `common.output_format` is applied.

## Stage recipes

### Intersect only

Useful when Stage 2 runs later on another machine.

```json
{
  "common": {
    "mu": 780,
    "output_format": "filegdb",
    "overwrite": true
  },
  "intersect": {
    "source_folder": "sandbox/input",
    "source_gdb_name": "segmentation_R1",
    "source_layer_prefix": "segmented_objects_R1",
    "object_level_merge": 3,
    "destination_folder": "sandbox/output",
    "gdb_version": "dummy_001",
    "table_version": "dummy_001"
  }
}
```

Run with:

```bash
postobc intersect --config intersect_only.json
```

### Merge only

```json
{
  "common": {
    "mu": 780,
    "overwrite": true
  },
  "merge": {
    "source_folder": "sandbox/output",
    "source_gdb_name": "isi_mu780_postOBC_intersect_verdummy_001",
    "source_layer": "intersected_dummy_001",
    "destination_folder": "sandbox/output",
    "gdb_version": "dummy_001",
    "layer_version": "dummy_001",
    "threshold": 0.10
  }
}
```

Run with:

```bash
postobc merge --config merge_only.json
```

### End-to-end

Requires `intersect` and `merge`; include `visual` to generate PNG and HTML
artifacts. The repository's [`postobc_config.json`](../postobc_config.json)
is a complete example.

```bash
postobc e2e --config postobc_config.json
```

### Sweep

Requires `merge` plus `sweep`. A sweep-only file can omit `intersect` if
`merge.source_folder`, `merge.source_gdb_name`, and `merge.source_layer`
are explicit.

```json
{
  "common": {
    "mu": 780,
    "overwrite": true
  },
  "merge": {
    "source_folder": "sandbox/output",
    "source_gdb_name": "isi_mu780_postOBC_intersect_verdummy_001",
    "source_layer": "intersected_dummy_001",
    "destination_folder": "sandbox/output",
    "gdb_version": "dummy_001",
    "layer_version": "dummy_001"
  },
  "sweep": {
    "destination_gdb_name": "isi_mu780_postOBC_merge_sweep_verdummy_001.gdb",
    "trials": [
      {"name": "loose", "threshold": 0.15},
      {"name": "strict", "threshold": 0.02, "metrics": ["zq95", "vci_1m"]}
    ]
  },
  "visual": {
    "visualize": false
  }
}
```

Run with:

```bash
postobc sweep --config sweep_only.json
```

## Validation and error behaviour

| Condition | Error |
| :--- | :--- |
| Configuration file does not exist | `FileNotFoundError` |
| Invalid JSON syntax | `ValueError` with line and message |
| Top-level value is not an object | `TypeError` |
| Required stage section missing | `ValueError`, e.g. `Stage 'sweep' requires 'sweep' section.` |
| Wrong JSON type for a field | `TypeError`, e.g. `Field 'merge.threshold' must be a number.` |
| Negative `mu`, `threshold`, `min_shared_length`, or per-metric tolerance | `ValueError` naming the field |
| `object_level_merge` outside 1–4 | `ValueError` |
| Unsupported `output_format` | `ValueError` listing allowed values |
| Empty `sweep.trials`, duplicate trial name, or empty trial name | `ValueError` |
| Source dataset, intersection layer, or metric column missing | Runtime error (for example `FileNotFoundError` or `KeyError`) while executing the stage |

Validate a file's syntax without running a stage:

```bash
python -m json.tool postobc_config.json
```

## Programmatic overrides

The CLI applies configuration as written. When embedding `postobc` in
another application, Python entry points accept overrides:

```python
import pathlib
import postobc.configs as configs
import postobc.merge.sweep as sweep

config = configs.load_config(
    pathlib.Path("postobc_config.json"),
    stage="sweep",
)
report = sweep.run_merge_sweep(
    config,
    visualize=False,
    output_summary_json=pathlib.Path("sandbox/output/custom_summary.json"),
)
```

`run_merge_sweep` accepts direct `trials=`, `destination_gdb_name=`,
`visualize=`, `raw_source_gdb=`, `output_image=`, `output_html=`, and
`output_summary_json=` overrides. Values supplied programmatically take
precedence over the configuration file. The `postobc.cli` functions
`run_intersect`, `run_merge`, `run_sweep`, and `run_e2e` read a
configuration path and return the execution result.

### Runtime override resolution (`resolve_config`)

Notebooks and programmatic callers can layer flat overrides over an
optional base JSON file via `postobc.configs.resolve_config` (used
automatically by `postobc.notebook.run`). Precedence order from highest
to lowest:

1. **Runtime overrides** (`overrides` / keyword arguments) — `None` and
   blank strings (`""`) are ignored so unset UI fields never overwrite
   base values. Relative override paths resolve against `base_dir` (or
   the current working directory).
2. **Base JSON file or dictionary** (`config_path` / `config_dict`) —
   relative paths inside a JSON file continue to resolve against that
   file's directory.
3. **Schema defaults** — applied for any omitted optional key.

Supported flat override keys are registered in `postobc.configs.PARAM_MAP`
(including `mu`, `output_format`, `overwrite`, `verbose`, `source_folder`,
`source_gdb_name`, `source_layer_prefix`, `object_level_merge`,
`destination_folder`, `gdb_version`, `table_version`, `threshold`,
`metrics`, `per_metric_thresholds`, `min_shared_length`, `layer_version`,
`visualize`, `raw_gdb`, `output_image`, `output_html`, and `trials`).

## JSON authoring tips

- JSON does not allow comments or trailing commas. Keep notes in this
  document or in a sibling Markdown file.
- Use `null` for "not set" where an optional value would otherwise be
  omitted; both are equivalent.
- Use forward slashes in paths on Windows (`"sandbox/input"`), or escape
  backslashes (`"sandbox\\input"`).
- Keep numeric fields numeric: `"mu": 780`, not `"mu": "780"`.
- Copy `postobc_config.json` when creating a variant rather than editing
  the shared default; keep one file per environment or experiment.
- Names used in output layers should be stable: `gdb_version`,
  `table_version`, and `layer_version` feed directly into dataset and layer
  names.
