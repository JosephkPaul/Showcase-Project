from datetime import date

from evaluation.cases import load_cases

CASE = ["make", "model", "model_year", "part", "before"]


def test_the_exam_stays_the_same():
    """Other cases would make every new result impossible to compare with the older ones."""
    cases = load_cases("choose", 90)
    assert len(cases) == 90 and cases.recalled.sum() == 36
    assert not cases.duplicated(CASE).any()
    first = ("HONDA", "PILOT", 2024, "SERVICE BRAKES", date(2024, 9, 1))
    assert tuple(cases.iloc[0][CASE]) == first


def test_the_two_exams_do_not_overlap():
    """What we used to choose the agents must not be in the test that judges them."""
    choose, final = load_cases("choose", 435), load_cases("final", 240)
    assert choose.before.max() < final.before.min() == date(2025, 2, 1)
    assert len(final) == 240 and final.recalled.sum() == 39
