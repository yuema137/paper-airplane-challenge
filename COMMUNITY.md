# Community competition

[Enter a plane](https://github.com/yuema137/paper-airplane-challenge/issues/new?template=00-enter.yml) · [View entries](https://github.com/yuema137/paper-airplane-challenge/issues?q=is%3Aissue%20label%3Acommunity-entry) · [Rules](PROBLEM.md) · [Flight viewer](https://yuema137.github.io/paper-airplane-challenge/)

Anyone with a GitHub account can enter. Give each parameter setting its own number and public issue. The maintainer checks originality and reproducibility, then runs the pinned evaluator. Use a new number for a changed design after review. A self-reported result cannot earn a place.

## [Top 10](README.md#top-10)

The homepage combines reference flights and verified community entries. Each numbered configuration has one score. The ten highest means appear on the homepage. Exact ties share a rank. At the cutoff, the earlier listed entry keeps the place. [All community reviews](https://github.com/yuema137/paper-airplane-challenge/issues?q=is%3Aissue%20label%3Acommunity-entry) stay accessible even if an entry leaves the top ten.

Rank by the unrounded mean, highest first. Exact ties share a place. A missing flight leaves the whole attempt unranked. The reviewer posts the five distances, mean, award evidence, input SHA-256 and evaluator SHA-256 on the issue before updating this board. The first community edition uses the 100-second evaluator identified in [results.json](docs/results.json) by competition_kit_sha256.

### Check the wing area before accepting a result

When folded layers lie on top of one another, their mass counts separately but their shared aerodynamic surface counts once. In a 45° wingtip test, v0.1 counted 37.25 mm² twice on one side. The [supplemental surface check](https://github.com/yuema137/paper-airplane-challenge/blob/main/tools/surface_guard.py) compares each plane's paper footprint with the aerodynamic strips and checks for overlaps and gaps. This works for asymmetric designs too.

From a checkout of the community repository in the kit environment, run `python tools/surface_guard.py design.json`. Compare its `source_sha256` with the evaluator's input digest. Hold any mismatch or unresolved result for review. This check runs outside the archived v0.1 download. It does not change the flight equations or fix an affected score.

### Updating the standings

Once the independent review is complete, a maintainer appends a record to [community-results.json](community-results.json) in verification order. Include `issue` (number), `author` (GitHub handle), `name` (numbered configuration), `speed` (m/s), `elevation` and `pitch` (degrees), `distances` (five evaluator measurements in metres), `input_sha256`, `kit_sha256` and `verified` set to true. Use the organizer run and its public review record. Run `python tools/leaderboard.py` and `python tools/leaderboard.py --check` and commit both files. Posting an issue alone cannot change the standings.

For stunt highlights, save the reviewed evaluator output as `reviewed/<issue>/awards.json` before rebuilding the tables. Check the input hash, all five throws and the event evidence against the public review. An entry without this file appears only in the distance rankings if it qualifies.

## Possible future transfer

Participation here is independent of Physics Commons. The optional checkbox permits forwarding this entry for OpenPhysics review. Leaving it blank has no effect on local ranking. To change permission, comment on your issue before transfer. The public issue remains visible.

Before any handover, recheck consent and the organizer's terms. For opted-in entries retain the issue URL and revision, public credit, guide, source links, exact input and parameters, evaluator version and hash, trial evidence, mean and awards. Only send the approved set after organizer agreement. If rules change, replay the design under the new rules and record the new result separately. Official acceptance, publication and ranking are up to the receiving organizers.

## Big Loop

Earn this extra GitHub community medal by flying a closed loop **wider than 20 cm in every direction** in its best-fitting vertical view. Exactly 20 cm falls short. A tall, narrow curl can earn Vertical loop alone. A qualifying Big Loop earns both. The best single throw counts. Report all five throws and the number of hits.

After running the pinned evaluator, run `python tools/score_loops.py PATH_TO_OUTPUT` from this repository in the kit environment. Reviewers use their own replay and attach the resulting JSON to the entry review. The bonus runs separately from the frozen v0.1 kit and leaves distance and existing awards unchanged.

For each v0.1 Vertical loop interval, the checker looks for an actual crossing of the projected centre-of-mass path. It fits a vertical plane to the closed portion by minimizing squared perpendicular distance weighted by 3D path length. Only the compass direction of the plane varies. Two projected points can coincide at different depths. The checker never draws a closing segment across a gap.

The checker keeps the widest simple closure found per interval. It measures the minimum separation of parallel supporting lines around the convex hull, including diagonal orientations, and compares the width rounded to 12 decimal places in metres. Ambiguous fits, failed iterations and closures spanning separate turn intervals receive no credit. Turn duration uses the start and end of the direction change. Big Loop duration uses the two crossings of the same projected point. Both are elapsed seconds per event.
