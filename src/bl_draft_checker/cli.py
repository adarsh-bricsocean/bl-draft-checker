"""Command-line interface: ``bl-draft-check draft.json source.json``."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, List, Optional

from .core import DEFAULT_WEIGHT_TOLERANCE, check

__all__ = ["main"]


def _load_json(path: str) -> Any:
    with Path(path).open(encoding="utf-8") as handle:
        return json.load(handle)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="bl-draft-check",
        description=(
            "Compare draft bill of lading fields (JSON) against "
            "invoice/packing-list fields (JSON) and report material "
            "and cosmetic mismatches."
        ),
    )
    parser.add_argument("draft", help="JSON file with the draft B/L fields")
    parser.add_argument(
        "source", help="JSON file with the invoice/packing-list fields"
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="print the report as JSON instead of text",
    )
    parser.add_argument(
        "--weight-tolerance",
        type=float,
        default=DEFAULT_WEIGHT_TOLERANCE,
        metavar="KG",
        help=(
            "largest gross-weight difference treated as rounding "
            f"(default: {DEFAULT_WEIGHT_TOLERANCE})"
        ),
    )
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    """Run the CLI.

    Exit codes: ``0`` no material mismatches, ``1`` material
    mismatches found, ``2`` a file could not be read or parsed.
    """
    args = build_parser().parse_args(argv)

    documents = {}
    for label, path in (("draft", args.draft), ("source", args.source)):
        try:
            documents[label] = _load_json(path)
        except OSError as exc:
            print(f"error: cannot read {path}: {exc.strerror or exc}",
                  file=sys.stderr)
            return 2
        except json.JSONDecodeError as exc:
            print(f"error: {path} is not valid JSON: {exc}", file=sys.stderr)
            return 2
        if not isinstance(documents[label], dict):
            print(f"error: {path} must contain a JSON object",
                  file=sys.stderr)
            return 2

    report = check(
        documents["draft"],
        documents["source"],
        weight_tolerance=args.weight_tolerance,
    )
    if args.json:
        print(json.dumps(report.to_dict(), indent=2))
    else:
        print(report.format_text())
    return 0 if report.ok else 1


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
