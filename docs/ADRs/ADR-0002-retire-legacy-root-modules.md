# ADR-0002: Retire Legacy Root Modules and Consolidate the `postobc` API

**Status:** Accepted — Implemented
**Date:** 2026-11-30

---

## Context & Problem Statement

ADR-0001 introduced the canonical `src/postobc` package, centralized
configurations, and a unified `postobc` CLI while deliberately preserving
the legacy root layout for a migration period. The repository therefore
carried two parallel implementations:

1. **Duplicated business modules**: `intersect/`, `merge/`, and `visual/`
   at the repository root contained variants of the same code now present
   under `src/postobc/`.
2. **Duplicated entry points**: `run_intersect.py`, `run_merge.py`, and
   `run_merge_sweep.py` re-implemented configuration loading and argument
   parsing outside the package, while the `postobc` CLI exposed only
   `intersect`, `merge`, and `e2e`.
3. **Fragmented configuration manifests**: `intersect_config.json` and
   `merge_config.json` duplicated the unified `postobc_config.json`, and
   `merge_sweep_config.json` used a separate flat schema that could not be
   expressed alongside the other stages.
4. **Unmigrated test surface**: `tests/test_rules.py`,
   `tests/test_spatial.py`, and `tests/test_workflow.py` imported the root
   modules and the `scripts.generate_dummy_data` helper, so the legacy
   layout could not be removed without breaking the suite.
5. **Missing packaged capabilities**: the merge parameter sweep and the
   synthetic dataset generator existed only as root scripts, which meant
   the package API was not yet a complete replacement.

The migration period described in ADR-0001 has concluded. The duplicated
modules have diverged (the `src/postobc` variants already include
configuration adapters, lint fixes, and unified CLI integration), making
the root copies a maintenance and correctness hazard.

---

## Decision Drivers

* **Single Source of Truth**: Every executable behaviour must live in the
  installed `postobc` package and be reachable through its public API or
  CLI.
* **Complete API Parity**: Removing root scripts must not drop the merge
  parameter sweep or synthetic dataset generation.
* **Centralized Configuration**: All stage settings, including sweep
  trials, belong in the schema-validated unified JSON document.
* **Test Boundary Compliance**: Tests must exercise `postobc` imports and
  respect the `tests/unit` versus `tests/integration` separation.
* **Import Hygiene**: The test configuration must no longer rely on the
  repository root being importable.

---

## Considered Options

1. **Option 1: Keep Root Modules as Deprecated Wrappers**
   *Leave thin `intersect/`, `merge/`, and `visual/` packages re-exporting
   `postobc` symbols.*
   *Rejected*: Perpetuates two import surfaces and contradicts the goal of
   a single packaged API; no downstream consumer remains in the
   repository.
2. **Option 2: Delete Root Modules Without Porting Missing Features**
   *Remove the legacy layout immediately and drop sweeps and dummy-data
   generation.*
   *Rejected*: Loses documented, tested functionality and breaks the
   synthetic integration-test fixture contract.
3. **Option 3: Port Missing Capabilities, Migrate Tests, Then Delete
   (Chosen)**
   *Add `postobc.merge.sweep` and `postobc.testing.dummy_data`, fold sweep
   settings into the unified configuration, migrate the test suite, verify
   parity, and then remove the root layout.*

---

## Decision Outcome

We adopted **Option 3**.

### 1. Packaged Capabilities

* Added `postobc.merge.sweep` exposing `run_merge_sweep` and
  `DEFAULT_SWEEP_TRIALS`. The orchestrator accepts either a resolved
  `MergeConfig` or a `RootConfig`, reuses `postobc.configs` schemas, and
  lazily imports merge execution and visualization internals.
* Added `postobc.testing.dummy_data` exposing `generate_dummy_dataset`,
  `parse_args`, and `main`, preserving the organic Voronoi and rectangular
  grid generators.
* Extended lazy exports in `postobc`, `postobc.merge`, and top-level
  `__all__` declarations, with centralized coverage in
  `tests/unit/test_lazy_imports.py`.

### 2. Centralized Sweep Configuration

* Added `SweepTrial` and `SweepConfig` to `postobc.configs.schemas`, with
  `RootConfig.sweep` as an optional stage block.
* Added parsing, path resolution, and validation for
  `sweep.destination_gdb_name`, `sweep.output_summary`,
  `sweep.output_image`, `sweep.output_html`, and `sweep.trials`.
* Added the `sweep` stage to `SUPPORTED_STAGES`; sweep validation requires
  the merge stage plus at least one uniquely named, non-negative-tolerance
  trial.
* Added the `postobc sweep` subcommand and `cli.run_sweep` adapter.
* Folded sweep destinations, outputs, and demonstration trials into
  `postobc_config.json`; `merge_sweep_config.json` was retired.

### 3. Retired Legacy Layout

Deleted from the repository root:

* `intersect/`, `merge/`, `visual/` implementation packages;
* `run_intersect.py`, `run_merge.py`, `run_merge_sweep.py`;
* `scripts/generate_dummy_data.py`;
* `intersect_config.json`, `merge_config.json`, `merge_sweep_config.json`.

### 4. Test-Suite Migration

* Moved rule and spatial unit tests to `tests/unit/` with
  `postobc.merge.*` imports.
* Moved end-to-end workflow tests and the synthetic dataset fixture to
  `tests/integration/`, importing `postobc.testing.dummy_data`.
* Added unit coverage for sweep configuration parsing/validation and CLI
  sweep dispatch, plus an integration test that drives the unified
  end-to-end CLI on synthetic data.
* Updated `pyproject.toml` so `pytest` uses only `src` on `pythonpath` and
  setuptools discovery is pinned to the `src` layout.

### 5. Documentation

* Rewrote `readme.md` around the package layout, unified CLI, and unified
  configuration; removed all references to root scripts and stale
  `scripts/visualize.py` instructions.
* Added this ADR and noted the conclusion of ADR-0001's coexistence
  period.

---

## Consequences & Trade-Offs

### Positive

* One import surface (`postobc.*`) and one CLI (`postobc`) for every
  workflow, including sweeps and synthetic data generation.
* Configuration validation, relative path resolution, and stage
  decoupling apply uniformly to all stages.
* The legacy duplication and its divergence risk are eliminated.
* The test suite is faster to reason about and no longer depends on the
  repository root being importable.

### Negative / Mitigations

* **Breaking import paths**: `import intersect`, `import merge`,
  `import visual`, and `run_*.py` invocations no longer work. Mitigated by
  the documented `postobc` public API and console entry point.
* **Breaking JSON manifests**: `intersect_config.json`,
  `merge_config.json`, and `merge_sweep_config.json` were removed.
  Mitigated by the `common`/`intersect`/`merge`/`sweep`/`visual` sections
  in `postobc_config.json` and by per-stage validation.
* **Sweep trials are now required** in a JSON sweep section rather than
  defaulting silently to the demonstration suite. Programmatic
  `run_merge_sweep` still defaults to `DEFAULT_SWEEP_TRIALS`.

---

## Verification

* Full suite: `python -m pytest` reports 34 passing tests across unit and
  integration suites.
* CLI smoke executions on the synthetic dataset produced Stage 1 layers,
  Stage 2 merged stands, sweep trial layers, summary JSON, PNG graphics,
  and interactive HTML viewers.
* All Python sources retain the verbatim Crown Copyright header and follow
  repository formatting and docstring conventions.
