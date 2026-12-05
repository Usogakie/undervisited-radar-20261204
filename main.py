#!/usr/bin/env python3
"""Undervisited Radar v2 — rank Roblox games likeliest to pass 100k visits.

Reads one snapshot of game records and writes a ranked list of at most
10 eligible game ids expected to reach 100,000 total visits within the
next 30 days. Standard library only, fully deterministic.
"""

import json
import math
import os
import sys

ELIGIBLE_MAX = 25000
TARGET = 100000
DAYS = 30
MIN_SCORE = 0.0
FADE_CUT = -0.15
DRIFT_GATE = 1.02


def _median(values):
    """Middle value of a sorted list (average of the middle two)."""
    s = sorted(values)
    n = len(s)
    mid = n // 2
    if n % 2:
        return float(s[mid])
    return (s[mid - 1] + s[mid]) / 2.0


def _ols_slope(xs, ys):
    """Least-squares slope of y against x; 0 when it cannot be fitted."""
    n = len(xs)
    if n < 2:
        return 0.0
    mx = sum(xs) / n
    my = sum(ys) / n
    den = sum((x - mx) * (x - mx) for x in xs)
    if den == 0.0:
        return 0.0
    num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    return num / den


def _despike(series):
    """Cap each day far above the median of earlier nonzero days.

    A day above twice that median is capped at twice the median, so a
    viral burst cannot pose as sustained growth. The median uses the
    already-capped values, so a burst spanning two days is tamed too.
    Needs at least 3 earlier nonzero days before a cap applies.
    """
    out = []
    seen = []
    for value in series:
        v = float(value)
        if len(seen) >= 3:
            med = _median(seen)
            if med > 0.0 and v > 2.0 * med:
                v = 2.0 * med
        out.append(v)
        if v > 0.0:
            seen.append(v)
    return out


def _clamp(x, lo, hi):
    if x < lo:
        return lo
    if x > hi:
        return hi
    return x


def _features(game):
    """Per-game signals: level, slopes, rate, horizon, projected gain."""
    visits = int(game.get("visits", 0))
    favs = int(game.get("favorites", 0))
    sess = float(game.get("avg_session_min", 0.0))
    raw = [float(v) for v in game.get("daily_visits", [])]
    series = _despike(raw)

    nz_idx = [i for i, v in enumerate(series) if v > 0.0]
    nz = len(nz_idx)
    fav = (favs / visits) if visits > 0 else 0.0

    # Recent daily scale: mean of the last 3 nonzero days.
    tail = [series[i] for i in nz_idx[-3:]]
    level = sum(tail) / len(tail) if tail else 0.0

    # Log-linear slopes over nonzero days (day index = position in series).
    logs = [math.log(series[i] + 1.0) for i in nz_idx]
    slope_all = _ols_slope([float(i) for i in nz_idx], logs)
    recent_idx = nz_idx[-4:]
    recent_logs = [math.log(series[i] + 1.0) for i in recent_idx]
    slope_recent = _ols_slope([float(i) for i in recent_idx], recent_logs)
    if len(recent_idx) < 4:
        slope_recent = slope_all

    # Effective growth rate.
    if nz >= 4:
        rate = min(slope_all, slope_recent + 0.05)
        rate = _clamp(rate, -0.35, 0.25)
    elif nz >= 2:
        rate = _clamp(slope_recent, -0.20, 0.25)
    else:
        # New launch: strength comes from first-day signals.
        rate = 0.20
        if fav > 0.05:
            rate += 0.05
        if sess > 18.0:
            rate += 0.05
        rate = min(rate, 0.30)

    # Horizon: days of growth before the level holds flat.
    horizon = 5.0 + 150.0 * fav + 0.25 * sess
    horizon = _clamp(horizon, 3.0, 30.0)
    if nz <= 2:
        cap = 20.0 if (fav > 0.08 and sess > 18.0) else 10.0
        horizon = min(horizon, cap)
    # Unproven games may not be projected far ahead.
    horizon = min(horizon, 5.0 + 2.0 * nz)

    # Projected 30-day gain: level grown at rate, then held flat.
    gain = 0.0
    for t in range(1, DAYS + 1):
        gain += level * math.exp(rate * min(float(t), horizon))

    return {
        "level": level,
        "slope_recent": slope_recent,
        "rate": rate,
        "fav": fav,
        "sess": sess,
        "nz": nz,
        "gain": gain,
        "need": float(TARGET - visits),
    }


def _ratio(last_mean, first_mean):
    """last/first with a safe answer when the first mean is zero."""
    if first_mean > 0.0:
        return last_mean / first_mean
    if last_mean > 0.0:
        return 2.0
    return 1.0


def _week_cap(games):
    """Pick cap from platform drift; 0 means return an empty list."""
    if not games:
        return 0
    n = len(games[0].get("daily_visits", []))
    if n == 0:
        return 0

    def mean_days(series_list, lo, hi):
        vals = []
        for s in series_list:
            seg = s[lo:hi]
            if seg:
                vals.append(sum(seg) / len(seg))
        return sum(vals) / len(vals) if vals else 0.0

    all_series = [[float(v) for v in g.get("daily_visits", [])] for g in games]
    est_series = [
        [float(v) for v in g.get("daily_visits", [])]
        for g in games
        if int(g.get("visits", 0)) >= ELIGIBLE_MAX
    ]
    if not est_series:
        est_series = all_series

    k3 = min(3, n)
    k7 = min(7, n)
    total_3 = _ratio(
        mean_days(all_series, n - k3, n), mean_days(all_series, 0, k3)
    )
    est_3 = _ratio(
        mean_days(est_series, n - k3, n), mean_days(est_series, 0, k3)
    )
    total_7 = _ratio(
        mean_days(all_series, n - k7, n), mean_days(all_series, 0, k7)
    )
    est_7 = _ratio(
        mean_days(est_series, n - k7, n), mean_days(est_series, 0, k7)
    )
    drift = (total_3 + est_3 + total_7 + est_7) / 4.0

    if drift < DRIFT_GATE:
        return 0
    if est_3 > 1.2 or total_3 > 1.6:
        return 10
    if total_3 > 1.25:
        return 6
    return 4


def rank_games(data):
    """Rank eligible games likeliest to pass 100k visits in 30 days."""
    games = data.get("games", []) if isinstance(data, dict) else []
    cap = _week_cap(games)
    if cap == 0:
        return []

    scored = []
    for game in games:
        visits = int(game.get("visits", 0))
        if visits >= ELIGIBLE_MAX:
            continue
        f = _features(game)
        if f["slope_recent"] < FADE_CUT:
            continue
        score = (
            math.log(max(f["gain"], 1.0) / max(f["need"], 1.0))
            + 2.0 * f["rate"]
            + 3.0 * f["fav"]
            + min(0.05 * f["sess"], 1.25)
        )
        if score > MIN_SCORE:
            scored.append((score, str(game.get("id", ""))))

    scored.sort(key=lambda item: (-item[0], item[1]))
    return [gid for _, gid in scored[:cap]]


def _read_input(path):
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def main(argv):
    if len(argv) >= 3:
        in_path, out_path = argv[1], argv[2]
    else:
        in_dir = "/input"
        out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
        try:
            names = sorted(
                name for name in os.listdir(in_dir) if name.endswith(".in")
            )
        except OSError:
            names = []
        if not names:
            return 0
        in_path = os.path.join(in_dir, names[0])
        out_path = os.path.join(
            out_dir, os.path.splitext(names[0])[0] + ".out"
        )
        os.makedirs(out_dir, exist_ok=True)

    try:
        data = _read_input(in_path)
        ranked = rank_games(data)
    except Exception:
        ranked = []

    out_dir = os.path.dirname(out_path)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write(json.dumps({"ranked": ranked}))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
