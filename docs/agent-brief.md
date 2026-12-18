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


# Paper Airplanes v1.0 · offline evaluator

Start with one sheet of A4, 210 × 297 mm, 80 g/m² and 110 µm nominal thickness. Submit your fold operations and final material map in `design.json`. Straight cuts are allowed, but keep one connected piece. No added material or weight. The evaluator reconstructs the paper and checks the final map. Publish your complete human-readable fold and cut instructions alongside any entry.

Choose release speed above zero and at most 40 m/s. Choose velocity elevation from −90° to 90° and body orientation independently using a scalar-first quaternion. Initial spin is zero. We launch the centre of mass at 1.5 m in still air at 25°C.

The score is the average horizontal displacement at first paper contact across five completed flights. Each flight has a 100-second simulated horizon. Without confirmed first contact by then the entire attempt is unresolved and receives no score. The aerodynamic solver has separate safeguards of 350,000 calls and 2,700 seconds of wall time per flight. Exhausting either also leaves the attempt unresolved. All five use the same model. The fixed public protocol adds independent Gaussian roll and nose errors with standard deviation 3° each, and velocity-elevation error with standard deviation 1°. An out-of-range velocity elevation is redrawn. The published seed makes every draw reproducible. These five public draws are for practice. Community rankings use the mean over 10 separate public draws from the seed `openphysics-paper-airplane/ranking-v1` (see `tools/ranking.py` and `COMMUNITY.md` in the community repository); all 10 must reach confirmed first contact or the entry is unranked. The competition is always open. A missing or incomplete flight leaves the entry unresolved with no score. Distances are simulation scores, not measured throws.

## Install

Use Python 3.12 (any 3.12.x patch release; reference replays are byte-identical on 3.12.0, 3.12.13 and 3.12.14) and a dedicated environment. From the extracted folder:

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -I preflight.py
```

Without a working Python 3.12, `uv venv --python 3.12 .venv && uv pip install --python .venv/bin/python -r requirements.txt` sets one up. The requirements are pinned. Installation needs packages or network access. Evaluation itself uses local files and starts no submission service.

## Run an example

```sh
.venv/bin/python -I validate.py examples/stable.json
.venv/bin/python -I evaluate.py examples/stable.json --output /absolute/path/to/new-result
```

Choose a new result directory on every run. `result.json` contains the completed score, all five distances, the advisory `model_validity` fractions and an `advisory` note. `validity.json` has the per-flight details. `verification.json` records independent checks of the five saved numerical flights. `awards.json` records award hits and their flight evidence. `trials/1` through `trials/5` contain the sampled input, exact draw, flight receipt, full trajectory and paper geometry.

The two included designs are demonstration inputs. Their names identify their source reconstruction. Their scores are generated by the current command and are not inherited from an earlier three-flight edition. For another entry, copy a design, change the fold and final map consistently, and run the validator before evaluating. The input cannot select the physics model, paper properties, solver, sampling seed or award thresholds.

## Shape range

The flight model treats folded paper as thin wings. Before a community entry is scored, reviewers run `tools/shape_guard.py` from the community repository on the evaluator's reconstructed paper, counting every layer by area. A design is held for review if the convex hull of the paper mid-surface has less than 207.9 cm² of surface (a flat shape counts both faces), if its equivalent width is below 35 mm or below 0.19 × its equivalent length, or if its depth exceeds 0.8 × its width while the largest eigenvalue of the area-weighted mean n nᵀ is at most 0.55. Flat sheets, V folds and a sheet folded once lengthwise pass. A held design is not scored on the leaderboard until reviewed. The check concerns whether the model is valid for the shape, not whether it looks like a plane.

## Check saved results

```sh
.venv/bin/python -I check_trials.py /absolute/path/to/new-result/source.json /absolute/path/to/new-result/trials
```

The checker independently reconstructs the five draws, replays the fold, checks true initial conditions and saved contact gaps, binds artifact hashes and first-contact receipts, and recomputes the five distances and average. It does not integrate another flight. Numerical agreement does not establish the accuracy of real-world flight distances.

Version 1.0 adds spanwise skin friction where two or more paper layers overlap, and blunt-edge drag on the exposed edges and ends of folded stacks, using the real stack thickness. Single sheets still get no spanwise friction, as in v0.1; this known omission is kept because adding it made long-glide designs such as the V-Wing jump between flight modes. It applies a yawed-wing aspect ratio to the finite-wing factors and counts coplanar overlapping layers once in the aerodynamic surface, independently of normal orientation. It also reports, for information, the fraction of each flight spent outside the section model's range (`model_validity`). This diagnostic is advisory only: it never holds, unranks or changes a score. Shape eligibility (`tools/shape_guard.py`, above) is the only hold mechanism. [MODEL.md](MODEL.md) gives the formulas, sources and remaining limitations. v0.1 and v1.0 scores are not comparable.

The model keeps the paper rigid during flight. It uses the origin-aligned 1 nm projection grid and 8 nm boundary simplification consistently, with the same aerodynamic and contact solver for every design. `BINDING.json` names this model and protocol. `SHA256SUMS` binds all supplied files. Keep queues and personal information outside a static website.
