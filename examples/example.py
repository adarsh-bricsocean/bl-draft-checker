"""Check the example draft B/L against the example invoice/packing list.

Run from the repository root after installing the package
(``pip install .``), or with ``PYTHONPATH=src``:

    python examples/example.py

The example draft has one material mismatch (a transposed seal number)
and a few cosmetic ones (case, punctuation and number formatting), so
the report below shows both kinds.
"""

import json
from pathlib import Path

from bl_draft_checker import check

HERE = Path(__file__).parent


def load(name):
    with (HERE / name).open(encoding="utf-8") as handle:
        return json.load(handle)


def main():
    draft = load("draft_bl.json")
    source = load("invoice_packing_list.json")
    report = check(draft, source)
    print(report.format_text())
    print(f"Material mismatches: {report.material_count}")
    print(f"Cosmetic mismatches: {report.cosmetic_count}")


if __name__ == "__main__":
    main()
