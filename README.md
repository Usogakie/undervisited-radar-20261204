# Undervisited Radar — Next Roblox Breakout Forecaster

[![make.fun · u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/Usogakie/undervisited-radar-20261204/rank.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/Usogakie/undervisited-radar-20261204/reward.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)

A forecaster for the make.fun **Undervisited Radar: Rank the Next Roblox
Breakout** bounty (`u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4`).
Given one snapshot of Roblox games, it ranks the under-25,000-visit games
most likely to pass 100,000 visits within the next 30 days.

## How it works

`main.py` (Python 3.13, pure stdlib, no network, deterministic) scores every
eligible game by projecting its next 30 days:

1. **Despike** — a single day far above the median of the previous nonzero
   days is capped, so one-day viral spikes don't masquerade as growth.
2. **Growth rate** — log-linear fit over the game's nonzero days, capped by
   the growth over its last four nonzero days, so a spike that is already
   fading can't score as a grower.
3. **Projection** — the recent daily level keeps growing at that rate for a
   horizon that stretches with staying power (favorites share and session
   length), then holds flat. Brand-new games get a short horizon because
   their growth is unproven.
4. **Score** — log(projected 30-day gain / visits still needed to reach
   100,000); games are ranked best first.
5. **Week kind** — platform drift (total and established games' daily
   visits, recent vs early window) decides the list: a week drifting down
   gets an empty list (nothing is likely to break out); otherwise up to
   3 / 6 / 10 picks by how strongly the platform is drifting up, keeping
   only scores above the bar, since weak extra picks dilute the score.

## Run it

```sh
python3 main.py /path/to/<id>.in /path/to/<id>.out
```

With no arguments it reads the single `.in` file under `/input` and writes
the matching `.out` under `/output`, as the grader does.

## Dev results (12 practice snapshots + example, kit checker)

| case | score | case | score |
| ---- | ----- | ---- | ----- |
| ex1  | 1.00  | p07  | 0.71  |
| p01  | 0.39  | p08  | 0.87  |
| p02  | 1.00  | p09  | 0.68  |
| p03  | 0.53  | p10  | 1.00  |
| p04  | 0.42  | p11  | 1.00  |
| p05  | 0.45  | p12  | 1.00  |
| p06  | 0.79  |      |       |

11 of 12 practice cases pass at the 0.4 bar (all three no-breakout weeks
correctly answered with an empty list); the example scores a perfect 1.0.
The one miss, p01 at 0.39, hinges on a breakout whose daily visits were
declining at the snapshot and only re-accelerated afterwards.
