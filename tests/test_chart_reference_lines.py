import pandas as pd

from screening.chart_geometry import chart_reference_anchors, prepare_chart_candles


def test_reference_anchors_use_displayed_endpoints_and_extreme_dates():
    df = pd.DataFrame({"Open": [10, 12, 11], "High": [13, 18, 14],
                       "Low": [8, 9, 6], "Close": [12, 11, 13]})
    assert chart_reference_anchors(df) == {
        "openClose": [[0, 10.0], [2, 13.0]],
        "lowHigh": [[2, 6.0], [1, 18.0]],
    }


def test_invalid_or_single_candle_has_no_reference_lines():
    df = pd.DataFrame({"Open": [10, 12], "High": [13, float("inf")],
                       "Low": [8, 9], "Close": [12, 11]})
    assert chart_reference_anchors(df) == {}
    assert chart_reference_anchors(df.iloc[:1]) == {}


def test_extreme_ties_use_first_candle_and_match_candle_correction():
    df = pd.DataFrame({"Open": [20, 10], "High": [13, 20],
                       "Low": [8, 8], "Close": [12, 11]})
    assert chart_reference_anchors(df)["lowHigh"] == [[0, 8.0], [0, 20.0]]


def test_partial_us_candle_does_not_hide_reference_lines():
    # US caches can contain a close-only row. Match candles, MA, ATR and anchors
    # to the same complete rows instead of suppressing all three reference lines.
    df = pd.DataFrame({"Open": [10, None, 12], "High": [14, None, 18],
                       "Low": [8, None, 9], "Close": [13, 15, 16]},
                      index=pd.to_datetime(["2026-12-14", "2026-12-15", "2026-12-16"]))
    cleaned = prepare_chart_candles(df)
    assert cleaned.index.tolist() == [df.index[0], df.index[2]]
    assert chart_reference_anchors(cleaned) == {
        "openClose": [[0, 10.0], [1, 16.0]],
        "lowHigh": [[0, 8.0], [1, 18.0]],
    }
    assert len(df) == 3  # The stored prices remain untouched.


def test_chart_candles_are_sorted_numeric_and_finite():
    df = pd.DataFrame({"Open": ["12", "10", "bad", "11"],
                       "High": ["18", "14", "16", float("inf")],
                       "Low": ["9", "8", "7", "9"], "Close": ["16", "13", "12", "14"]},
                      index=pd.to_datetime(["2026-12-16", "2026-12-14", "2026-12-15", "2026-12-17"]))
    cleaned = prepare_chart_candles(df)
    assert cleaned.index.tolist() == sorted(df.index[:2])
    assert chart_reference_anchors(cleaned)["openClose"] == [[0, 10.0], [1, 16.0]]


def test_empty_or_missing_ohlc_is_handled_as_insufficient_data():
    assert prepare_chart_candles(None).empty
    assert prepare_chart_candles(pd.DataFrame({"Close": [10]})).empty
