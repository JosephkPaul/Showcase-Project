"""Every row here is made up. No real complaint is stored in this repository."""

from datetime import date

import pytest

from recall_radar import cleaning, layouts, summaries, without_spark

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

INVESTIGATION = {
    "ACTION": "EA26001",
    "MAKETXT": "Acme",
    "MODELTXT": "Roadster",
    "YEARTXT": "2020",
    "COMPNAME": "ENGINE AND ENGINE COOLING",
    "ODATE": "20260201",
    "SUBJECT": "Engine does not start again",
}
VEHICLE = {
    "MANUFACTURER": "Acme Motors",
    "YEAR": "2026",
    "QUARTER": "2",
    "MAKE": "ACME",
    "MODEL": "ROADSTER",
    "MODEL_YEAR": "2020",
    "FUEL": "SIF",
    "BUILT": "1000",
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


def test_the_website_finds_the_same_first_recalls_without_spark(lines):
    rows = lines(
        layouts.RECALLS,
        RECALL,
        RECALL | {"CAMPNO": "24V002000", "RCDATE": "20240301", "MODELTXT": " Roadster "},
        RECALL | {"CAMPNO": "24V003000", "COMPNAME": "ENGINE AND ENGINE COOLING:ENGINE"},
        RECALL | {"CAMPNO": "24V004000", "YEARTXT": "9999"},
        RECALL | {"CAMPNO": "24T005000", "RCLTYPECD": "T", "MODELTXT": "TIRE"},
        RECALL | {"CAMPNO": "24V006000", "RCDATE": "20240231", "MODELTXT": "NO SUCH DAY"},
        RECALL | {"CAMPNO": "", "MODELTXT": "NO NUMBER"},
        RECALL | {"COMPNAME": "", "MODELTXT": "NO PART"},
    )
    recalls = cleaning.clean_recalls(cleaning.check_recalls(rows))
    with_spark = {
        (row.make, row.model, row.model_year, row.component_group, row.first_recall_date)
        for row in summaries.first_recalls(recalls).collect()
    }

    found = without_spark.first_recalls(row.value for row in rows.collect())

    assert {tuple(one.values())[:5] for one in found} == with_spark
    assert len(found) == 3
    assert found[0]["campaign"] == "24V002000"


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


def test_an_investigation_is_open_until_it_has_a_closing_date(lines):
    rows = lines(
        layouts.INVESTIGATIONS, INVESTIGATION, INVESTIGATION | {"CDATE": "20260301"}, {"CDATE": ""}
    )
    checked = cleaning.check_investigations(rows)
    still_open, closed = cleaning.clean_investigations(checked).collect()

    assert (still_open.number, still_open.make, still_open.model_year) == ("EA26001", "ACME", 2020)
    assert still_open.component_group == "ENGINE"
    assert (still_open.opened_date, still_open.closed_date) == (date(2026, 2, 1), None)
    assert closed.closed_date == date(2026, 3, 1)
    # It is the same record in a newer version.
    assert closed.record_key == still_open.record_key
    assert checked.where("problem IS NOT NULL").first().problem == "no investigation number"


@pytest.fixture
def built(lines, complaints):
    """What the makers report, and the names that drivers use: in, and out."""

    def count(reports, *drivers):
        rows = lines(layouts.VEHICLES_BUILT, *(VEHICLE | change for change in reports))
        reports = cleaning.clean_vehicles_built(cleaning.check_vehicles_built(rows))
        names = complaints(*({"MAKETXT": make, "MODELTXT": model} for make, model in drivers))
        found = summaries.vehicles_built(reports, names).collect()
        count.year_total = {row.model_year: row.year_total for row in found}
        return {(row.make, row.model): (row.built, str(row.built_until)) for row in found}

    return count


def test_the_longest_name_that_drivers_know_gets_the_vehicles(built):
    found = built(
        [
            {"MODEL": "GRAND TOUR 4X4", "BUILT": "10"},
            {"MODEL": "GRAND TOUR", "BUILT": "5"},
            {"MODEL": "GRAND TOUR L 4X4", "BUILT": "200"},
            {"MODEL": "GRANDEUR", "BUILT": "9999"},
            {"MODEL": "", "BUILT": "1"},
        ],
        ("ACME", "GRAND TOUR"),
        ("ACME", "GRAND TOUR L"),
    )
    assert found == {
        ("ACME", "GRAND TOUR"): (15, "2026-06-30"),
        ("ACME", "GRAND TOUR L"): (200, "2026-06-30"),
    }
    # Nobody has complained about a GRANDEUR yet, but it was built in the same model year.
    assert list(built.year_total.values()) == [10 + 5 + 200 + 9999]


def test_makers_and_drivers_spell_differently(built):
    found = built(
        [
            {"MAKE": "KIA MOTOR", "MODEL": "C-X & Y"},
            {"MAKE": "MERCEDES BENZ", "MODEL": "NEW GLK"},
            {"MODEL": "CRV AWD", "FUEL": "HEV", "BUILT": "70"},
            {"MODEL": "CRV AWD", "FUEL": "SIF", "BUILT": "30"},
        ],
        ("KIA", "CX AND Y"),
        ("MERCEDES-BENZ", "GLK"),
        ("ACME", "CR-V"),
        ("ACME", "CR-V HYBRID"),
    )
    assert {name: count for name, (count, _) in found.items()} == {
        ("KIA", "CX AND Y"): 1000,
        ("MERCEDES-BENZ", "GLK"): 1000,
        # Most drivers of a hybrid leave this word out.
        ("ACME", "CR-V"): 100,
        ("ACME", "CR-V HYBRID"): 70,
    }
    assert list(built.year_total.values()) == [1000 + 1000 + 100]


def test_a_plug_in_with_its_own_name_is_no_hybrid_a_second_time(built):
    found = built(
        [
            {"MODEL": "NIRO", "FUEL": "HEV", "BUILT": "30"},
            {"MODEL": "NIRO PLUG IN", "FUEL": "PHV", "BUILT": "10"},
            {"MODEL": "SORENTO PLUG IN", "FUEL": "PHV", "BUILT": "7"},
        ],
        ("ACME", "NIRO"),
        ("ACME", "NIRO HYBRID"),
        ("ACME", "NIRO PLUG IN"),
        ("ACME", "SORENTO HYBRID"),
    )
    assert {model: count for (_, model), (count, _) in found.items()} == {
        "NIRO": 30,
        "NIRO HYBRID": 30,
        "NIRO PLUG IN": 10,
        # Nobody uses a name of its own here, so the plug-ins are hybrids.
        "SORENTO HYBRID": 7,
    }


def test_the_most_complete_report_counts_and_not_the_newest(built):
    found = built(
        [
            {"PLATFORM": "X1", "QUARTER": "1", "BUILT": "500"},
            {"PLATFORM": "X2", "QUARTER": "1", "BUILT": "300"},
            {"PLATFORM": "X1", "QUARTER": "2", "BUILT": "520"},
        ],
        ("ACME", "ROADSTER"),
    )
    assert found == {("ACME", "ROADSTER"): (800, "2026-03-31")}


def test_an_old_report_does_not_count_the_same_vehicles_again(built):
    found = built(
        [
            {"MANUFACTURER": "Old Acme", "YEAR": "2021", "QUARTER": "4", "BUILT": "900"},
            {"MANUFACTURER": "New Acme", "BUILT": "1000"},
            {"MANUFACTURER": "New Acme", "PLATFORM": "X2", "BUILT": "50"},
        ],
        ("ACME", "ROADSTER"),
    )
    assert found == {("ACME", "ROADSTER"): (1050, "2026-06-30")}
