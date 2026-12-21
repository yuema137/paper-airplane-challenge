# Community competition

> **Display note (December 2026).** The website and the boards in the README currently list only flights that stay inside the simulator's covered range (gliding flight: at most half of the flight time stalled or in mostly spanwise flow). Stunt and medal displays are paused on the website. The rules in [PROBLEM.md](PROBLEM.md) are unchanged; a rules revision will follow in a later version.

[Enter a plane](https://github.com/yuema137/paper-airplane-challenge/issues/new?template=00-enter.yml) · [View entries](https://github.com/yuema137/paper-airplane-challenge/issues?q=is%3Aissue%20label%3Acommunity-entry) · [Rules](PROBLEM.md) · [Flight viewer](https://yuema137.github.io/paper-airplane-challenge/)

Anyone with a GitHub account can enter. Give each parameter setting its own number and public issue. Whether an entry counts follows mechanically from the rules and code: the entry form is complete, the exact `design.json` replays in the pinned evaluator, every ranking flight reaches confirmed first contact and passes `check_trials.py`, and `tools/shape_guard.py` reports `eligible` for the same input hash. The maintainer runs these steps; there is no originality, appearance or instruction-matching judgement. All distances are simulation scores until designs have been thrown and measured. Use a new number for a changed design after evaluation. A self-reported result cannot earn a place.

## [Top 10](README.md#top-10)

The homepage combines reference flights and verified community entries on the five public practice draws. Each numbered configuration has one score. The ten highest means appear on the homepage. Differences below 0.05 m are ties and share a rank. At the cutoff, the earlier listed entry keeps the place. [All community entries](https://github.com/yuema137/paper-airplane-challenge/issues?q=is%3Aissue%20label%3Acommunity-entry) stay accessible even if an entry leaves the top ten.

Rank by the unrounded mean, highest first. A missing flight leaves the whole attempt unranked. The reviewer posts the five distances, mean, award evidence, input SHA-256 and evaluator SHA-256 on the issue before updating this board. Entries are evaluated with the v1.0 evaluator (100-second flight limit) identified in [results.json](docs/results.json) by competition_kit_sha256.

### Ranking draws

The competition stays open. Entries are ranked on 10 public release draws from the fixed seed `openphysics-paper-airplane/ranking-v1`. Every design gets the same ten draws (seed and index); a velocity elevation outside the allowed range is redrawn, so realized perturbations can differ near the elevation limits. The five practice draws (`openphysics-paper-airplane/preview-01`) remain for quick checks. Ten draws halve the variance of the five-draw practice mean while keeping a full ranking run short.

Reviewers run `python tools/ranking.py evaluate design.json --output NEW_DIR` in the kit environment. Draw *k* is the kit's own release protocol with seed `openphysics-paper-airplane/ranking-v1/block-⌊k/5⌋` and index *k* mod 5, so `check_trials.py` audits each block of five. The ranking score is the mean of all 10 distances. If any ranking flight lacks confirmed first contact, the entry is unranked.

**Ties.** Differences below 0.05 m are ties. Two entries are also tied when the difference of their distances, paired by draw index over the 10 ranking draws, has a 95% t-interval that contains zero (`python tools/ranking.py compare A/ranking.json B/ranking.json`). In the standings, an entry tied with the one directly above shares its place.

**Reference designs, v1.0.** Ranking means over the 10 public ranking draws, with places from the tie rule above. Practice means are the five-draw scores on the Top 10 board.

| Place | Design | Speed · Throw / nose | Practice mean (m) | Ranking mean (m) |
|:---:|:---|:---|---:|---:|
| 1 | V-Wing | 40 m/s · 35° / 35° | 62.00 | 57.07 |
| 1 | V-Wing | 40 m/s · 25° / 25° | 56.09 | 55.78 |
| 3 | Basic Dart | 40 m/s · 30° / 30° | 35.83 | 35.53 |
| 4 | Rapier +5° | 40 m/s · 30° / 30° | 34.45 | 33.81 |
| 5 | Rapier | 40 m/s · 30° / 30° | 26.63 | 26.05 |
| 6 | Rapier | 40 m/s · 45° / 45° | 20.80 | 20.24 |
| 7 | V-Wing | 40 m/s · 60° / 55° | 19.49 | 19.18 |
| 8 | The Buzz | 40 m/s · 45° / 45° | 14.43 | 13.18 |
| 9 | Bailey Arrow | 40 m/s · 45° / 45° | 9.26 | 9.30 |
| 9 | Wide Dart | 10 m/s · 15° / 20° | 8.77 | 8.57 |
| 9 | V-Wing | 5 m/s · 0° / 4° | 8.09 | 8.15 |
| 12 | Bailey Arrow | 30 m/s · 45° / 45° | 7.12 | 7.10 |
| 13 | The Raven | 40 m/s · 30° / 30° | 6.99 | 6.61 |
| 14 | The Buzz | 5 m/s · 0° / 4° | 6.30 | 6.16 |
| 15 | The Stable | 5 m/s · 0° / 4° | 3.65 | 3.55 |

Places 1 and 9 are shared: the two 40 m/s V-Wing throws are tied, and so are Bailey Arrow 40 m/s, Wide Dart and V-Wing 5 m/s (each tied with the entry directly above).

**Best known results.** The Physics Commons maintainers documented a short optimization with the v1.0 evaluator ([171 attempts, about 3.4 CPU-hours](https://gist.github.com/Schuture/c0d42abecb21d8449e9fd6088159f61f)). It reached a 10-draw ranking mean of **77.888 m** with an eligible V-Wing (v-25 fold vector, 40 m/s, 25.680° velocity elevation, 31.609° nose-up) and **54.666 m** with an eligible Basic Dart. Their prior joint Basic Dart scored **60.489 m** on the ranking draws (per the maintainers' replay); it is eligible under the v1.0.1 shape check, which makes it the best eligible Basic Dart known. These are not community entries. Credit: Physics Commons maintainers.

### Check the shape range before scoring

The flight model treats folded paper as thin wings. Shapes far outside that range (thick narrow stacks, compact packets, crumpled balls, tubes) are ineligible. The question is whether the simulator's model is valid for the shape, not whether the design looks like a plane. Flat sheets, V folds and a sheet folded once lengthwise pass.

Run `python tools/shape_guard.py design.json` in the kit environment and compare its `source_sha256` with the evaluator's input digest. It reports `eligible` (exit 0) or `ineligible` (exit 3) with the triggered flags:

- `compact envelope`: convex-hull surface of the paper mid-surface below 207.9 cm² (a flat shape counts both faces);
- `small`: area-weighted equivalent width below 35 mm;
- `slender`: equivalent width below 0.18 × equivalent length;
- `round section`: depth above 0.8 × width with scattered surface normals (largest eigenvalue of the area-weighted mean n nᵀ at most 0.55).

**A flagged design is ineligible and is not ranked.** A design the check cannot replay (exit 1, `unresolved`) is not ranked either. The maintainer posts the shape-check output on the issue and records `shape_check: "eligible"` only when the tool reports `eligible`; `tools/leaderboard.py` rejects any other value. The rule is mechanical: no maintainer decision can clear a flagged design or exclude an unflagged one. The slender limit, 0.18, lies between a flat strip a quarter of the A4 width (ratio 0.177, ineligible) and an ordinary Basic Dart (0.188, eligible).

**Flight-validity diagnostic (advisory only).** The v1.0 evaluator reports `model_validity` in `result.json`, and `tools/ranking.py` records the same fractions for the 10 ranking draws in `ranking.json`: the fraction of each flight's time with body angle of attack above 20° or with mostly spanwise flow, where the thin-wing section model is outside its intended range. Reviewers may quote it on the issue for information. It never makes a design ineligible, unranks it or changes a score. Shape eligibility (`tools/shape_guard.py`) is the only model-range rule.

### Check the wing area before accepting a result

When folded layers lie on top of one another, their mass counts separately but their shared aerodynamic surface counts once. In a 45° wingtip test, v0.1 counted 37.25 mm² of coplanar layers twice on one side; the v1.0 evaluator counts it once. The [supplemental surface check](https://github.com/yuema137/paper-airplane-challenge/blob/main/tools/surface_guard.py) remains an independent cross-check: it compares each plane's paper footprint with the aerodynamic strips and checks for overlaps and gaps. This works for asymmetric designs too.

From a checkout of the community repository in the kit environment, run `python tools/surface_guard.py design.json`. Compare its `source_sha256` with the evaluator's input digest. Since v1.0 the evaluator counts coplanar layers once itself, so this check is a diagnostic: report any mismatch or unresolved result as a possible bug. It runs outside the evaluator download and does not change eligibility, the flight equations or any score.

### Updating the standings

Once the evaluation and the eligibility checks above are complete, a maintainer appends a record to [community-results.json](community-results.json) in verification order. Include `issue` (number), `author` (GitHub handle), `name` (numbered configuration), `speed` (m/s), `elevation` and `pitch` (degrees), `distances` (five evaluator measurements in metres on the practice draws), `input_sha256`, `kit_sha256`, `shape_check` and `verified` set to true. Use the organizer run and its public review record. Run `python tools/leaderboard.py` and `python tools/leaderboard.py --check` and commit both files. Posting an issue alone cannot change the standings.

For stunt highlights, save the reviewed evaluator output as `reviewed/<issue>/awards.json` before rebuilding the tables. Check the input hash, all five throws and the event evidence against the public review. An entry without this file appears only in the distance rankings if it qualifies.

## Possible future transfer

Participation here is independent of Physics Commons. The optional checkbox permits forwarding this entry for OpenPhysics review. Leaving it blank has no effect on local ranking. To change permission, comment on your issue before transfer. The public issue remains visible.

Before any handover, recheck consent and the organizer's terms. For opted-in entries retain the issue URL and revision, public credit, guide, source links, exact input and parameters, evaluator version and hash, trial evidence, mean and awards. Only send the approved set after organizer agreement. If rules change, replay the design under the new rules and record the new result separately. Official acceptance, publication and ranking are up to the receiving organizers.

## Big Loop

Earn this extra GitHub community medal by flying a closed loop **wider than 20 cm in every direction** in its best-fitting vertical view. Exactly 20 cm falls short. A tall, narrow curl can earn Vertical loop alone. A qualifying Big Loop earns both. The best single throw counts. Report all five throws and the number of hits.

After running the pinned evaluator, run `python tools/score_loops.py PATH_TO_OUTPUT` from this repository in the kit environment. Reviewers use their own replay and attach the resulting JSON to the entry review. The bonus runs separately from the evaluator kit and leaves distance and existing awards unchanged.

For each Vertical loop interval reported by the evaluator, the checker looks for an actual crossing of the projected centre-of-mass path. It fits a vertical plane to the closed portion by minimizing squared perpendicular distance weighted by 3D path length. Only the compass direction of the plane varies. Two projected points can coincide at different depths. The checker never draws a closing segment across a gap.

The checker keeps the widest simple closure found per interval. It measures the minimum separation of parallel supporting lines around the convex hull, including diagonal orientations, and compares the width rounded to 12 decimal places in metres. Ambiguous fits, failed iterations and closures spanning separate turn intervals receive no credit. Turn duration uses the start and end of the direction change. Big Loop duration uses the two crossings of the same projected point. Both are elapsed seconds per event.
