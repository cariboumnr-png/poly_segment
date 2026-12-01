# Polygon Neighbour Analysis (`postobc`)

`postobc` intersects four polygon segmentation levels, identifies spatial
neighbours in the resulting polygons, compares attributes between
neighbouring objects, merges compatible neighbours into forest stands, and
renders comparison graphics and interactive HTML viewers.

The project is distributed as the installable `postobc` package with a
unified command-line interface. All legacy root modules (`intersect/`,
`merge/`, `visual/`, `run_*.py`, and `scripts/`) have been retired; see
`docs/ADRs/ADR-0002-retire-legacy-root-modules.md`.

## Installation

The project requires Python 3.12 or later and runs inside a dedicated
virtual environment:

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .\.venv\Scripts\activate
pip install -e .
```

## Quick start

```bash
# 1. generate the synthetic four-layer source dataset
python -m postobc.testing.dummy_data --overwrite

# 2. run the full pipeline (intersect -> merge -> visual)
postobc e2e --config postobc_config.json

# or execute individual stages
postobc intersect --config postobc_config.json
postobc merge --config postobc_config.json
postobc sweep --config postobc_config.json
```

Common CLI options:

| Option | Applies to | Description |
| :--- | :--- | :--- |
| `--config`, `-c` | all stages | JSON configuration file path. |
| `--verbose`, `-v` | all stages | Enable debug-level logging. |
| `--no-visualize` | `merge`, `sweep`, `e2e` | Skip visual artifact generation. |

The module can also be invoked as `python -m postobc`.

## Project layout

```text
project-root/
├── src/postobc/
│   ├── __init__.py            # lazy public API surface
│   ├── __main__.py            # python -m postobc entry point
│   ├── cli.py                 # unified CLI dispatcher
│   ├── configs/               # centralized schemas, parsers, validators
│   ├── intersect/             # Stage 1: intersection & neighbour analysis
│   ├── merge/                 # Stage 2: rule-based merging & sweeps
│   ├── testing/               # synthetic dataset generation
│   └── visual/                # static plots & interactive HTML
├── tests/
│   ├── unit/                  # fast, isolated domain and config tests
│   └── integration/           # end-to-end workflows on synthetic data
├── docs/ADRs/                 # architectural decision records
├── postobc_config.json        # unified pipeline configuration
├── pyproject.toml
└── readme.md
```

## Public API

```python
from postobc import MergeConfig
from postobc import SweepTrial
from postobc import WorkflowConfig
from postobc import run_merge
from postobc import run_merge_sweep
from postobc import run_workflow
from postobc.configs import load_config
from postobc.testing.dummy_data import generate_dummy_dataset
from postobc.visual import render_workflow_visualizations
```

Stage-scoped subpackages (`postobc.intersect`, `postobc.merge`,
`postobc.visual`) expose the same symbols directly.

## Input requirements

The configured source dataset must be a File Geodatabase containing four
polygon layers:

```text
<source_layer_prefix>_1
<source_layer_prefix>_2
<source_layer_prefix>_3
<source_layer_prefix>_4
```

All four layers must:

- contain only polygon or multipolygon geometries;
- contain no null or empty geometries;
- use the same projected coordinate reference system;
- have unique OGR feature IDs; and
- overlap spatially.

The layer selected by `object_level_merge` must contain these numeric
fields:

```text
Mean_S2_Peak2
Mean_S2_PreLeaf
Mean_S2_Senes
Mean_TPI
Mean_vci_1m
Mean_ZQ95
```

The source dataset is currently required to be a File Geodatabase. The
destination can be either a File Geodatabase or GeoPackage.

## Unified JSON configuration

`postobc_config.json` supplies every stage through decoupled sections.
Relative paths are resolved from the directory containing the JSON file.

```json
{
  "common": {
    "mu": 780,
    "output_format": "filegdb",
    "overwrite": true,
    "verbose": false
  },
  "intersect": {
    "source_folder": "sandbox/input",
    "source_gdb_name": "segmentation_R1",
    "source_layer_prefix": "segmented_objects_R1",
    "object_level_merge": 3,
    "destination_folder": "sandbox/output",
    "gdb_version": "dummy_001",
    "table_version": "dummy_001"
  },
  "merge": {
    "threshold": 0.10,
    "metrics": ["zq95", "vci_1m", "LMoment1", "LMoment2",
                "LMoment3", "LMoment4"],
    "destination_folder": "sandbox/output",
    "gdb_version": "dummy_001",
    "layer_version": "dummy_001"
  },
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
      }
    ]
  },
  "visual": {
    "visualize": true,
    "raw_gdb": "sandbox/input/segmentation_R1.gdb",
    "output_image": "sandbox/output/e2e_visualization.png",
    "output_html": "sandbox/output/e2e_visualization.html"
  }
}
```

Only sections required by the selected stage are validated, so a
configuration may omit `sweep` unless the sweep stage is requested.

With this configuration, the source dataset is:

```text
sandbox/input/segmentation_R1.gdb
```

The selected attribute layer is:

```text
segmented_objects_R1_3
```

Stage 1 writes:

```text
sandbox/output/isi_mu780_postOBC_intersect_verdummy_001.gdb
```

## Generate the dummy source data

```bash
python -m postobc.testing.dummy_data --overwrite
```

By default (`--pattern organic`), the generator creates four realistic,
multi-scale organic polygon layers using Lloyd-relaxed Voronoi
tessellations across a 1 km by 1 km extent in `EPSG:26917`:

| Layer | Segmentation Scale | Feature count |
|---|---|---:|
| `segmented_objects_R1_1` | Level 1: Coarse management zones | 6 |
| `segmented_objects_R1_2` | Level 2: Stand compartments | 12 |
| `segmented_objects_R1_3` | Level 3: Sub-stands / Object merge level | 24 |
| `segmented_objects_R1_4` | Level 4: Fine micro-segments / tree clusters | 45 |

Traditional rectangular grids can also be generated using:

```bash
python -m postobc.testing.dummy_data --overwrite --pattern grid
```

For a custom destination or layer prefix:

```bash
python -m postobc.testing.dummy_data \
  --source-dataset sandbox/input/custom.gdb \
  --layer-prefix custom_objects \
  --overwrite
```

### Color mapping and landcover classes

Each polygon includes thematic landcover classification and embedded color
codes:

| Landcover Class | Hex Color | RGB | Description |
|---|---|---|---|
| **Mature Conifer** | `#1e5631` | `(30, 86, 49)` | High canopy height (`zq95 ~ 24.5 m`), high density (`vci ~ 0.68`) |
| **Mixed Forest** | `#4c9a2a` | `(76, 154, 42)` | Medium-high canopy (`zq95 ~ 17.2 m`), medium density (`vci ~ 0.48`) |
| **Regenerating Forest** | `#8dc63f` | `(141, 198, 63)` | Young stand (`zq95 ~ 7.8 m`), open density (`vci ~ 0.31`) |
| **Wetland Meadow** | `#e5c158` | `(229, 193, 88)` | Low ground vegetation (`zq95 ~ 1.4 m`), sparse density (`vci ~ 0.12`) |

Attributes within the same landcover zone vary by less than `0.05`,
allowing Stage 2 to dissolve over-segmented sub-polygons within each stand
back into cohesive forest stands while sharply preserving true boundaries.

## Visualization

Visualization is performed automatically by the `merge`, `sweep`, and
`e2e` commands when `visual.visualize` is `true`. The renderer produces:

* **Comparison image (PNG)**: multi-panel comparison of all four input
  levels, the Stage 1 intersection, and Stage 2 merged stands. Sweeps add
  one panel per trial.
* **Interactive viewer (HTML)**: self-contained SVG map with layer toggles
  and hover inspection of canopy height, VCI, and stand attributes.

Output paths come from `visual.output_image` and `visual.output_html`;
sweeps may override them through the `sweep` section. Use
`--no-visualize` to skip rendering.

## Stage 1: intersection and neighbour analysis

```bash
postobc intersect --config postobc_config.json
```

The workflow:

1. validates a source File Geodatabase and four required polygon layers;
2. intersects the four segmentation levels while retaining source feature
   IDs;
3. identifies polygons that share an edge or point;
4. creates bidirectional neighbour relationships;
5. joins selected attributes from one configured segmentation level;
6. calculates symmetric absolute relative differences between neighbours;
7. writes the intersection layer and neighbour table to a File Geodatabase
   or GeoPackage.

Programmatic equivalent:

```python
import pathlib
from postobc import WorkflowConfig, run_workflow

config = WorkflowConfig(
    mu=780,
    source_folder=pathlib.Path("sandbox/input"),
    source_gdb_name="segmentation_R1",
    source_layer_prefix="segmented_objects_R1",
    object_level_merge=3,
    destination_folder=pathlib.Path("sandbox/output"),
    gdb_version="dummy_001",
    table_version="dummy_001",
    overwrite=True,
)
run_workflow(config)
```

## Stage 2: rule-based polygon merging

```bash
postobc merge --config postobc_config.json
```

By default, the merge rule set performs an absolute difference comparison
across all standard metrics (`zq95`, `vci_1m`, and `LMoments 1-4`).
Merging between candidate neighbours $A$ and $B$ is permitted if and only
if **all** evaluated metrics are within tolerance:

$$|v_m(A) - v_m(B)| \le c_m \quad \forall m \in M$$

where $M$ is the evaluated metric set and $c_m$ is the tolerance for
metric $m$ (defaulting to global `threshold = 0.10`).

Select any subset of attributes and per-metric tolerance levels through
JSON:

```json
{
  "threshold": 0.10,
  "metrics": ["zq95", "vci_1m"],
  "per_metric_thresholds": {
    "zq95": 0.15,
    "vci_1m": 0.05
  }
}
```

Programmatic equivalent:

```python
import pathlib
from postobc import MergeConfig, run_merge

config = MergeConfig(
    mu=780,
    source_folder=pathlib.Path("sandbox/output"),
    source_gdb_name="isi_mu780_postOBC_intersect_verdummy_001",
    source_layer="intersected_dummy_001",
    object_level_merge=3,
    destination_folder=pathlib.Path("sandbox/output"),
    gdb_version="dummy_001",
    layer_version="dummy_001",
    threshold=0.10,
    overwrite=True,
)
merged_gdf = run_merge(config)
```

## Stage 2: merge parameter sweeps

```bash
postobc sweep --config postobc_config.json
```

The sweep orchestrator runs every configured trial against the Stage 1
intersected layer, writes each trial into a dedicated sweep geodatabase,
exports summary statistics to JSON, and renders extended multi-panel
visualizations. Trials are defined in the `sweep.trials` section of the
unified configuration.

Programmatic equivalent:

```python
import pathlib
from postobc import MergeConfig, SweepTrial, run_merge_sweep

base = MergeConfig(
    mu=780,
    source_folder=pathlib.Path("sandbox/output"),
    source_gdb_name="isi_mu780_postOBC_intersect_verdummy_001",
    source_layer="intersected_dummy_001",
    destination_folder=pathlib.Path("sandbox/output"),
    gdb_version="dummy_001",
    layer_version="dummy_001",
    overwrite=True,
)

trials = (
    SweepTrial(
        name="all_standard",
        label="Trial 1: All Metrics (Standard)",
        description="All 6 structural metrics at 10% tolerance",
        threshold=0.10,
    ),
    SweepTrial(
        name="canopy_only",
        label="Trial 2: Canopy Height Only",
        description="Canopy height (ZQ95) at 10% tolerance",
        threshold=0.10,
        metrics=("zq95",),
    ),
)

report = run_merge_sweep(base, trials=trials)
print(report["summary"])
```

The demonstration sweep in `postobc_config.json` evaluates four forestry
and remote-sensing scenarios:

| Trial | Name | Metrics | Thresholds | Output Stands | Description |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Trial 1** | `all_standard` | All (6) | Global: 0.10 | 4 stands | Balanced multi-metric dissolve baseline |
| **Trial 2** | `canopy_only` | `zq95` | Global: 0.10 | 4 stands | Tree height structure only |
| **Trial 3** | `canopy_strict_vci` | `zq95`, `vci_1m` | ZQ95: 0.15, VCI: 0.03 | 6 stands | Relaxed canopy height + strict foliage density |
| **Trial 4** | `strict_structural` | `zq95`, `vci_1m` | Global: 0.02 | 14 stands | High-sensitivity micro-stand clustering |

Output artifacts generated by the sweep:

- `sandbox/output/isi_mu780_postOBC_merge_sweep_verdummy_001.gdb`:
  multi-layer sweep geodatabase.
- `sandbox/output/sweep_summary.json`: stand counts, metrics, tolerances,
  and runtimes.
- `sandbox/output/sweep_visualization.png`: extended 9-panel static figure.
- `sandbox/output/sweep_visualization.html`: interactive SVG map with tabs
  for each trial and hover attribute cards.

## Expected dummy execution results

For the unchanged dummy generator and default configuration, the workflow
is expected to produce approximately:

```text
256 intersection polygons
1774 directed neighbour relationships
4 merged forest stands
```

The Stage 1 destination dataset contains:

```text
intersected_dummy_001
polygon_neighbour_table_dummy_001
```

The intersection layer is expected to contain approximately:

```text
256 records
81 columns
```

The neighbour table is expected to contain approximately:

```text
1774 records
28 columns
```

Exact counts should be treated as fixture-specific. They can change if
dummy grid definitions, geometry handling, source attributes, or spatial
library behavior changes.

## Output contents

### Intersection layer

The intersection layer contains:

- polygon geometries created from the four-layer intersection;
- one `FID_*` field for each source segmentation layer; and
- source attributes prefixed by segmentation level, such as `L1_`, `L2_`,
  `L3_`, and `L4_`.

### Neighbour table

The neighbour table contains:

- `src_FID_*` fields identifying the source side;
- `nbr_FID_*` fields identifying the neighbour side;
- `LENGTH`, containing shared boundary length in metres;
- `NODE_COUNT`, containing the number of point-only contacts;
- `src_<attribute>` values;
- `nbr_<attribute>` values; and
- `src_nbr_abs_ratio_<attribute>` comparison values.

Neighbour relationships are bidirectional. If polygon A is a neighbour of
polygon B, the table contains both A-to-B and B-to-A records.

The comparison calculation is:

```text
abs(source - neighbour)
------------------------------------
(abs(source) + abs(neighbour)) / 2
```

The result is undefined when both values are zero or when either value is
missing. These cases are written as null values.

## Output behavior

If the destination already exists:

- `overwrite: false` skips execution when both expected output layers
  exist;
- `overwrite: false` raises an error when the destination is incomplete;
  and
- `overwrite: true` replaces the existing destination after the new output
  has been written successfully.

Outputs are first written to a temporary dataset. The temporary dataset is
published only after both output layers have been created successfully.
Sweep trials preserve layers written by earlier trials in the same sweep
geodatabase.

## Using another dataset

Create another JSON file using the same sections and point it to a
compatible source File Geodatabase:

```bash
postobc e2e --config production_config.json
```

No code changes are required when the source layer names, feature
geometry, coordinate reference system, and required attributes satisfy the
documented input contract.

## Runtime requirements

The workflow requires:

- Python 3.12 or later;
- GeoPandas;
- pandas;
- Pyogrio;
- PyProj;
- Shapely; and
- GDAL with the required output driver.

File Geodatabase writing through `OpenFileGDB` requires GDAL 3.6 or later.
GDAL 3.9 or later is recommended when preserving 64-bit integer fields for
recent ArcGIS Pro versions.
