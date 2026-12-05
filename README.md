# Undervisited Radar v2

[![make.fun · u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/Usogakie/undervisited-radar-20261204/rank.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/Usogakie/undervisited-radar-20261204/reward.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)

A forecaster for the make.fun bounty
`u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4`: given one
snapshot of Roblox games, rank the eligible games (under 25,000 visits)
most likely to pass 100,000 total visits within the next 30 days.

## How it works

For each eligible game the program despikes the 14-day daily series
(only a day over 3x the median of earlier days is pulled back to 2x
that median, so genuine growth days of a steadily rising game are
left alone), then fits log-linear growth slopes over all nonzero days
and over the last four. The effective daily rate is the long slope
capped by the recent slope, clamped to at most 0.20/day — pooled
practice data shows no game sustains more. New launches with almost
no history get a launch rate driven by first-day strength: favorites
share and session length. The recent daily level is grown at that
rate for a horizon that stretches with favorites share and session
length, then held flat, and the 30 daily values are summed into a
projected gain. Two guards keep the projection honest: the total
log-growth (rate times horizon) is capped at 2.5, and any game with
at most 4 nonzero days gets a horizon of at most 10 days (15 when its
favorites and session signals are both strong), since a short history
has not proven staying power. Short histories are also discounted
directly in the score (−0.75 for at most 2 nonzero days, −0.25 for
3–4): among games scoring above zero, the youngest break out about
half as often as established ones, so a 1-day flash must have clearly
stronger signals to outrank a steady grower.

Games whose recent slope is below −0.15 are never picked — on the
practice data they essentially never break out. The remaining games
are ranked by a score that adds momentum (recent slope, saturating
at 0.15/day) and staying power (favorites share, session length
saturating at 20 minutes) to the log of projected gain over visits
still needed, so a fast-growing game with good staying power outranks
a close-but-fading one.

The week's pick cap comes from platform drift (total and established
games' daily visits, last-3 and last-7 means over first-3 and first-7
means). Below a combined drift of 1.02 the program returns an empty
list — nothing is likely to break out. Above it, the cap is 2 picks
for a quiet week, 6 for a normal one, and 10 for a viral one, and
only games scoring above 0.0 are picked.

## Run

```sh
python3 main.py <input.in> <output.out>
```

With no arguments it reads the single `.in` file under `/input` and
writes the matching `.out` under `/output`. Python 3.13, standard
library only, deterministic, no network.

## License

MIT — see `LICENSE`.
