# postobc — Polygon Neighbour Analysis

`postobc` is a Python package for multi-scale polygon analysis. Starting
from four nested segmentation layers of the same landscape, it builds an
intersection layer and a neighbour table, merges compatible neighbouring
polygons into forest stands, and produces publication-quality maps and an
interactive HTML viewer.

The project is designed for reproducible, configuration-driven runs: a
single JSON document describes the data, the tolerances, the sweep trials,
and the visual outputs, while the `postobc` command-line interface runs
any stage or the whole pipeline.

## What it does

| Stage | Command | Result |
| :--- | :--- | :--- |
| **Intersect** | `postobc intersect` | Four-level intersection layer plus a bidirectional neighbour table with symmetric relative attribute differences. |
| **Merge** | `postobc merge` | Rule-based merging of adjacent intersected polygons into cohesive stands, with configurable metrics and tolerances. |
| **Sweep** | `postobc sweep` | Several merge parameter combinations run side-by-side into one multi-layer geodatabase, with comparison graphics and a JSON summary. |
| **End-to-end** | `postobc e2e` | Intersect and merge in one run, with automatic visual exports. |

Visual outputs include a static multi-panel PNG comparison and a
self-contained interactive HTML map with layer toggles and hover
attributes.

## Requirements

- Python 3.12 or later
- GeoPandas, pandas, Pyogrio, PyProj, and Shapely (installed automatically)
- GDAL with writable `OpenFileGDB` support (GDAL 3.6 or later; 3.9 or
  later recommended for recent ArcGIS Pro compatibility)

## Installation

The project runs inside a dedicated virtual environment:

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .\.venv\Scripts\activate
pip install -e .
```

Install the test dependencies with `pip install -e ".[test]"`, or add
local notebook support with `pip install -e ".[notebook]"`.

## Quick demo

The repository ships with a synthetic four-layer dataset generator, so the
complete workflow can be tried without any external data. Run these
commands from the repository root:

```bash
# 1. generate the synthetic source dataset
python -m postobc.testing.dummy_data --overwrite

# 2. run the full pipeline and render its visuals
postobc e2e --config postobc_config.json
```

The run writes:

```text
sandbox/output/
├── isi_mu780_postOBC_intersect_verdummy_001.gdb   # Stage 1 outputs
├── isi_mu780_postOBC_merge_verdummy_001.gdb       # Stage 2 outputs
├── e2e_visualization.png                          # comparison graphic
└── e2e_visualization.html                         # interactive viewer
```

To explore merge parameters, run the bundled four-trial sweep:

```bash
postobc sweep --config postobc_config.json
```

This adds a sweep geodatabase, `sweep_summary.json`,
`sweep_visualization.png`, and `sweep_visualization.html` under
`sandbox/output/`.

## Command reference

```text
postobc {intersect,merge,sweep,e2e} [--config PATH] [--verbose]
```

| Option | Description |
| :--- | :--- |
| `--config`, `-c` | Configuration file; defaults to `postobc_config.json` in the current directory. |
| `--verbose`, `-v` | Enable debug-level logging. |
| `--no-visualize` | Skip visual exports for `merge`, `sweep`, and `e2e`. |

The CLI is also available as `python -m postobc`.

## Local interactive notebook

Run and inspect any stage interactively inside JupyterLab or VS Code
using [`notebooks/local_workflow.ipynb`](notebooks/local_workflow.ipynb):

```bash
pip install -e ".[notebook]"
jupyter lab notebooks/local_workflow.ipynb
```

Or invoke any stage directly from a notebook cell with inline parameter
overrides:

```python
import postobc.notebook as notebook

result = notebook.run(
    stage="e2e",
    threshold=0.08,
    metrics=("zq95", "vci_1m"),
)
```

For an interactive `ipywidgets` control panel, call
`notebook.launch_ui()`. Both modes display summary tables, comparison
PNGs, and the interactive SVG/HTML map inline.

## Configuration

All stages read the same JSON file, organised into `common`, `intersect`,
`merge`, `sweep`, and `visual` sections. Only the sections needed by the
selected stage are validated, so a merge-only or sweep-only configuration
does not need to repeat unrelated settings.

Because JSON cannot carry comments, the configuration is documented
field-by-field in the **[Configuration Reference](docs/configuration.md)**.
That guide covers every key, its type, default, validation rules, path
resolution, output naming, and ready-to-use stage recipes.

## Public API

The CLI is a thin wrapper around the package API, which can also be used
directly:

```python
from postobc import WorkflowConfig, run_workflow
from postobc import MergeConfig, run_merge
from postobc import SweepTrial, run_merge_sweep
```

Stage modules `postobc.intersect`, `postobc.merge`, and `postobc.visual`
expose the same symbols, and `postobc.configs.load_config` provides the
validated JSON loader used by the CLI.

## Documentation

- [Configuration Reference](docs/configuration.md) — every JSON field,
  default, and validation rule.
- [ADR-0001: Centralized configs and CLI packaging](docs/ADRs/ADR-0001-centralized-configs-and-cli-packaging.md)
- [ADR-0002: Retirement of the legacy root modules](docs/ADRs/ADR-0002-retire-legacy-root-modules.md)

## Project layout

```text
project-root/
├── src/postobc/
│   ├── cli.py                 # unified command-line dispatcher
│   ├── runner.py              # surface-agnostic stage runner and RunResult
│   ├── configs/               # schemas, parsers, overrides, and validators
│   ├── intersect/             # Stage 1: intersection and neighbours
│   ├── merge/                 # Stage 2: merging and parameter sweeps
│   ├── notebook/              # local Jupyter runner, display, and widget UI
│   ├── testing/               # synthetic dataset generation
│   └── visual/                # PNG and interactive HTML rendering
├── notebooks/                 # local interactive workflow notebooks
├── tests/
│   ├── unit/                  # fast, isolated tests
│   └── integration/           # end-to-end tests on synthetic data
├── docs/                      # configuration guide and ADRs
├── postobc_config.json        # default unified configuration
└── pyproject.toml
```

## Development and contributing

Contributions are welcome, whether they fix a bug, improve documentation,
or extend the workflows. See [CONTRIBUTING.md](CONTRIBUTING.md) for the
maintainer contact, review process, and contribution terms. The local
development workflow is:

1. **Set up the environment**

   ```bash
   python -m venv .venv
   source .venv/bin/activate        # Windows: .\.venv\Scripts\activate
   pip install -e ".[test]"
   ```

2. **Run the tests**

   ```bash
   python -m pytest
   ```

   Unit tests live in `tests/unit/` and avoid heavy I/O. End-to-end tests
   in `tests/integration/` run against synthetic data generated by
   `postobc.testing.dummy_data`. During development, prefer running the
   targeted tests for the modules you touched.

3. **Follow the repository conventions**

   - Keep every Python file's 20-line Crown copyright header verbatim.
   - Limit code lines to 80 characters and docstrings/comments to 72.
   - Organise imports into standard, third-party, and local groups.
   - Use `pathlib.Path` for filesystem paths.
   - Document public functions with Google-style docstrings.
   - Keep pull requests and commits tightly scoped.

4. **Put scratch work in `sandbox/`**

   Temporary scripts, notebooks, and generated artifacts belong in the
   git-ignored `sandbox/` directory, never in the repository root.

5. **Record architectural changes**

   New designs and breaking structural changes need an ADR under
   `docs/ADRs/`, following the format of the existing records.

6. **Write descriptive commits**

   Use a concise imperative header and bullet points that reference code
   symbols in backticks, for example:

   ```text
   fix(merge): handle empty candidate neighbour tables

   * guard `merge_intersected_polygons` against empty inputs
   * add regression coverage in `tests/unit/test_spatial.py`
   ```

By submitting a contribution, you agree that it is licensed under the
Apache License, Version 2.0, as described below.

## License

Copyright © His Majesty the King in right of Ontario, as represented by
the Minister of Natural Resources, 2026. © King's Printer for Ontario,
2026.

This project is released under the [Apache License, Version 2.0](LICENSE)
(SPDX identifier: `Apache-2.0`). You may obtain a copy of the license at
<https://www.apache.org/licenses/LICENSE-2.0>. Attribution details for
this distribution are recorded in [NOTICE](NOTICE).

Every Python source file must retain the verbatim 20-line Ontario Crown
copyright header at the top of the file. Third-party dependencies remain
under their own licenses.
