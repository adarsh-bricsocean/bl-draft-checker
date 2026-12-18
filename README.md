# B/L Draft Checker

A small, dependency-free Python library and CLI that compares the fields
on a **draft bill of lading (B/L)** against the fields on the source
documents (commercial invoice / packing list) and reports every
difference, classified as **material** or **cosmetic**.

Checking a draft B/L field by field before release is routine
freight-forwarding work: a wrong seal number, port or gross weight
found after sailing means a correction, amendment charges and delay,
while a shipper name in capitals with an extra full stop means nothing.
This tool separates the two so a human only has to act on the
differences that matter.

## What it checks

| Field | Canonical key | Common aliases accepted |
| --- | --- | --- |
| Shipper | `shipper` | `exporter` |
| Consignee | `consignee` | `buyer`, `importer` |
| Notify party | `notify` | `notify_party` |
| Port of loading | `pol` | `port_of_loading`, `loading_port` |
| Port of discharge | `pod` | `port_of_discharge`, `discharge_port` |
| Vessel | `vessel` | `vessel_name` |
| Voyage | `voyage` | `voyage_number`, `voyage_no` |
| Container | `container` | `container_number`, `container_no` |
| Seal | `seal` | `seal_number`, `seal_no` |
| Packages | `packages` | `number_of_packages`, `package_count` |
| Gross weight | `gross_weight` | `gross_weight_kg`, `weight_kg` |
| Marks & numbers | `marks` | `marks_and_numbers`, `shipping_marks` |

Keys are matched case-insensitively, with spaces and hyphens treated as
underscores, so `"Port of Loading"` and `"port-of-loading"` both work.
Unknown keys (invoice number, freight terms, ...) are ignored.

## Material vs cosmetic

- **Material** — a different fact: another party, port, vessel, voyage,
  container, seal, package count, gross weight or marks, or a field
  present on one side and missing/blank on the other. Material
  mismatches normally need a correction and make the CLI exit non-zero.
- **Cosmetic** — the same fact written differently: letter case,
  whitespace, line breaks or punctuation only
  (`"ACME EXPORTS PVT. LTD."` vs `"Acme Exports Pvt Ltd"`), spacing
  inside an identifier (`"EXMU 123456 7"` vs `"EXMU1234567"`), or number
  formatting (`"1,250.50 KG"` vs `1250.5`, `"250 cartons"` vs `250`).

Comparison normalises case, accents, whitespace and punctuation.
Package counts and gross weight are compared as numbers; gross weight
allows a small tolerance for rounding (default `0.01`, configurable).
A field absent from both sides is not checked.

## Features

- Library API (`check()`) taking plain dicts, plus a CLI taking two
  JSON files — extract fields from your documents however you like
  (manually, OCR, another system) and compare them here.
- Material/cosmetic classification with summary counts.
- Text report and `--json` report.
- Exit code `0` when there are no material mismatches, `1` when there
  are, `2` when an input file cannot be read or parsed — usable as a
  gate in a script or CI job.
- No third-party runtime dependencies. Python 3.9+.

## Install

From a checkout of this repository:

```bash
pip install .
```

For development (adds `pytest`):

```bash
pip install -e ".[dev]"
```

## CLI usage

```bash
bl-draft-check examples/draft_bl.json examples/invoice_packing_list.json
```

Output (the example draft has a transposed seal number, plus a few
formatting-only differences):

```text
COSMETIC Shipper: draft='ACME EXPORTS PVT. LTD., MUMBAI, INDIA' source='Acme Exports Pvt Ltd, Mumbai, India'
COSMETIC Port of loading (POL): draft='NHAVA SHEVA INDIA' source='Nhava Sheva, India'
COSMETIC Container: draft='EXMU 123456 7' source='EXMU1234567'
MATERIAL Seal: draft='SL123465' source='SL123456'
COSMETIC Packages: draft='250 cartons' source='250'
COSMETIC Gross weight: draft='1,250.50 KG' source='1250.5'
Summary: 12 field(s) checked, 1 material, 5 cosmetic.
Result: MATERIAL MISMATCHES FOUND
```

The exit code for this run is `1`, because of the material seal
mismatch. Options:

- `--json` — print the report as JSON (`ok`, `checked_fields`,
  `summary` counts, and a `mismatches` list with field, severity and
  both values).
- `--weight-tolerance KG` — largest gross-weight difference still
  treated as rounding (default `0.01`).

`python -m bl_draft_checker draft.json source.json` works too.

## Library usage

```python
from bl_draft_checker import check

draft = {"shipper": "ACME EXPORTS PVT. LTD.", "seal": "SL123465", "packages": "250 cartons"}
source = {"shipper": "Acme Exports Pvt Ltd", "seal": "SL123456", "packages": 250}

report = check(draft, source)
print(report.format_text())
print(report.ok, report.material_count, report.cosmetic_count)
```

Output:

```text
COSMETIC Shipper: draft='ACME EXPORTS PVT. LTD.' source='Acme Exports Pvt Ltd'
MATERIAL Seal: draft='SL123465' source='SL123456'
COSMETIC Packages: draft='250 cartons' source='250'
Summary: 3 field(s) checked, 1 material, 2 cosmetic.
Result: MATERIAL MISMATCHES FOUND
False 1 2
```

`report.mismatches` is a list of `Mismatch` objects (`field`,
`draft_value`, `source_value`, `severity`); `report.to_dict()` gives
the same data as the CLI's `--json` output. `check()` also accepts
`fields=[...]` to compare only some canonical fields, and
`weight_tolerance=...` to adjust the gross-weight rounding allowance.

See [`examples/example.py`](examples/example.py) and the example JSON
files in [`examples/`](examples/) for a full twelve-field check.

## Tests

```bash
python -m pytest
```

## Roadmap

- Multiple containers/seals per B/L (list-valued fields).
- Optional fields: B/L type (originals vs sea waybill), freight terms,
  place of receipt/delivery, HS code and cargo description.
- Configurable severity per field (for example, treat notify-party
  differences as cosmetic for "same as consignee" workflows).
- CSV input for the CLI, in addition to JSON.

## Contributing

Issues and pull requests are welcome. Please keep the library
dependency-free, add a test for any new comparison rule, and make sure
`python -m pytest` passes. If you propose a new field or alias, include
a small generic example of the values it should match.

## Licence

MIT — see [LICENSE](LICENSE).
