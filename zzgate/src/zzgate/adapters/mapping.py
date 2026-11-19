"""Adapter field-mapping config parse + validation."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml


REQUIRED_ROOT_KEYS = ("adapter_type", "version", "entities")
REQUIRED_ENTITY_KEYS = ("source", "fields")
# UDM targets we expect for P0 master/docs mapping
REQUIRED_PRODUCT_FIELDS = ("sku_code", "name")
REQUIRED_PARTNER_FIELDS = ("partner_code", "name", "partner_role")
REQUIRED_DOC_HEADER_FIELDS = ("doc_no", "doc_type", "biz_date")


class MappingValidationError(ValueError):
    """Raised with a list of concrete missing/invalid items."""

    def __init__(self, errors: list[str]) -> None:
        self.errors = list(errors)
        msg = "mapping validation failed:\n- " + "\n- ".join(self.errors)
        super().__init__(msg)


@dataclass
class FieldMap:
    source: str
    target: str
    transform: str | None = None


@dataclass
class EntityMap:
    name: str
    source: str
    fields: list[FieldMap] = field(default_factory=list)
    extras: dict[str, Any] = field(default_factory=dict)

    def field_targets(self) -> set[str]:
        return {f.target for f in self.fields}


@dataclass
class MappingConfig:
    adapter_type: str
    version: int
    entities: dict[str, EntityMap]
    raw: dict[str, Any] = field(default_factory=dict)


def _as_mapping(data: Any, where: str) -> dict[str, Any]:
    if not isinstance(data, dict):
        raise MappingValidationError([f"{where}: expected mapping/object"])
    return data


def load_mapping_dict(data: dict[str, Any]) -> MappingConfig:
    errors: list[str] = []
    for key in REQUIRED_ROOT_KEYS:
        if key not in data:
            errors.append(f"missing root key: {key}")
    if errors:
        raise MappingValidationError(errors)

    adapter_type = data["adapter_type"]
    if not isinstance(adapter_type, str) or not adapter_type.strip():
        errors.append("adapter_type: must be non-empty string")

    version = data["version"]
    if not isinstance(version, int) or version < 1:
        errors.append("version: must be positive int")

    entities_raw = data.get("entities")
    if not isinstance(entities_raw, dict) or not entities_raw:
        errors.append("entities: must be a non-empty mapping")
        raise MappingValidationError(errors)

    entities: dict[str, EntityMap] = {}
    for name, ent in entities_raw.items():
        where = f"entities.{name}"
        if not isinstance(ent, dict):
            errors.append(f"{where}: expected mapping")
            continue
        for key in REQUIRED_ENTITY_KEYS:
            if key not in ent:
                errors.append(f"{where}: missing key '{key}'")
        source = ent.get("source")
        if source is not None and (not isinstance(source, str) or not source.strip()):
            errors.append(f"{where}.source: must be non-empty string")
        fields_raw = ent.get("fields")
        field_maps: list[FieldMap] = []
        if fields_raw is None:
            pass
        elif not isinstance(fields_raw, dict):
            errors.append(f"{where}.fields: expected mapping of target→source")
        else:
            for target, spec in fields_raw.items():
                if isinstance(spec, str):
                    field_maps.append(FieldMap(source=spec, target=str(target)))
                elif isinstance(spec, dict):
                    src = spec.get("source")
                    if not src:
                        errors.append(f"{where}.fields.{target}: missing 'source'")
                        continue
                    field_maps.append(
                        FieldMap(
                            source=str(src),
                            target=str(target),
                            transform=spec.get("transform"),
                        )
                    )
                else:
                    errors.append(f"{where}.fields.{target}: must be string or mapping")
        entities[str(name)] = EntityMap(
            name=str(name),
            source=str(source or ""),
            fields=field_maps,
            extras={k: v for k, v in ent.items() if k not in REQUIRED_ENTITY_KEYS},
        )

    # Domain-required targets when entity present
    if "md_product" in entities:
        have = entities["md_product"].field_targets()
        for req in REQUIRED_PRODUCT_FIELDS:
            if req not in have:
                errors.append(f"entities.md_product.fields: missing required target '{req}'")
    if "md_partner" in entities:
        have = entities["md_partner"].field_targets()
        for req in REQUIRED_PARTNER_FIELDS:
            if req not in have:
                errors.append(f"entities.md_partner.fields: missing required target '{req}'")
    if "doc_header" in entities:
        have = entities["doc_header"].field_targets()
        for req in REQUIRED_DOC_HEADER_FIELDS:
            if req not in have:
                errors.append(f"entities.doc_header.fields: missing required target '{req}'")

    if errors:
        raise MappingValidationError(errors)

    return MappingConfig(
        adapter_type=str(adapter_type),
        version=int(version),
        entities=entities,
        raw=data,
    )


def load_mapping_file(path: Path | str) -> MappingConfig:
    p = Path(path)
    if not p.is_file():
        raise MappingValidationError([f"mapping file not found: {p}"])
    data = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    data = _as_mapping(data, "root")
    return load_mapping_dict(data)


def apply_field_map(row: dict[str, Any], entity: EntityMap) -> dict[str, Any]:
    """Map a source row to UDM fields using entity FieldMap list."""
    out: dict[str, Any] = {}
    for fm in entity.fields:
        value = row.get(fm.source)
        if fm.transform == "yuan_to_fen" and value is not None and value != "":
            try:
                value = int(round(float(value) * 100))
            except (TypeError, ValueError):
                pass
        elif fm.transform == "str" and value is not None:
            value = str(value)
        out[fm.target] = value
    return out
