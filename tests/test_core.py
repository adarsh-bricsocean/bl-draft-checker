import pytest

from bl_draft_checker import check, normalise

SOURCE = {
    "shipper": "Acme Exports Pvt Ltd, Mumbai, India",
    "consignee": "Example Imports LLC, Dubai, UAE",
    "notify": "Example Imports LLC, Dubai, UAE",
    "pol": "Nhava Sheva, India",
    "pod": "Jebel Ali, UAE",
    "vessel": "MV Example Star",
    "voyage": "012E",
    "container": "EXMU1234567",
    "seal": "SL123456",
    "packages": 250,
    "gross_weight": 1250.5,
    "marks": "ACME/DXB/001-250",
}


def draft_with(**changes):
    draft = dict(SOURCE)
    draft.update(changes)
    return draft


def test_identical_documents_have_no_mismatches():
    report = check(dict(SOURCE), SOURCE)
    assert report.ok
    assert report.mismatches == []
    assert report.material_count == 0
    assert report.cosmetic_count == 0
    assert len(report.checked_fields) == 12


def test_case_and_punctuation_only_is_cosmetic():
    report = check(
        draft_with(shipper="ACME EXPORTS PVT. LTD., MUMBAI, INDIA"), SOURCE
    )
    assert report.ok
    assert report.material_count == 0
    assert report.cosmetic_count == 1
    assert report.cosmetic[0].field == "shipper"


def test_whitespace_and_line_breaks_are_cosmetic():
    report = check(
        draft_with(consignee="Example  Imports LLC,\nDubai,   UAE"), SOURCE
    )
    assert report.cosmetic_count == 1
    assert report.material_count == 0


def test_different_party_is_material():
    report = check(draft_with(consignee="Other Imports LLC, Dubai, UAE"), SOURCE)
    assert not report.ok
    assert report.material_count == 1
    assert report.material[0].field == "consignee"


def test_different_port_is_material():
    report = check(draft_with(pod="Khalifa Port, UAE"), SOURCE)
    assert report.material_count == 1
    assert report.material[0].field == "pod"


def test_different_vessel_and_voyage_are_material():
    report = check(draft_with(vessel="MV Other Star", voyage="013E"), SOURCE)
    assert report.material_count == 2
    assert {m.field for m in report.material} == {"vessel", "voyage"}


def test_container_spacing_is_cosmetic_but_new_number_is_material():
    cosmetic = check(draft_with(container="EXMU 123456 7"), SOURCE)
    assert cosmetic.cosmetic_count == 1
    assert cosmetic.material_count == 0

    material = check(draft_with(container="EXMU7654321"), SOURCE)
    assert material.material_count == 1
    assert material.material[0].field == "container"


def test_different_seal_is_material():
    report = check(draft_with(seal="SL123465"), SOURCE)
    assert report.material_count == 1
    assert report.material[0].field == "seal"


def test_package_count_parsing_and_mismatch():
    cosmetic = check(draft_with(packages="250 cartons"), SOURCE)
    assert cosmetic.cosmetic_count == 1
    assert cosmetic.material_count == 0

    material = check(draft_with(packages=249), SOURCE)
    assert material.material_count == 1
    assert material.material[0].field == "packages"


def test_gross_weight_formatting_is_cosmetic():
    report = check(draft_with(gross_weight="1,250.50 KG"), SOURCE)
    assert report.cosmetic_count == 1
    assert report.material_count == 0


def test_gross_weight_difference_is_material():
    report = check(draft_with(gross_weight=1251.5), SOURCE)
    assert report.material_count == 1
    assert report.material[0].field == "gross_weight"


def test_gross_weight_within_tolerance_is_not_material():
    report = check(draft_with(gross_weight=1250.505), SOURCE)
    assert report.material_count == 0
    # A wider custom tolerance also absorbs a larger rounding gap.
    report = check(
        draft_with(gross_weight=1250.9), SOURCE, weight_tolerance=0.5
    )
    assert report.material_count == 0


def test_different_marks_are_material():
    report = check(draft_with(marks="ACME/DXB/251-500"), SOURCE)
    assert report.material_count == 1
    assert report.material[0].field == "marks"


def test_missing_field_on_one_side_is_material():
    draft = draft_with()
    del draft["seal"]
    report = check(draft, SOURCE)
    assert report.material_count == 1
    assert report.material[0].field == "seal"
    assert report.material[0].draft_value is None


def test_blank_field_is_treated_as_missing():
    report = check(draft_with(notify="   "), SOURCE)
    assert report.material_count == 1
    assert report.material[0].field == "notify"


def test_field_absent_from_both_sides_is_not_checked():
    draft = draft_with()
    source = dict(SOURCE)
    del draft["marks"]
    del source["marks"]
    report = check(draft, source)
    assert report.ok
    assert "marks" not in report.checked_fields
    assert len(report.checked_fields) == 11


def test_aliases_and_key_spellings_are_resolved():
    draft = {
        "Shipper": SOURCE["shipper"],
        "notify party": SOURCE["notify"],
        "Port of Loading": SOURCE["pol"],
        "port-of-discharge": SOURCE["pod"],
        "container_number": SOURCE["container"],
        "seal_no": SOURCE["seal"],
        "number_of_packages": SOURCE["packages"],
        "gross_weight_kg": SOURCE["gross_weight"],
        "marks_and_numbers": SOURCE["marks"],
    }
    report = check(draft, SOURCE)
    # Consignee, vessel and voyage are missing from the draft.
    assert {m.field for m in report.material} == {
        "consignee",
        "vessel",
        "voyage",
    }
    assert report.cosmetic_count == 0


def test_unknown_keys_are_ignored():
    draft = draft_with(invoice_number="INV-001", freight="prepaid")
    report = check(draft, SOURCE)
    assert report.ok
    assert len(report.checked_fields) == 12


def test_fields_argument_restricts_the_check():
    report = check(
        draft_with(seal="SL999999", pod="Khalifa Port, UAE"),
        SOURCE,
        fields=["seal"],
    )
    assert report.checked_fields == ["seal"]
    assert report.material_count == 1


def test_unknown_field_name_raises():
    with pytest.raises(ValueError):
        check(SOURCE, SOURCE, fields=["freight"])


def test_non_mapping_input_raises():
    with pytest.raises(TypeError):
        check([("seal", "SL123456")], SOURCE)


def test_report_to_dict_and_text_summary():
    report = check(
        draft_with(seal="SL123465", shipper="ACME EXPORTS PVT LTD, MUMBAI, INDIA"),
        SOURCE,
    )
    data = report.to_dict()
    assert data["ok"] is False
    assert data["summary"] == {"checked": 12, "material": 1, "cosmetic": 1}
    assert {m["field"] for m in data["mismatches"]} == {"seal", "shipper"}

    text = report.format_text()
    assert "Summary: 12 field(s) checked, 1 material, 1 cosmetic." in text
    assert text.endswith("Result: MATERIAL MISMATCHES FOUND")


def test_normalise_strips_case_punctuation_and_accents():
    assert normalise("  Café   Exports, Pvt. Ltd. ") == "cafe exports pvt ltd"
    assert normalise("EXMU-123456-7") == "exmu 123456 7"
