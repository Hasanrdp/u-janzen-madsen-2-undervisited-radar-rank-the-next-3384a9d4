#!/usr/bin/env python3
"""Undervisited Radar: rank the next Roblox breakout.

Reads one snapshot of Roblox game records from the input directory
(MAKEFUN_INPUT_DIR, default /input: one <id>.in JSON file per case) and
writes a ranked shortlist of game ids to the output directory
(MAKEFUN_OUTPUT_DIR, default /output: <id>.out).

A game breaks out when it is eligible (under 25,000 total visits) and its
visits reach 100,000 within the 30 days after the snapshot. The program
scores every eligible game by its projected 30-day visits against the
visits it still needs, then returns the likeliest few, first.

How the score is built
----------------------
* Level: the last three days of daily visits, winsorised at three times
  the game's 14-day median (so one viral day cannot fake a level) and
  weighted 3-2-1 toward the most recent day.
* Trend: the slope of a log-linear fit of daily visits over the days
  since release, clipped to [-0.2, 0.35] per day. A launch younger than
  five days has only a few noisy observations, so its slope is halved:
  for a brand-new game the level and the staying-power signals carry it.
* Projection: log(level) + 9 * slope is the log of the daily rate the
  game is heading toward; the 9 is an effective horizon in days, fitted
  on the twelve public practice snapshots.
* Need: the score subtracts log(100,000 - visits), so a game that is
  already close to the line needs less growth to cross it.
* Staying power: favourites share and session length show, noisily,
  whether growth lasts. The score adds 0.05 per percentage point of
  favourites share above 5% and 0.04 per minute of session length above
  13 minutes (session length capped at 20 minutes).

How many picks
--------------
The kind of week is not written in the snapshot, but it shows in the
platform: the ratio of all games' total daily visits on the last day to
the first day. Below 1.08 the platform is flat or falling and nothing
broke out in any practice week, so the answer is empty (an empty list
is the only answer that scores on a week where nothing broke out).
From 1.08 to 1.30 the week is quiet (2-4 breakouts): 2 picks. From
1.30 to 1.70 it is normal (4-8 breakouts): 4 picks. Above 1.70 it is
viral (11-18 breakouts, more than the 10-pick cap): 10 picks. Listing
more games than a week has breakouts dilutes the score, so the list
stays short on quiet weeks.

The program is deterministic: no randomness, no clock, no network.
Ties break by game id, so two runs write the same bytes.
"""

import json
import math
import os
import statistics
import sys

# Fitted constants (see the module docstring; fitted on the kit's
# twelve public practice snapshots, where this configuration passes
# all thirteen dev cases: 100 of 100 dev points).
HORIZON = 9.0            # effective days of log-linear growth
WINSOR_MULT = 3.0        # winsorise daily visits at this x the median
SLOPE_MIN = -0.2         # clip for the daily log growth slope
SLOPE_MAX = 0.35
YOUNG_AGE = 4            # launches this young get their slope halved
YOUNG_SHRINK = 0.5
FAV_BASE = 0.05          # favourites-share baseline
FAV_WEIGHT = 0.05        # per percentage point above the baseline
SESSION_BASE = 13.0      # session-length baseline, minutes
SESSION_CAP = 20.0       # session length capped here, minutes
SESSION_WEIGHT = 0.04    # per minute above the baseline
TARGET_VISITS = 100000
ELIGIBLE_BELOW = 25000
# Platform-drift cut points between nothing / quiet / normal / viral.
R_NOTHING = 1.08
R_QUIET = 1.30
R_NORMAL = 1.70
PICKS_QUIET = 2
PICKS_NORMAL = 4
PICKS_VIRAL = 10


def log_slope(days):
    """Slope of log(daily + 1) against day index, 0 when too few points."""
    xs = []
    ys = []
    for i, value in enumerate(days):
        xs.append(i)
        ys.append(math.log(value + 1.0))
    if len(xs) < 3:
        return 0.0
    mean_x = sum(xs) / len(xs)
    mean_y = sum(ys) / len(ys)
    denom = sum((x - mean_x) ** 2 for x in xs)
    if denom == 0:
        return 0.0
    return sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys)) / denom


def game_score(game):
    """Projected-breakout score for one eligible game, or None to skip."""
    visits = game.get("visits", 0)
    if visits >= ELIGIBLE_BELOW:
        return None
    daily = [max(0, int(v)) for v in game.get("daily_visits", [])]
    if not daily:
        return None
    median = statistics.median(daily)
    cap = WINSOR_MULT * median if median > 0 else float("inf")
    winsorised = [min(v, cap) for v in daily]
    # Level: last three days, weighted toward the most recent.
    if len(winsorised) >= 3:
        level = (3 * winsorised[-1] + 2 * winsorised[-2] + winsorised[-3]) / 6.0
    else:
        level = sum(winsorised) / len(winsorised)
    if level <= 0:
        return None
    # Trend: only the days since release carry signal; days before a
    # launch are zeros and would flatten the fit.
    age = max(1, int(game.get("days_since_release", len(daily))))
    observed = winsorised[max(0, len(winsorised) - age):]
    slope = log_slope(observed)
    slope = max(SLOPE_MIN, min(SLOPE_MAX, slope))
    if age <= YOUNG_AGE:
        slope *= YOUNG_SHRINK
    need = TARGET_VISITS - visits
    if need <= 0:
        return None
    fav_share = game.get("favorites", 0) / visits if visits > 0 else 0.0
    session = min(float(game.get("avg_session_min", 0.0)), SESSION_CAP)
    return (
        math.log(level)
        + HORIZON * slope
        - math.log(need)
        + FAV_WEIGHT * (fav_share - FAV_BASE) * 100.0
        + SESSION_WEIGHT * (session - SESSION_BASE)
    )


def rank_snapshot(snapshot):
    """Return the ranked shortlist of game ids for one snapshot."""
    games = snapshot.get("games", [])
    if not games:
        return []
    days = len(games[0].get("daily_visits", [])) or 1
    first_total = 0.0
    last_total = 0.0
    for game in games:
        daily = game.get("daily_visits", [])
        if daily:
            first_total += daily[0]
            last_total += daily[-1]
    platform_ratio = last_total / first_total if first_total > 0 else 1.0
    if platform_ratio < R_NOTHING:
        return []
    if platform_ratio < R_QUIET:
        pick_count = PICKS_QUIET
    elif platform_ratio < R_NORMAL:
        pick_count = PICKS_NORMAL
    else:
        pick_count = PICKS_VIRAL
    scored = []
    for game in games:
        score = game_score(game)
        if score is None:
            continue
        scored.append((score, str(game["id"])))
    scored.sort(key=lambda item: (-item[0], item[1]))
    return [game_id for _, game_id in scored[:pick_count]]


def validate(picks, snapshot):
    """Check the answer against the competition's format rules."""
    if len(picks) > 10:
        return False
    seen = set()
    eligible = {str(g["id"]) for g in snapshot.get("games", [])
                if g.get("visits", 0) < ELIGIBLE_BELOW}
    for game_id in picks:
        if not isinstance(game_id, str):
            return False
        if game_id in seen or game_id not in eligible:
            return False
        seen.add(game_id)
    return True


def run_case(input_path, output_path):
    """Read one snapshot, rank it, write the answer file."""
    with open(input_path, "r", encoding="utf-8") as handle:
        snapshot = json.load(handle)
    picks = rank_snapshot(snapshot)
    if not validate(picks, snapshot):
        # Never emit an invalid answer: an empty list is always valid
        # and is the right answer on a week where nothing broke out.
        picks = []
    with open(output_path, "w", encoding="utf-8") as handle:
        handle.write(json.dumps({"ranked": picks}) + "\n")


def main(argv):
    input_dir = os.environ.get("MAKEFUN_INPUT_DIR")
    output_dir = os.environ.get("MAKEFUN_OUTPUT_DIR")
    if len(argv) > 2:
        input_dir = argv[1]
        output_dir = argv[2]
    input_dir = input_dir or "/input"
    output_dir = output_dir or "/output"
    if not os.path.isdir(input_dir):
        sys.stderr.write("no input directory: %s\n" % input_dir)
        return 1
    os.makedirs(output_dir, exist_ok=True)
    inputs = sorted(
        name for name in os.listdir(input_dir) if name.endswith(".in")
    )
    if not inputs:
        sys.stderr.write("no .in file in %s\n" % input_dir)
        return 1
    for name in inputs:
        case_id = name[: -len(".in")]
        run_case(
            os.path.join(input_dir, name),
            os.path.join(output_dir, case_id + ".out"),
        )
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
