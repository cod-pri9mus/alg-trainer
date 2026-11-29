from statistics_service import filtered, progress, series, summary


def test_exact_averages_and_windows():
    result = summary([3000, 3000, 3000, 3000, 3000, 9000])
    assert result["count"] == 6 and result["mean"] == 4000
    assert result["ao5"] == result["best_ao5"] == 3000
    assert result["ao12"] is None
    assert result["mean5"] == 4200
    assert summary([100,200,300,400,500])["ao5"] == 300
    assert summary(list(range(1,13)))["ao12"] == 6.5


def test_filters_and_old_cases():
    old = {"id":"old", "session_id":"s", "case_id":"x", "ms":1800,
           "date":"2020-01-01T00:00:00+00:00", "name":"Former case", "min_slices":3}
    assert filtered([old], "s", days=7) == []
    assert filtered([old], "all", slices=3) == [old]
    assert filtered([old], "s", case="y") == []
    assert series([old])[0]["mean"] == 1800
    rows, groups = progress([], [old])
    assert rows[0]["name"] == "Former case"
    assert groups[2]["count"] == 1
