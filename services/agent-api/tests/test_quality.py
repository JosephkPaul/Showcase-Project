from evaluation.quality import AT_LEAST, AT_MOST, SIZE, too_bad


def test_every_limit_can_say_no():
    good = AT_LEAST | AT_MOST
    assert too_bad(SIZE, good) == []
    assert "cases" in too_bad(SIZE | {"cases": 8}, good)[0]
    for name in AT_LEAST:
        assert name in too_bad(SIZE, good | {name: AT_LEAST[name] - 0.01})[0]
    for name in AT_MOST:
        assert name in too_bad(SIZE, good | {name: AT_MOST[name] + 0.01})[0]
