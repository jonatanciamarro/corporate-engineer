"""Wiring/smoke for traceability_contracts module (IMP-0125/0128/0129)."""

from pathlib import Path

from corporate_engineer.quality.traceability_contracts import (
    check_glossary_drift,
    check_spec_traceability,
    check_threat_traceability,
)


def test_traceability_contracts_exports_callable(tmp_path: Path) -> None:
    assert check_spec_traceability(tmp_path) == []
    assert check_threat_traceability(tmp_path) == []
    # glossary missing => WARN, but function is callable
    v = check_glossary_drift(tmp_path)
    assert v
