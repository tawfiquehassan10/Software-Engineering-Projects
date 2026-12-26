import pandas as pd

from data.sessions import NY, daily_grid, hourly_grid, sessions


def clock(series):
    return series.dt.tz_convert(NY).dt.strftime("%H:%M").tolist()


def grid(day):
    return hourly_grid(pd.Timestamp(day), pd.Timestamp(day))


def test_normal_day_has_no_hour_crossing_the_open_or_close():
    g = grid("2025-06-10")
    assert clock(g["ts"]) == ["04:00", "05:00", "06:00", "07:00", "08:00", "09:00", "09:30", "10:30", "11:30",
                              "12:30", "13:30", "14:30", "15:30", "16:00", "17:00", "18:00", "19:00"]
    assert (g["end_ts"].iloc[:-1].to_numpy() == g["ts"].iloc[1:].to_numpy()).all()


def test_early_close_day():
    g = grid("2025-11-28")
    regular = g[g["segment"] == "regular"]
    assert clock(regular["ts"]) == ["09:30", "10:30", "11:30", "12:30"]
    assert clock(regular["end_ts"])[-1] == "13:00"


def test_clock_change_keeps_new_york_hours():
    for day, utc_open in (("2025-03-07", 14), ("2025-03-10", 13), ("2025-10-31", 13), ("2025-11-03", 14)):
        g = grid(day)
        assert "09:30" in clock(g["ts"])
        assert daily_grid(pd.Timestamp(day), pd.Timestamp(day))["ts"].iloc[0].hour == utc_open


def test_holidays_are_not_sessions():
    days = set(sessions()["session"].dt.strftime("%Y-%m-%d"))
    assert not days & {"2025-01-09", "2025-07-04", "2025-12-25", "2025-06-14"}
    assert {"2025-07-03", "2025-12-24"} <= days
