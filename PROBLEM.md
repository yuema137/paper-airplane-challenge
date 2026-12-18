# Paper Airplanes

Remember racing paper airplanes as a kid? Fold one sheet of A4 into your own design, choose a throw, and see how far it flies in a shared simulation. Distances are simulation scores until designs have been thrown and measured. Publish the complete folding instructions so anyone can make it and try a real flight.

[Enter the independent community competition](https://github.com/yuema137/paper-airplane-challenge/issues/new?template=00-enter.yml) or [view verified standings](https://github.com/yuema137/paper-airplane-challenge/blob/main/COMMUNITY.md). The competition is always open: there are no rounds, deadlines or sealed submissions, and entries and rankings stay open. OpenPhysics transfer is optional.

## Make your airplane

Use one 210 × 297 mm sheet of 80 g/m² paper, nominally 110 µm thick. Folds and straight cuts are allowed. Retain one connected piece. You may discard paper. Do not add tape, glue, ballast or reattach cut pieces.

Submit your folding sequence, adjustable parameters and a numbered table of actual settings. The sequence defines a model; each exact setting is an individual entry. Scores and achievements belong to that entry.

Any fold or cut sequence may be entered, including variations of published designs. Changing only an existing crease angle gives another setting of the same model; a new crease or cut makes a new design. Eligibility does not depend on originality or on how closely the instructions match a source; credit your sources as described below. Gallery examples are available for testing.

Give each numbered setting its own `design.json`. This is the file evaluated by the program. Keep a separate table (`family.json` or a readable table) listing each entry number, parameter values with units and matching file. The table lets others fold each exact setting. Include readable instructions with sheet orientation, measured creases, moved layers, fold direction, cuts, discarded parts and final dimensions. Credit your sources and explain adaptations. A source link alone does not describe your exact aircraft.

## Choose a throw

Choose speed in `(0, 40]` m/s and centre-of-mass velocity elevation in `[−90°, +90°]`. Choose aircraft orientation separately. The throw direction and nose direction can differ.

Flights start 1.5 m above the ground, with zero spin, in still air at 25 °C and 101325 Pa. The folded shape remains rigid during flight.

## Score five releases

The evaluator makes five releases from your nominal throw. Independent Gaussian errors have standard deviations of 3° in aircraft roll, 3° in aircraft pitch and 1° in velocity elevation. Speed, paper and shape stay fixed. These errors define the test protocol; they have not been calibrated as measured human throwing statistics.

Measure each throw when any part of the paper first touches the ground. The origin is directly below the centre of mass at release. At first contact, take the horizontal coordinates of the centre of mass in metres. The distance is √(x² + y²), with x along the throw and y sideways. A plane that reaches 70 m and curls back to (30, 40) scores 50 m for that throw. All horizontal directions count equally. Average the five individual distances. Each flight has a 100-second simulated time limit. If first contact has not been confirmed by then, or a run cannot finish within the solver budget, the whole five-flight attempt is unresolved and receives no score. We never use the distance at timeout or average a subset. Velocity elevations outside the allowed range are redrawn. No flight is reserved for a perfect release.

### Practice draws and ranking draws

The five public draws above (seed `openphysics-paper-airplane/preview-01`) are the practice set for quick checks. Rankings use a larger public set of 10 release draws from a second fixed seed, `openphysics-paper-airplane/ranking-v1`. Every design gets the same ten draws (seed and index); a velocity elevation outside the allowed range is redrawn, so realized perturbations can differ near the elevation limits. Draw *k* (0 to 9) is the same release protocol run with seed `openphysics-paper-airplane/ranking-v1/block-⌊k/5⌋` and index *k* mod 5. The ranking score is the mean over all 10 ranking draws. All 10 flights must reach confirmed first contact; otherwise the attempt is unranked.

Differences below 0.05 m are ties. Two entries are also tied when the difference of their distances, paired by draw index over the 10 ranking draws, has a 95% t-interval that contains zero. Tied entries share a place.

Ordinary achievements use the best qualifying single flight. Stability achievements require all five releases of one nominal throw to pass. Actions accumulate within a flight, not across flights. Experimental achievements display observations without credit. Read the packaged event rules for the individual targets.

### Check the wing area before accepting a result

When folded layers lie on top of one another, their mass counts separately but their shared aerodynamic surface counts once. In a 45° wingtip test, v0.1 counted 37.25 mm² of coplanar layers twice on one side; the v1.0 evaluator counts it once. The [supplemental surface check](https://github.com/yuema137/paper-airplane-challenge/blob/main/tools/surface_guard.py) remains an independent cross-check: it compares each plane's paper footprint with the aerodynamic strips and checks for overlaps and gaps. This works for asymmetric designs too.

From a checkout of the community repository in the kit environment, run `python tools/surface_guard.py design.json`. Compare its `source_sha256` with the evaluator's input digest. Since v1.0 the evaluator counts coplanar layers once itself, so this check is a diagnostic: report any mismatch or unresolved result as a possible bug. It runs outside the evaluator download and does not change eligibility, the flight equations or any score.

### Shape range of the flight model

The simulator models folded paper as thin wings. Shapes far outside that range, such as thick narrow stacks, compact packets, crumpled balls and tubes, are ineligible. The question is whether the simulator's model is valid for the shape, not whether the design looks like a plane: flat sheets, V folds and a sheet folded once lengthwise all pass.

The [shape check](https://github.com/yuema137/paper-airplane-challenge/blob/main/tools/shape_guard.py) uses the evaluator's own reconstruction of the folded paper and counts every layer by its area. Any of the following makes a design ineligible:

- the convex hull of the paper mid-surface has less than 207.9 cm² of surface (one third of one face of A4; a flat shape counts both faces, twice its planar hull area);
- the area-weighted equivalent width is below 35 mm, or below 0.18 × the equivalent length (length and width are √(12 λ) from the eigenvalues λ of the area-weighted second moment);
- the depth exceeds 0.8 × the width, and the largest eigenvalue of the area-weighted mean of n nᵀ over the surface normals n is at most 0.55 (a round section).

Run `python tools/shape_guard.py design.json` in the kit environment. It prints `eligible` (exit 0) or `ineligible` (exit 3) with the flags that fired. A flagged design, or one the check cannot replay (exit 1), is not ranked. The rule is mechanical: no maintainer judgement can clear a flagged design or exclude an unflagged one. The `README.md` inside the v1.0 evaluator download is kept byte-identical so that the download hash and all scores stay valid; it still describes the v1.0 shape check (0.19 × length, "held for review"). Where it differs, this section and `tools/shape_guard.py` apply.

### Flight-validity diagnostic (advisory only)

The v1.0 evaluator also reports `model_validity` in `result.json`: for each flight, the fraction of flight time with body angle of attack above 20° or with mostly spanwise flow (more than 60° of sweep over more than half the planform), where the thin-wing section model is outside its intended range. This diagnostic is reported for information only. It never makes a design ineligible, unranks it or changes a score. Shape eligibility (`tools/shape_guard.py`) is the only model-range rule.

## Try it for real

Real folding and flight tests are encouraged. Publish your exact instructions and settings so others can reproduce them. Clearly identify physical measurements and simulation scores.

The versioned model is supported by numerical checks, reference flights and comparisons with available physical data. Its distances remain subject to physical-model discrepancies. See Flight lab for the physical comparison and the evaluator README for the solver settings. The reference results are simulation scores, not measured throws.
