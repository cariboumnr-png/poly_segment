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
Runtime parameter override coercion and configuration resolution.

Layers sparse flat overrides from notebooks, widgets, or programmatic
callers over an optional base JSON configuration while preserving
relative path semantics and stage-scoped validation.

Public APIs:
    - `PARAM_MAP`: Mapping of flat override names to schema targets.
    - `coerce_flat_params`: Coerce flat parameters into nested sections.
    - `merge_config_dicts`: Deep-merge section overrides onto base dict.
    - `resolve_config`: Resolve base JSON and overrides into RootConfig.
'''

# standard imports
import dataclasses
import json
import pathlib
import typing
# local imports
import postobc.configs.parsers as parsers
import postobc.configs.schemas as schemas

PARAM_MAP: dict[str, tuple[str, str, str]] = {
    # common
    "mu": ("common", "mu", "int"),
    "output_format": ("common", "output_format", "str"),
    "overwrite": ("common", "overwrite", "bool"),
    "verbose": ("common", "verbose", "bool"),
    # intersect
    "source_folder": ("intersect", "source_folder", "path"),
    "source_gdb_name": ("intersect", "source_gdb_name", "str"),
    "source_layer_prefix": ("intersect", "source_layer_prefix", "str"),
    "object_level_merge": ("intersect", "object_level_merge", "int"),
    "destination_folder": ("intersect", "destination_folder", "path"),
    "gdb_version": ("intersect", "gdb_version", "str"),
    "table_version": ("intersect", "table_version", "str"),
    "destination_gdb_name": ("intersect", "destination_gdb_name", "str"),
    # merge
    "threshold": ("merge", "threshold", "float"),
    "metrics": ("merge", "metrics", "metrics"),
    "per_metric_thresholds": (
        "merge",
        "per_metric_thresholds",
        "per_metric_thresholds",
    ),
    "min_shared_length": ("merge", "min_shared_length", "float"),
    "merge_source_folder": ("merge", "source_folder", "path"),
    "merge_source_gdb_name": ("merge", "source_gdb_name", "str"),
    "source_layer": ("merge", "source_layer", "str"),
    "merge_destination_folder": ("merge", "destination_folder", "path"),
    "merge_gdb_version": ("merge", "gdb_version", "str"),
    "layer_version": ("merge", "layer_version", "str"),
    "output_layer_name": ("merge", "output_layer_name", "str"),
    "merge_destination_gdb_name": ("merge", "destination_gdb_name", "str"),
    # sweep
    "sweep_destination_gdb_name": ("sweep", "destination_gdb_name", "str"),
    "output_summary": ("sweep", "output_summary", "path"),
    "sweep_output_image": ("sweep", "output_image", "path"),
    "sweep_output_html": ("sweep", "output_html", "path"),
    "trials": ("sweep", "trials", "trials"),
    # visual
    "visualize": ("visual", "visualize", "bool"),
    "raw_gdb": ("visual", "raw_gdb", "path"),
    "output_image": ("visual", "output_image", "path"),
    "output_html": ("visual", "output_html", "path"),
}


# ----- public functions
def coerce_flat_params(
    params: typing.Mapping[str, typing.Any],
    *,
    base_dir: pathlib.Path | None = None,
    stage: str = "e2e",
) -> dict[str, dict[str, typing.Any]]:
    '''
    Coerce flat parameter overrides into nested configuration sections.

    Blank strings and ``None`` values are skipped so unset UI controls
    or keyword arguments do not overwrite base configuration values.

    Args:
        params:
            Mapping of flat override names (``PARAM_MAP``) to values.
        base_dir:
            Directory used to resolve relative override paths; defaults
            to current working directory.
        stage:
            Target pipeline stage controlling path routing.

    Returns:
        dict[str, dict[str, typing.Any]]:
            Nested section dict suitable for ``merge_config_dicts``.

    Raises:
        ValueError:
            If an unknown parameter name or invalid value is supplied.
    '''
    resolved_base = (base_dir or pathlib.Path.cwd()).resolve()
    nested: dict[str, dict[str, typing.Any]] = {}

    cleaned = _filter_active_params(params)
    for key, raw_val in cleaned.items():
        if key not in PARAM_MAP:
            raise ValueError(f"Unknown configuration override key: {key!r}.")

        _, _, kind = PARAM_MAP[key]
        coerced = _coerce_value(
            raw_val, kind=kind, name=key, base_dir=resolved_base
        )
        _route_override(
            nested=nested,
            key=key,
            coerced=coerced,
            cleaned=cleaned,
            stage=stage,
        )

    return nested


def merge_config_dicts(
    base: typing.Mapping[str, typing.Any],
    overrides: typing.Mapping[str, typing.Mapping[str, typing.Any]],
) -> dict[str, typing.Any]:
    '''
    Merge section-level overrides onto a base configuration dictionary.

    Args:
        base:
            Base JSON-like configuration dictionary.
        overrides:
            Nested section overrides keyed by section name.

    Returns:
        dict[str, typing.Any]:
            New merged configuration dictionary without mutating inputs.
    '''
    merged: dict[str, typing.Any] = {}
    for key, val in base.items():
        if isinstance(val, dict):
            merged[key] = dict(val)
        else:
            merged[key] = val

    for section, fields in overrides.items():
        existing = merged.get(section)
        if isinstance(existing, dict):
            merged_section = dict(existing)
        elif existing is None:
            merged_section = {}
        else:
            raise TypeError(
                f"Base configuration section {section!r} must be an object."
            )
        merged_section.update(fields)
        merged[section] = merged_section

    return merged


def resolve_config(
    stage: str = "e2e",
    *,
    config_path: pathlib.Path | str | None = None,
    config_dict: dict[str, typing.Any] | None = None,
    overrides: typing.Mapping[str, typing.Any] | None = None,
    base_dir: pathlib.Path | None = None,
) -> schemas.RootConfig:
    '''
    Load optional base configuration, apply overrides, and validate.

    Relative paths inside a JSON file resolve against the JSON file's
    directory, whereas relative paths supplied via ``overrides`` resolve
    against ``base_dir`` (defaulting to the current working directory).

    Args:
        stage:
            Target execution stage (``intersect``, ``merge``, ``sweep``,
            or ``e2e``).
        config_path:
            Optional path to a JSON configuration file.
        config_dict:
            Optional in-memory base configuration dictionary.
        overrides:
            Optional flat parameter overrides mapped via ``PARAM_MAP``.
        base_dir:
            Optional directory for resolving relative paths in
            ``config_dict`` and ``overrides``.

    Returns:
        schemas.RootConfig:
            Parsed and stage-validated configuration container.

    Raises:
        ValueError:
            If both ``config_path`` and ``config_dict`` are supplied,
            or if JSON syntax or configuration fields fail validation.
        FileNotFoundError:
            If ``config_path`` does not exist on disk.
    '''
    if config_path is not None and config_dict is not None:
        raise ValueError(
            "Provide either 'config_path' or 'config_dict', not both."
        )

    cwd_base = (base_dir or pathlib.Path.cwd()).resolve()
    if config_path is not None:
        base_raw, json_base_dir = _read_json_dict(pathlib.Path(config_path))
    elif config_dict is not None:
        if not isinstance(config_dict, dict):
            raise TypeError("Configuration root must be a JSON object.")
        base_raw = config_dict
        json_base_dir = cwd_base
    else:
        base_raw = {}
        json_base_dir = cwd_base

    if overrides:
        nested_overrides = coerce_flat_params(
            overrides,
            base_dir=cwd_base,
            stage=stage,
        )
        merged = merge_config_dicts(base_raw, nested_overrides)
    else:
        merged = merge_config_dicts(base_raw, {})

    return parsers.parse_dict(merged, base_dir=json_base_dir, stage=stage)


# ----- private helpers
def _filter_active_params(
    params: typing.Mapping[str, typing.Any],
) -> dict[str, typing.Any]:
    '''Drop None and blank string values from raw override mapping.'''
    cleaned: dict[str, typing.Any] = {}
    for key, val in params.items():
        if val is None:
            continue
        if isinstance(val, str) and not val.strip():
            continue
        cleaned[key] = val
    return cleaned


def _route_override(
    nested: dict[str, dict[str, typing.Any]],
    key: str,
    coerced: typing.Any,
    cleaned: dict[str, typing.Any],
    stage: str,
) -> None:
    '''Assign coerced override value into stage-appropriate section.'''
    section, field, _ = PARAM_MAP[key]
    if (
        key == "destination_folder"
        and "merge_destination_folder" not in cleaned
    ):
        if stage in {"merge", "sweep"}:
            nested.setdefault("merge", {})["destination_folder"] = coerced
            return
        if stage == "e2e":
            nested.setdefault("intersect", {})["destination_folder"] = coerced
            nested.setdefault("merge", {})["destination_folder"] = coerced
            return

    if (
        key == "source_folder"
        and "merge_source_folder" not in cleaned
        and stage in {"merge", "sweep"}
    ):
        nested.setdefault("merge", {})["source_folder"] = coerced
        return

    nested.setdefault(section, {})[field] = coerced


def _read_json_dict(
    config_path: pathlib.Path,
) -> tuple[dict[str, typing.Any], pathlib.Path]:
    '''Read JSON config file and return dict with parent directory.'''
    resolved_path = config_path.resolve()
    if not resolved_path.is_file():
        raise FileNotFoundError(
            f"Configuration file not found: {resolved_path}"
        )

    try:
        with resolved_path.open(encoding="utf-8") as stream:
            raw_dict = json.load(stream)
    except json.JSONDecodeError as err:
        raise ValueError(
            f"Invalid JSON in {resolved_path}: line {err.lineno}: {err.msg}"
        ) from err

    if not isinstance(raw_dict, dict):
        raise TypeError("Configuration root must be a JSON object.")

    return raw_dict, resolved_path.parent


def _coerce_value(
    value: typing.Any,
    *,
    kind: str,
    name: str,
    base_dir: pathlib.Path,
) -> typing.Any:
    '''Coerce single override value according to its schema kind.'''
    if kind == "path":
        return _coerce_path(value, name, base_dir)

    coercers: dict[str, typing.Callable[[typing.Any, str], typing.Any]] = {
        "bool": _coerce_bool,
        "int": _coerce_int,
        "float": _coerce_float,
        "str": _coerce_str,
        "metrics": _coerce_metrics,
        "per_metric_thresholds": _coerce_per_metric_thresholds,
        "trials": _coerce_trials,
    }
    coercer = coercers.get(kind)
    if coercer is None:
        raise ValueError(f"Unsupported coercion kind {kind!r} for {name!r}.")
    return coercer(value, name)


def _coerce_bool(value: typing.Any, name: str) -> bool:
    '''Coerce boolean or boolean-like string.'''
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        norm = value.strip().lower()
        if norm in {"true", "1", "yes"}:
            return True
        if norm in {"false", "0", "no"}:
            return False
    raise ValueError(f"Override {name!r} must be a boolean.")


def _coerce_int(value: typing.Any, name: str) -> int:
    '''Coerce integer or integer string, rejecting booleans.'''
    if isinstance(value, bool):
        raise ValueError(f"Override {name!r} must be an integer.")
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        try:
            return int(value.strip())
        except ValueError as err:
            raise ValueError(
                f"Override {name!r} must be an integer."
            ) from err
    raise ValueError(f"Override {name!r} must be an integer.")


def _coerce_float(value: typing.Any, name: str) -> float:
    '''Coerce number or numeric string, rejecting booleans.'''
    if isinstance(value, bool):
        raise ValueError(f"Override {name!r} must be a number.")
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value.strip())
        except ValueError as err:
            raise ValueError(
                f"Override {name!r} must be a number."
            ) from err
    raise ValueError(f"Override {name!r} must be a number.")


def _coerce_str(value: typing.Any, name: str) -> str:
    '''Coerce non-empty string value.'''
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Override {name!r} must be a non-empty string.")
    return value.strip()


def _coerce_path(
    value: typing.Any,
    name: str,
    base_dir: pathlib.Path,
) -> str:
    '''Coerce Path or string into an absolute resolved path string.'''
    if isinstance(value, pathlib.Path):
        path_val = value
    elif isinstance(value, str) and value.strip():
        path_val = pathlib.Path(value.strip())
    else:
        raise ValueError(f"Override {name!r} must be a valid path.")

    if not path_val.is_absolute():
        path_val = base_dir / path_val
    return str(path_val.resolve())


def _coerce_metrics(
    value: typing.Any,
    name: str,
) -> list[str] | None:
    '''Coerce metrics collection or comma-separated string.'''
    if isinstance(value, str):
        stripped = value.strip()
        if stripped.lower() == "all":
            return None
        parts = [item.strip() for item in stripped.split(",") if item.strip()]
        return parts or None

    if isinstance(value, (list, tuple, set)):
        items = [str(item).strip() for item in value if str(item).strip()]
        if any(item.lower() == "all" for item in items):
            return None
        return items or None

    raise ValueError(
        f"Override {name!r} must be a string or sequence of metric names."
    )


def _coerce_per_metric_thresholds(
    value: typing.Any,
    name: str,
) -> dict[str, float]:
    '''Coerce per-metric tolerance mapping from dict, JSON, or key=val.'''
    if isinstance(value, dict):
        return {str(k).strip(): float(v) for k, v in value.items()}

    if isinstance(value, str):
        stripped = value.strip()
        if stripped.startswith("{"):
            try:
                parsed = json.loads(stripped)
            except json.JSONDecodeError as err:
                raise ValueError(
                    f"Override {name!r} has invalid JSON: {err.msg}"
                ) from err
            if not isinstance(parsed, dict):
                raise ValueError(
                    f"Override {name!r} JSON must be an object."
                )
            return {str(k).strip(): float(v) for k, v in parsed.items()}

        result: dict[str, float] = {}
        for item in stripped.split(","):
            entry = item.strip()
            if not entry:
                continue
            if "=" not in entry:
                raise ValueError(
                    f"Override {name!r} entries must use key=value syntax."
                )
            metric, tol_str = entry.split("=", 1)
            result[metric.strip()] = _coerce_float(tol_str, name)
        return result

    raise ValueError(
        f"Override {name!r} must be a mapping, JSON object, or key=value list."
    )


def _coerce_trials(
    value: typing.Any,
    name: str,
) -> list[dict[str, typing.Any]]:
    '''Coerce sweep trials from JSON or SweepTrial sequence.'''
    raw_items: typing.Any = value
    if isinstance(value, str):
        try:
            raw_items = json.loads(value.strip())
        except json.JSONDecodeError as err:
            raise ValueError(
                f"Override {name!r} has invalid JSON: {err.msg}"
            ) from err

    if not isinstance(raw_items, (list, tuple)):
        raise ValueError(f"Override {name!r} must be a list of trial objects.")

    normalized: list[dict[str, typing.Any]] = []
    for item in raw_items:
        if isinstance(item, schemas.SweepTrial):
            item_dict = dataclasses.asdict(item)
            if item_dict.get("metrics") is not None:
                item_dict["metrics"] = list(item_dict["metrics"])
            normalized.append(item_dict)
        elif isinstance(item, dict):
            normalized.append(dict(item))
        else:
            raise ValueError(
                f"Each trial in override {name!r} must be a dict or SweepTrial."
            )
    return normalized
