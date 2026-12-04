# Undervisited Radar — Sustained-Growth Breakout Ranker

[![make.fun](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/Hasanrdp/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/rank.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/Hasanrdp/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/reward.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)

An offline Python program that reads one snapshot of Roblox game records
and ranks the under-25,000-visit games most likely to pass 100,000 visits
within the next 30 days, for make.fun's
[Undervisited Radar: Rank the Next Roblox Breakout](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
bounty ($500, 15 paid places).

## How it works

Each eligible game is scored by its projected 30-day visits against the
visits it still needs to reach 100,000:

- **Level** — the last three days of daily visits, winsorised at three
  times the game's 14-day median so a single viral day cannot fake a
  level, weighted 3-2-1 toward the most recent day.
- **Trend** — the slope of a log-linear fit of daily visits since
  release, clipped to [-0.2, 0.35] per day. Launches younger than five
  days have only a few noisy observations, so their slope is halved and
  the level and staying-power signals carry them instead.
- **Projection** — `log(level) + 9 * slope - log(100,000 - visits)`,
  with 9 an effective horizon in days fitted on the kit's twelve public
  practice snapshots.
- **Staying power** — favourites share and session length show, noisily,
  whether growth lasts: +0.05 per percentage point of favourites share
  above 5%, +0.04 per minute of session length above 13 (capped at 20).

**How many picks:** the kind of week shows in the platform drift — the
ratio of all games' total daily visits on the last day to the first.
Below 1.08 the platform is flat or falling and nothing broke out in any
practice week, so the answer is empty (the only answer that scores on a
week where nothing broke out). 1.08–1.30 is a quiet week: 2 picks.
1.30–1.70 is normal: 4 picks. Above 1.70 is viral: 10 picks. Listing
more games than a week has breakouts dilutes the score, so the list
stays short on quiet weeks.

The program is deterministic — no randomness, no clock, no network —
and validates its own answer (at most 10 ids, each once, each an
eligible game in the snapshot) before writing it.

## Run

```sh
python3 main.py
```

The grader mounts one `<id>.in` snapshot at `/input` (or
`MAKEFUN_INPUT_DIR`) and the program writes `<id>.out` to `/output` (or
`MAKEFUN_OUTPUT_DIR`). Locally, pass the directories instead:

```sh
python3 main.py examples/input examples/output
```

## Local grade

On the kit's thirteen public examples this entry passes all thirteen:
the brief's example plus all twelve practice snapshots, 100 of 100 dev
points. Grade it the way the server does with the kit's CLI:

```sh
node cli/makefun.mjs grade-local --kit <kit-dir> --bot <this-repo> --driver process
```

## License

MIT — see [LICENSE](LICENSE).
