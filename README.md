[![make.fun · u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/Usogakie/undervisited-radar-20261204/rank.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/Usogakie/undervisited-radar-20261204/reward.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)

# Undervisited Radar v2

Rank the Roblox games most likely to pass 100,000 total visits within
30 days — a sustained-growth forecaster, not a spike chaser.

## How it works

For every game under 25,000 visits, the program measures its recent
daily level, fits log-linear growth slopes over all nonzero days and
over the last four, then projects the next 30 days of growth and scores
the game by projected gain against the visits it still needs, plus
momentum and staying power.

Three rules do most of the work:

- **Fading games are never picked.** A game whose recent slope is below
  −0.15 per day essentially never breaks out (0.4% on the practice
  data), so it is excluded no matter how close it already is to 100k.
- **Viral days are despiked.** Any day above twice the median of the
  earlier nonzero days is capped at twice that median, so a one- or
  two-day burst cannot pose as sustained growth.
- **New launches get a real prior.** A 1–2 day old game is scored on its
  first-day strength — visits, favorites share, session length — and
  projected with a genuinely strong growth rate when those signals are
  strong, instead of the flat conservative prior that used to miss them.

The growth horizon is capped by how much history a game has (at most
5 + 2 days per nonzero day), so unproven games are never projected far
ahead. The score combines log(projected gain / need) with the clamped
growth rate and favorites share and session length as separate additive
terms, so a fast-growing game with good staying power outranks a
close-but-fading one. A platform-drift gate returns an empty list on
weeks where nothing is likely to break out, and the pick cap follows
the week kind (quiet 4, normal 6, viral 10).

## Running it

```sh
python3 main.py <snapshot.in> <answer.out>
```

With no arguments it reads the single `.in` file under `/input` and
writes the matching `.out` under `/output`. Python 3.13, standard
library only, fully deterministic, well inside the 2-second cap.
A missing or malformed input yields an empty list instead of a crash.
