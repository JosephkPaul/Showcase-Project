"""Every row here is made up. No real complaint is stored in this repository."""

from datetime import date

import pytest

from recall_radar import cleaning, layouts, summaries

COMPLAINT = {
    "CMPLID": "1",
    "ODINO": "100",
    "MAKETXT": "Acme",
    "MODELTXT": "Roadster",
    "YEARTXT": "2020",
    "CRASH": "N",
    "FIRE": "N",
    "FAILDATE": "20240102",
    "LDATE": "20240115",
    "COMPDESC": "SERVICE BRAKES:PEDAL",
    "CITY": "Springfield",
    "VIN": "ABC123",
    "CDESCR": 'The pedal went "soft".',
    "PROD_TYPE": "V",
    "DEALER_NAME": "Example Dealer",
}
RECALL = {
    "RECORD_ID": "1",
    "CAMPNO": "24V001000",
    "MAKETXT": "ACME",
    "MODELTXT": "ROADSTER",
    "YEARTXT": "2020",
    "COMPNAME": "SERVICE BRAKES:MASTER CYLINDER",
    "RCLTYPECD": "V",
    "RCDATE": "20240601",
}


@pytest.fixture
def lines(spark):
    def make(layout, *rows):
        values = [("\t".join(r.get(name, "") for name in layout), "20260101T000000Z") for r in rows]
        return spark.createDataFrame(values, "value string, snapshot string")

    return make


@pytest.fixture
def complaints(lines):
    def make(*changes):
        rows = lines(layouts.COMPLAINTS, *(COMPLAINT | c for c in changes))
        return cleaning.clean_complaints(cleaning.check_complaints(rows))

    return make


def test_complaint_values_get_the_right_types(complaints):
    row = complaints({"CRASH": "Y", "INJURED": "2", "MILES": "12000"}).first()

    assert (row.make, row.model, row.model_year) == ("ACME", "ROADSTER", 2020)
    assert (row.incident_date, row.received_date) == (date(2024, 1, 2), date(2024, 1, 15))
    assert (row.crash, row.fire, row.injured, row.miles) == (True, False, 2, 12000)
    assert row.component_group == "SERVICE BRAKES"
    assert row.description == 'The pedal went "soft".'


def test_personal_details_do_not_reach_silver(complaints):
    row = complaints({}).first()

    assert not {"city", "vin", "dealer_name"} & set(row.asDict())
    assert not any(detail in str(row) for detail in ("Springfield", "ABC123", "Example Dealer"))


def test_unknown_values_become_null(complaints):
    row = complaints({"YEARTXT": "9999", "FAILDATE": "20241399", "MILES": "many"}).first()

    assert (row.model_year, row.incident_date, row.miles) == (None, None, None)


@pytest.mark.parametrize(
    ("change", "problem"),
    [
        ({}, None),
        ({"ODINO": ""}, "no complaint number"),
        ({"LDATE": "00000000"}, "no valid received date"),
        ({"COMPDESC": " "}, "no component"),
    ],
)
def test_broken_complaints_are_kept_aside_with_a_reason(lines, change, problem):
    rows = lines(layouts.COMPLAINTS, COMPLAINT | change)

    assert cleaning.check_complaints(rows).first().problem == problem


def test_lines_with_missing_columns_are_rejected(lines):
    cut_off = lines(layouts.COMPLAINTS[:30], COMPLAINT)
    longer = lines([*layouts.COMPLAINTS, "NEW_COLUMN"], COMPLAINT)

    assert cleaning.check_complaints(cut_off).first().problem == "too few columns"
    assert cleaning.check_complaints(longer).first().problem is None


@pytest.mark.parametrize(
    ("complaint", "recall"),
    [
        ("SERVICE BRAKES", "SERVICE BRAKES, HYDRAULIC:PEDALS AND LINKAGES"),
        ("ENGINE", "ENGINE AND ENGINE COOLING:ENGINE:GASOLINE"),
        ("FUEL/PROPULSION SYSTEM", "FUEL SYSTEM, GASOLINE:DELIVERY"),
        ("STEERING", "STEERING:COLUMN"),
    ],
)
def test_complaints_and_recalls_share_component_names(complaints, lines, complaint, recall):
    recalls = lines(layouts.RECALLS, RECALL | {"COMPNAME": recall})
    recalled = cleaning.clean_recalls(cleaning.check_recalls(recalls)).first()

    assert complaints({"COMPDESC": complaint}).first().component_group == recalled.component_group


def test_recall_warnings_to_owners_are_kept(lines):
    rows = lines(layouts.RECALLS, RECALL | {"DO_NOT_DRIVE": "Yes", "PARK_OUTSIDE": "No"})
    recall = cleaning.clean_recalls(cleaning.check_recalls(rows)).first()

    assert (recall.do_not_drive, recall.park_outside) == (True, False)


def test_a_record_keeps_its_key_when_nhtsa_renumbers_it(complaints):
    keys = {r.record_key for r in complaints({"CMPLID": "1"}, {"CMPLID": "999"}).collect()}
    other = complaints({"COMPDESC": "TIRES"}).first().record_key

    assert len(keys) == 1
    assert other not in keys


def test_a_complaint_counts_once_in_a_component_group(complaints):
    rows = complaints(
        {"COMPDESC": "SERVICE BRAKES:PEDAL", "INJURED": "1"},
        {"COMPDESC": "SERVICE BRAKES:DISC", "INJURED": "1", "CRASH": "Y"},
        {"ODINO": "101"},
        {"ODINO": "102", "PROD_TYPE": "T"},
    )

    [month] = summaries.monthly_complaints(rows).collect()

    assert month.month == date(2024, 1, 1)
    assert (month.complaints, month.crashes, month.injured) == (2, 1, 1)


def test_first_recall_uses_the_earliest_date(lines):
    rows = lines(layouts.RECALLS, RECALL, RECALL | {"CAMPNO": "24V002000", "RCDATE": "20240301"})
    recalls = cleaning.clean_recalls(cleaning.check_recalls(rows))

    [first] = summaries.first_recalls(recalls).collect()

    assert (first.first_recall_date, first.campaigns) == (date(2024, 3, 1), 2)


def test_warning_counts_only_complaints_before_the_recall_month(complaints, lines):
    monthly = summaries.monthly_complaints(
        complaints(
            {"ODINO": "1", "LDATE": "20230110"},
            {"ODINO": "2", "LDATE": "20240310"},
            {"ODINO": "3", "LDATE": "20240602"},
            {"ODINO": "4", "LDATE": "20240801"},
        )
    )
    recalls = lines(
        layouts.RECALLS,
        RECALL,
        RECALL | {"MODELTXT": "QUIET", "CAMPNO": "24V003000"},
        RECALL | {"MODELTXT": "TOO EARLY", "CAMPNO": "23V003000", "RCDATE": "20231231"},
    )
    first = summaries.first_recalls(cleaning.clean_recalls(cleaning.check_recalls(recalls)))

    rows = {r.model: r for r in summaries.warning_before_recall(monthly, first).collect()}

    assert set(rows) == {"ROADSTER", "QUIET"}
    roadster, quiet = rows["ROADSTER"], rows["QUIET"]
    assert (roadster.complaints_before, roadster.months_of_warning) == (2, 17)
    assert (quiet.complaints_before, quiet.months_of_warning) == (0, None)
