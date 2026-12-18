"""Compare draft bill of lading (B/L) fields against source-document fields.

The source document is typically the commercial invoice / packing list.
Both sides are plain ``dict`` objects (for example, loaded from JSON), so
this module has no dependency on any particular document format or OCR
tool: extract the fields however you like, then compare them here.

Each difference is classified as:

* ``material`` -- a different fact: another party, port, vessel, voyage,
  container, seal, package count, gross weight or marks. A material
  mismatch on a draft B/L normally needs a correction before release.
* ``cosmetic`` -- the same fact written differently: letter case,
  whitespace, line breaks or punctuation only (for example
  ``"ACME EXPORTS PVT. LTD."`` vs ``"Acme Exports Pvt Ltd"``). Cosmetic
  differences are reported so a human can eyeball them, but they do not
  fail the check.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

__all__ = [
    "FIELDS",
    "Mismatch",
    "Report",
    "check",
    "normalise",
]

#: Canonical field names, in the order they are reported.
FIELDS: Tuple[str, ...] = (
    "shipper",
    "consignee",
    "notify",
    "pol",
    "pod",
    "vessel",
    "voyage",
    "container",
    "seal",
    "packages",
    "gross_weight",
    "marks",
)

#: Human-readable label for each canonical field.
LABELS: Dict[str, str] = {
    "shipper": "Shipper",
    "consignee": "Consignee",
    "notify": "Notify party",
    "pol": "Port of loading (POL)",
    "pod": "Port of discharge (POD)",
    "vessel": "Vessel",
    "voyage": "Voyage",
    "container": "Container",
    "seal": "Seal",
    "packages": "Packages",
    "gross_weight": "Gross weight",
    "marks": "Marks & numbers",
}

#: Alternative key spellings accepted for each canonical field. Keys are
#: matched case-insensitively, with spaces and hyphens treated as
#: underscores, so ``"Port of Loading"`` and ``"port-of-loading"`` both
#: map to ``pol``.
ALIASES: Dict[str, Tuple[str, ...]] = {
    "shipper": ("shipper", "exporter"),
    "consignee": ("consignee", "buyer", "importer"),
    "notify": ("notify", "notify_party", "notifyparty"),
    "pol": ("pol", "port_of_loading", "loading_port", "port_of_receipt"),
    "pod": ("pod", "port_of_discharge", "discharge_port", "destination_port"),
    "vessel": ("vessel", "vessel_name", "ship", "ship_name"),
    "voyage": ("voyage", "voyage_number", "voyage_no", "voy"),
    "container": ("container", "container_number", "container_no", "cntr"),
    "seal": ("seal", "seal_number", "seal_no"),
    "packages": (
        "packages",
        "package_count",
        "number_of_packages",
        "no_of_packages",
        "pkgs",
        "quantity",
    ),
    "gross_weight": (
        "gross_weight",
        "gross_weight_kg",
        "gross_wt",
        "weight",
        "weight_kg",
    ),
    "marks": ("marks", "marks_and_numbers", "marks_numbers", "shipping_marks"),
}

_ALIAS_TO_FIELD: Dict[str, str] = {
    alias: canonical for canonical, aliases in ALIASES.items() for alias in aliases
}

#: Fields compared as numbers rather than text.
_NUMERIC_FIELDS = frozenset({"packages", "gross_weight"})

#: Default tolerance for gross weight, in the unit the values are given
#: in (kilograms in the examples). A difference larger than this is
#: material; a smaller one is treated as rounding / formatting.
DEFAULT_WEIGHT_TOLERANCE = 0.01


def _canonical_key(key: Any) -> str:
    return re.sub(r"[\s\-]+", "_", str(key).strip().lower())


def _extract(document: Mapping[str, Any]) -> Dict[str, Any]:
    """Pick the known fields out of *document*, resolving aliases."""
    found: Dict[str, Any] = {}
    for key, value in document.items():
        canonical = _ALIAS_TO_FIELD.get(_canonical_key(key))
        # First spelling wins, so an explicit canonical key listed before
        # an alias is not overwritten by the alias.
        if canonical is not None and canonical not in found:
            found[canonical] = value
    return found


def normalise(value: Any) -> str:
    """Return a comparison form of *value*.

    Lower-cases, strips accents, replaces every run of non-alphanumeric
    characters (spaces, punctuation, line breaks) with a single space,
    and trims the ends. Two values that normalise to the same string
    differ only cosmetically.
    """
    text = unicodedata.normalize("NFKD", str(value))
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = text.lower()
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return text.strip()


def _is_blank(value: Any) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())


def _parse_number(value: Any) -> Optional[float]:
    """Best-effort numeric value of *value*, or ``None``.

    Accepts numbers as-is and strings such as ``"1,250.50 KG"``,
    ``"250 CARTONS"`` or ``"1250.5kg"``. Thousands separators (commas)
    are ignored. A string with no digits at all returns ``None``.
    """
    if isinstance(value, bool):  # bool is an int subclass; never a weight
        return None
    if isinstance(value, (int, float)):
        return float(value)
    match = re.search(r"-?\d[\d,]*(?:\.\d+)?", str(value))
    if match is None:
        return None
    try:
        return float(match.group(0).replace(",", ""))
    except ValueError:
        return None


@dataclass(frozen=True)
class Mismatch:
    """One field that differs between the draft B/L and the source."""

    field: str
    draft_value: Any
    source_value: Any
    severity: str  # "material" or "cosmetic"

    @property
    def label(self) -> str:
        return LABELS.get(self.field, self.field)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "field": self.field,
            "label": self.label,
            "severity": self.severity,
            "draft_value": self.draft_value,
            "source_value": self.source_value,
        }


@dataclass
class Report:
    """Result of :func:`check`."""

    mismatches: List[Mismatch] = field(default_factory=list)
    checked_fields: List[str] = field(default_factory=list)

    @property
    def material(self) -> List[Mismatch]:
        return [m for m in self.mismatches if m.severity == "material"]

    @property
    def cosmetic(self) -> List[Mismatch]:
        return [m for m in self.mismatches if m.severity == "cosmetic"]

    @property
    def material_count(self) -> int:
        return len(self.material)

    @property
    def cosmetic_count(self) -> int:
        return len(self.cosmetic)

    @property
    def ok(self) -> bool:
        """True when there are no material mismatches."""
        return self.material_count == 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "ok": self.ok,
            "checked_fields": list(self.checked_fields),
            "summary": {
                "checked": len(self.checked_fields),
                "material": self.material_count,
                "cosmetic": self.cosmetic_count,
            },
            "mismatches": [m.to_dict() for m in self.mismatches],
        }

    def format_text(self) -> str:
        """Human-readable report, as printed by the CLI."""
        lines: List[str] = []
        for mismatch in self.mismatches:
            lines.append(
                f"{mismatch.severity.upper():8} {mismatch.label}: "
                f"draft={_display(mismatch.draft_value)} "
                f"source={_display(mismatch.source_value)}"
            )
        if not self.mismatches:
            lines.append("No mismatches.")
        lines.append(
            f"Summary: {len(self.checked_fields)} field(s) checked, "
            f"{self.material_count} material, "
            f"{self.cosmetic_count} cosmetic."
        )
        lines.append(
            "Result: OK" if self.ok else "Result: MATERIAL MISMATCHES FOUND"
        )
        return "\n".join(lines)


def _display(value: Any) -> str:
    if _is_blank(value):
        return "(missing)"
    # Collapse internal whitespace so multi-line addresses and marks
    # stay on one report line.
    return repr(re.sub(r"\s+", " ", str(value)).strip())


def _classify_text(draft_value: Any, source_value: Any) -> Optional[str]:
    if str(draft_value) == str(source_value):
        return None
    draft_norm = normalise(draft_value)
    source_norm = normalise(source_value)
    if draft_norm == source_norm:
        return "cosmetic"
    # Same letters/digits in the same order, grouped differently --
    # e.g. container "EXMU 123456 7" vs "EXMU1234567", or a voyage
    # written "012 E" vs "012E". Still only formatting.
    if draft_norm.replace(" ", "") == source_norm.replace(" ", ""):
        return "cosmetic"
    return "material"


def _classify_numeric(
    field_name: str, draft_value: Any, source_value: Any, weight_tolerance: float
) -> Optional[str]:
    draft_number = _parse_number(draft_value)
    source_number = _parse_number(source_value)
    if draft_number is None or source_number is None:
        # Not parseable as numbers: fall back to the text rules.
        return _classify_text(draft_value, source_value)
    tolerance = weight_tolerance if field_name == "gross_weight" else 0.0
    if abs(draft_number - source_number) > tolerance:
        return "material"
    # Same number: identical spelling is a match, anything else
    # (``1000`` vs ``"1,000.00 KG"``) is cosmetic.
    if str(draft_value) == str(source_value):
        return None
    return "cosmetic"


def check(
    draft: Mapping[str, Any],
    source: Mapping[str, Any],
    *,
    fields: Optional[Sequence[str]] = None,
    weight_tolerance: float = DEFAULT_WEIGHT_TOLERANCE,
) -> Report:
    """Compare draft B/L *draft* against source-document *source*.

    Both arguments are mappings of field name to value, as loaded from
    JSON or built by hand. Recognised fields are :data:`FIELDS`, plus
    the aliases in :data:`ALIASES`; unknown keys are ignored. A field
    present on only one side (or blank on one side) is a material
    mismatch; a field absent from both sides is not checked.

    ``fields`` optionally restricts the comparison to the named
    canonical fields. ``weight_tolerance`` is the largest gross-weight
    difference still treated as rounding rather than a material
    mismatch.
    """
    if not isinstance(draft, Mapping) or not isinstance(source, Mapping):
        raise TypeError("draft and source must be mappings (dict-like)")

    wanted = list(FIELDS if fields is None else fields)
    unknown = [name for name in wanted if name not in FIELDS]
    if unknown:
        raise ValueError(f"unknown field(s): {', '.join(unknown)}")

    draft_fields = _extract(draft)
    source_fields = _extract(source)

    report = Report()
    for name in wanted:
        draft_value = draft_fields.get(name)
        source_value = source_fields.get(name)
        if _is_blank(draft_value) and _is_blank(source_value):
            continue
        report.checked_fields.append(name)

        if _is_blank(draft_value) or _is_blank(source_value):
            severity: Optional[str] = "material"
        elif name in _NUMERIC_FIELDS:
            severity = _classify_numeric(
                name, draft_value, source_value, weight_tolerance
            )
        else:
            severity = _classify_text(draft_value, source_value)

        if severity is not None:
            report.mismatches.append(
                Mismatch(
                    field=name,
                    draft_value=draft_value,
                    source_value=source_value,
                    severity=severity,
                )
            )
    return report
