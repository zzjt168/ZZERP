"""Mapping parse + concrete missing-field errors."""

from __future__ import annotations

from pathlib import Path

import pytest

from zzgate.adapters.mapping import (
    MappingValidationError,
    apply_field_map,
    load_mapping_dict,
    load_mapping_file,
)

ROOT = Path(__file__).resolve().parents[2]


def test_example_mapping_loads() -> None:
    cfg = load_mapping_file(ROOT / "config" / "mapping.example.yaml")
    assert cfg.adapter_type == "csv"
    assert "md_product" in cfg.entities
    assert "sku_code" in cfg.entities["md_product"].field_targets()


def test_missing_root_keys_named() -> None:
    with pytest.raises(MappingValidationError) as ei:
        load_mapping_dict({"adapter_type": "csv"})
    text = str(ei.value)
    assert "missing root key: version" in text
    assert "missing root key: entities" in text


def test_missing_product_targets_named() -> None:
    with pytest.raises(MappingValidationError) as ei:
        load_mapping_dict(
            {
                "adapter_type": "csv",
                "version": 1,
                "entities": {
                    "md_product": {
                        "source": "p.csv",
                        "fields": {"sku_code": "货号"},  # missing name
                    }
                },
            }
        )
    assert "entities.md_product.fields: missing required target 'name'" in str(ei.value)


def test_missing_entity_source_named() -> None:
    with pytest.raises(MappingValidationError) as ei:
        load_mapping_dict(
            {
                "adapter_type": "csv",
                "version": 1,
                "entities": {
                    "md_partner": {
                        "fields": {
                            "partner_code": "a",
                            "name": "b",
                            "partner_role": "c",
                        }
                    }
                },
            }
        )
    assert "entities.md_partner: missing key 'source'" in str(ei.value)


def test_apply_yuan_to_fen() -> None:
    cfg = load_mapping_file(ROOT / "config" / "mapping.example.yaml")
    ent = cfg.entities["md_product"]
    mapped = apply_field_map(
        {"货号": "S1", "品名": "n", "零售价": "1.50", "成本价": "0.80"},
        ent,
    )
    assert mapped["list_price_fen"] == 150
    assert mapped["unit_cost_fen"] == 80
