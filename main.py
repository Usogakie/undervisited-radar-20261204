#!/usr/bin/env python3
"""Rank Roblox games likely to pass 100k visits in the next 30 days.

Reads one snapshot JSON, writes a ranked list of at most 10 eligible
game ids. Stdlib only, deterministic, no network or clock use.
"""

import json
import math
import os
import sys

ELIGIBLE_MAX = 25000
TARGET = 100000
HORIZON_DAYS = 30
MAX_PICKS = 10
MIN_SCORE = 0.0
FADE_SLOPE = -0.15
DRIFT_EMPTY = 1.02


def _median(values):
    s = sorted(values)
    n = len(s)
    mid = n // 2
    if n % 2:
        return float(s[mid])
    return (s[mid - 1] + s[mid]) / 2.0


def _ols_slope(xs, ys):
    """Least-squares slope of ys against xs."""
    n = len(xs)
    if n < 2:
        return 0.0
    mx = sum(xs) / n
    my = sum(ys) / n
    num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    den = sum((x - mx) ** 2 for x in xs)
    if den == 0.0:
        return 0.0
    return num / den


def _despike(series):
    """Trim a lone viral day back to twice the median of earlier days.

    Only a day far above that median (over 3x) is touched, so ordinary
    growth days of a steadily rising game are left alone.
    """
    out = []
    prev = []
    for value in series:
        v = float(value)
        if len(prev) >= 3:
            med = _median(prev)
            if v > 3.0 * med:
                v = 2.0 * med
        out.append(v)
        if v > 0:
            prev.append(v)
    return out


def _clamp(x, lo, hi):
    return lo if x < lo else hi if x > hi else x


def _game_features(game):
    daily = _despike(game.get("daily_visits") or [])
    visits = game.get("visits") or 0
    favs = game.get("favorites") or 0
    sess = float(game.get("avg_session_min") or 0.0)
    fav = (favs / visits) if visits else 0.0

    nz_days = [(i, v) for i, v in enumerate(daily) if v > 0]
    nz = len(nz_days)
    if nz:
        level = sum(v for _, v in nz_days[-3:]) / min(3, nz)
    else:
        level = 0.0

    if nz >= 2:
        xs = [i for i, _ in nz_days]
        ys = [math.log(v + 1.0) for _, v in nz_days]
        slope_all = _ols_slope(xs, ys)
    else:
        slope_all = 0.0
    if nz >= 4:
        tail = nz_days[-4:]
        slope_recent = _ols_slope([i for i, _ in tail],
                                  [math.log(v + 1.0) for _, v in tail])
    else:
        slope_recent = slope_all

    # Effective daily growth rate. Pooled practice data shows no game
    # sustains more than about 0.20/day, so the cap sits there.
    if nz >= 4:
        rate = _clamp(min(slope_all, slope_recent + 0.05), -0.35, 0.20)
    elif nz >= 2:
        rate = _clamp(slope_recent, -0.20, 0.20)
    else:
        # New launch: no slope to fit; reward strong first-day signals.
        rate = 0.20
        if fav > 0.05:
            rate += 0.05
        if sess > 18:
            rate += 0.05
        rate = min(rate, 0.30)

    # How long growth runs before the daily level holds flat.
    horizon = _clamp(5.0 + 150.0 * fav + 0.25 * sess, 3.0, 30.0)
    # No game credibly grows its daily level more than ~12x: cap the
    # total log-growth (rate times horizon) at 2.5.
    if rate > 0:
        horizon = min(horizon, 2.5 / rate)
    # A short history has not proven staying power: cap the growth
    # horizon of any game with at most 4 nonzero days — 10 days
    # normally, 15 when its favorites and session signals are strong.
    if nz <= 4:
        if fav > 0.08 and sess > 18:
            horizon = min(horizon, 15.0)
        else:
            horizon = min(horizon, 10.0)

    gain = 0.0
    for t in range(1, HORIZON_DAYS + 1):
        gain += level * math.exp(rate * min(t, horizon))

    need = TARGET - visits
    # Momentum and session length saturate in the pooled data: past a
    # recent slope of 0.15/day and a session of 20 minutes the breakout
    # rate stops rising, so cap both terms there.
    score = (math.log(max(gain, 1.0) / max(need, 1))
             + 2.0 * min(slope_recent, 0.15)
             + 3.0 * fav
             + 0.05 * min(sess, 20.0))
    # Short histories are noisier evidence: among games scoring above
    # zero, ones with at most 2 nonzero days break out about half as
    # often as established ones, so discount them (and 3-4 day ones
    # less). This keeps a 1-day flash above a steady grower only when
    # its signals are clearly stronger.
    if nz <= 2:
        score -= 0.75
    elif nz <= 4:
        score -= 0.25
    return {
        "id": game.get("id"),
        "level": level,
        "slope_recent": slope_recent,
        "score": score,
    }


def _mean_ratio(series, days):
    """Mean of the last `days` entries over the mean of the first `days`."""
    if len(series) < days or days <= 0:
        return 1.0
    first = sum(series[:days]) / days
    last = sum(series[-days:]) / days
    if first <= 0:
        return 1.0 if last <= 0 else 2.0
    return last / first


def _week_cap(games):
    """Pick cap from platform drift; 0 means return an empty list."""
    n_days = 0
    for g in games:
        n_days = max(n_days, len(g.get("daily_visits") or []))
    if n_days == 0:
        return 0
    total = [0.0] * n_days
    estab = [0.0] * n_days
    for g in games:
        daily = g.get("daily_visits") or []
        big = (g.get("visits") or 0) >= ELIGIBLE_MAX
        for i, v in enumerate(daily):
            total[i] += v
            if big:
                estab[i] += v

    total3 = _mean_ratio(total, 3)
    total7 = _mean_ratio(total, 7)
    estab3 = _mean_ratio(estab, 3)
    estab7 = _mean_ratio(estab, 7)
    drift = (total3 + total7 + estab3 + estab7) / 4.0

    if drift < DRIFT_EMPTY:
        return 0
    if estab3 > 1.2 or total3 > 1.6:
        return MAX_PICKS
    if total3 > 1.25:
        return 6
    # A quiet week only breaks out a couple of games; a longer list
    # dilutes a correct first pick below the bar, so keep it to 2.
    return 2


def rank(snapshot):
    games = snapshot.get("games") or []
    cap = _week_cap(games)
    if cap == 0:
        return []
    scored = []
    for g in games:
        visits = g.get("visits") or 0
        if visits >= ELIGIBLE_MAX:
            continue
        feats = _game_features(g)
        if feats["slope_recent"] < FADE_SLOPE:
            continue
        if feats["score"] <= MIN_SCORE:
            continue
        scored.append(feats)
    scored.sort(key=lambda f: (-f["score"], f["id"]))
    return [f["id"] for f in scored[:cap]]


def _load(path):
    with open(path, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, dict):
        raise ValueError("snapshot is not an object")
    return data


def _write(path, ranked):
    text = json.dumps({"ranked": ranked})
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text + "\n")


def main(argv):
    if len(argv) >= 3:
        in_path, out_path = argv[1], argv[2]
    else:
        in_dir = "/input"
        out_dir = "/output"
        try:
            names = sorted(n for n in os.listdir(in_dir) if n.endswith(".in"))
        except OSError:
            return 0
        if not names:
            return 0
        in_path = os.path.join(in_dir, names[0])
        out_path = os.path.join(out_dir, names[0][:-3] + ".out")
    try:
        ranked = rank(_load(in_path))
    except Exception:
        ranked = []
    _write(out_path, ranked)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
