"""Undervisited Radar: rank the small Roblox games most likely to pass
100,000 total visits within 30 days after the snapshot.

Method (all pure stdlib, no network, fully deterministic):

1.  Despike each game's daily series: a single day far above the median
    of the previous nonzero days is capped, so one-day viral spikes do
    not masquerade as sustained growth.
2.  Fit the per-day log growth rate over the game's nonzero days, and
    cap it by the growth over the last four nonzero days, so a spike
    that is already fading cannot score as a grower.
3.  Project the next 30 days: the recent daily level keeps growing at
    that rate for a horizon that stretches with the game's staying
    power (favorites share and session length), then holds flat.
    Brand-new games (one or two days of history) get a short horizon
    because their growth is unproven.
4.  Score each eligible game by log(projected 30-day gain / visits
    still needed to reach 100,000) and rank best first.
5.  Read the week kind from platform drift (total and established
    games' daily visits, recent vs early window): in a week drifting
    down, nothing is likely to break out, so the answer is empty.
    Otherwise pick at most 3 / 6 / 10 games by how strongly the
    platform is drifting up, keeping only scores above a bar, because
    weak extra picks dilute the score.
"""

import json
import math
import os
import sys

TARGET_VISITS = 100000
ELIGIBLE_MAX = 25000
FORECAST_DAYS = 30

# Tuned on the 12 public practice snapshots.
SPIKE_CAP = 2.0          # cap a day at this multiple of the recent median
SHORT_SLOPE_SLACK = 0.10  # long slope may exceed the last-4-days slope by this
LAUNCH_SLOPE = 0.15       # prior daily log-growth for a 1-day-old game
SLOPE_MIN = -0.05
SLOPE_MAX = 0.15
HORIZON_BASE = 4.0        # days of growth before levelling off
HORIZON_FAV = 200.0       # extra horizon per unit of favorites share
HORIZON_SESS = 0.3        # extra horizon per minute of session length
HORIZON_LAUNCH = 6.0      # max horizon for games with <= 2 days of history
MIN_SCORE = 0.3           # only picks projected clearly past the target
DRIFT_EMPTY = 1.02        # combined platform drift below this -> no picks
DRIFT_VIRAL_EST = 1.2     # established-games drift above this -> up to 10
DRIFT_VIRAL_TOT = 1.6     # total drift above this -> up to 10
DRIFT_NORMAL_TOT = 1.25   # total drift above this -> up to 6 (else 3)


def _median(values):
    ordered = sorted(values)
    n = len(ordered)
    if n == 0:
        return 0.0
    mid = n // 2
    if n % 2:
        return float(ordered[mid])
    return 0.5 * (ordered[mid - 1] + ordered[mid])


def _despiked(days):
    """Cap one-day spikes against the median of the previous nonzero days."""
    out = []
    for i, value in enumerate(days):
        prev = [v for v in days[max(0, i - 6):i] if v > 0]
        if len(prev) >= 3:
            base = _median(prev)
            if base > 0 and value > SPIKE_CAP * base:
                out.append(SPIKE_CAP * base)
                continue
        out.append(float(value))
    return out


def _slope(xs, ys):
    """Ordinary least-squares slope of ys against xs."""
    n = len(xs)
    if n < 2:
        return 0.0
    mean_x = sum(xs) / n
    mean_y = sum(ys) / n
    denom = sum((x - mean_x) ** 2 for x in xs)
    if denom == 0:
        return 0.0
    return sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys)) / denom


def _game_score(game):
    """Log of (projected 30-day gain) / (visits still needed to reach 100k)."""
    days = game["daily_visits"]
    clean = _despiked(days)
    logged = [math.log(v + 1.0) for v in clean]
    active = [i for i, v in enumerate(days) if v > 0]
    count = len(active)

    if count >= 2:
        rate = _slope(active, [logged[i] for i in active])
        if count >= 4:
            recent = active[-4:]
            short = _slope(recent, [logged[i] for i in recent])
            rate = min(rate, short + SHORT_SLOPE_SLACK)
    else:
        rate = LAUNCH_SLOPE
    if count <= 1:
        rate = LAUNCH_SLOPE
    rate = max(SLOPE_MIN, min(SLOPE_MAX, rate))

    recent_days = [clean[i] for i in active[-3:]]
    level = sum(recent_days) / len(recent_days) if recent_days else 0.0

    fav_share = game["favorites"] / max(1, game["visits"])
    horizon = HORIZON_BASE + HORIZON_FAV * fav_share
    horizon += HORIZON_SESS * game["avg_session_min"]
    horizon = max(3.0, min(30.0, horizon))
    if count <= 2:
        horizon = min(horizon, HORIZON_LAUNCH)

    gain = 0.0
    for t in range(1, FORECAST_DAYS + 1):
        gain += level * math.exp(rate * min(t, horizon))
    need = max(1, TARGET_VISITS - game["visits"])
    return math.log(max(gain, 1e-9) / need)


def _window_ratio(series, width):
    """Mean of the last `width` days over mean of the first `width` days."""
    if not series:
        return 1.0
    width = max(1, min(width, len(series)))
    early = sum(series[:width]) / width
    late = sum(series[-width:]) / width
    if early <= 0:
        return 1.0
    return late / early


def _week_drift(games):
    """Platform drift: (total 3d, established 3d, total 7d, established 7d)."""
    n = 0
    for game in games:
        n = max(n, len(game["daily_visits"]))
    total = [0.0] * n
    established = [0.0] * n
    for game in games:
        for i, value in enumerate(game["daily_visits"]):
            total[i] += value
            if game["visits"] >= ELIGIBLE_MAX:
                established[i] += value
    drift_total_3 = _window_ratio(total, 3)
    drift_est_3 = _window_ratio(established, 3)
    drift_total_7 = _window_ratio(total, 7)
    drift_est_7 = _window_ratio(established, 7)
    combined = 0.25 * (drift_total_3 + drift_est_3 + drift_total_7 + drift_est_7)
    return drift_total_3, drift_est_3, combined


def rank_snapshot(snapshot):
    """Return the ranked list of game ids for one snapshot dict."""
    games = snapshot.get("games", [])
    drift_total_3, drift_est_3, drift_combined = _week_drift(games)
    if drift_combined < DRIFT_EMPTY:
        return []

    if drift_est_3 > DRIFT_VIRAL_EST or drift_total_3 > DRIFT_VIRAL_TOT:
        limit = 10
    elif drift_total_3 > DRIFT_NORMAL_TOT:
        limit = 6
    else:
        limit = 3

    scored = []
    for game in games:
        if game["visits"] >= ELIGIBLE_MAX:
            continue
        scored.append((_game_score(game), game["id"]))
    scored.sort(key=lambda item: (-item[0], item[1]))
    picks = []
    for score, game_id in scored:
        if len(picks) >= limit:
            break
        if score <= MIN_SCORE:
            break
        picks.append(game_id)
    return picks


def _resolve_paths(argv):
    """Input/output file paths: argv overrides, else the /input + /output
    contract (the single .in file mounted under /input)."""
    if len(argv) >= 3:
        return argv[1], argv[2]
    in_dir = "/input"
    out_dir = "/output"
    names = sorted(name for name in os.listdir(in_dir) if name.endswith(".in"))
    if not names:
        raise SystemExit("no .in file found under /input")
    stem = names[0][:-3]
    return os.path.join(in_dir, names[0]), os.path.join(out_dir, stem + ".out")


def main(argv):
    in_path, out_path = _resolve_paths(argv)
    with open(in_path, "r", encoding="utf-8") as handle:
        snapshot = json.load(handle)
    ranked = rank_snapshot(snapshot)
    out_dir = os.path.dirname(out_path)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as handle:
        handle.write(json.dumps({"ranked": ranked}) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
