# Paper Airplanes

Remember racing paper airplanes as a kid? Fold one sheet of A4 into your own design, choose a throw, and see how far it flies in a shared simulation. Publish the complete folding instructions so anyone can make it and try a real flight.

[Enter the independent community competition](https://github.com/yuema137/paper-airplane-challenge/issues/new?template=00-enter.yml) or [view verified standings](https://github.com/yuema137/paper-airplane-challenge/blob/main/COMMUNITY.md). OpenPhysics transfer is optional. Official entries and rankings await Physics Commons review and organizer approval.

## Make your airplane

Use one 210 × 297 mm sheet of 80 g/m² paper, nominally 110 µm thick. Folds and straight cuts are allowed. Retain one connected piece. You may discard paper. Do not add tape, glue, ballast or reattach cut pieces.

Submit your folding sequence, adjustable parameters and a numbered table of actual settings. The sequence defines a model; each exact setting is an individual entry. Scores and achievements belong to that entry.

Develop an original fold or cut. Changing only an existing crease angle gives another setting of the same model. A new crease or cut can support a new design claim. A curator reviews the source and declared changes. Gallery examples are available for testing.

Give each numbered setting its own `design.json`. This is the file evaluated by the program. Keep a separate table (`family.json` or a readable table) listing each entry number, parameter values with units and matching file. Reviewers use this table to check the public instructions. Include readable instructions with sheet orientation, measured creases, moved layers, fold direction, cuts, discarded parts and final dimensions. Credit your sources and explain adaptations. A source link alone does not describe your exact aircraft.

## Choose a throw

Choose speed in `(0, 40]` m/s and centre-of-mass velocity elevation in `[−90°, +90°]`. Choose aircraft orientation separately. The throw direction and nose direction can differ.

Flights start 1.5 m above the ground, with zero spin, in still air at 25 °C and 101325 Pa. The folded shape remains rigid during flight.

## Score five releases

The evaluator makes five releases from your nominal throw. Independent Gaussian errors have standard deviations of 3° in aircraft roll, 3° in aircraft pitch and 1° in velocity elevation. Speed, paper and shape stay fixed. These errors define the test protocol; they have not been calibrated as measured human throwing statistics.

Measure each throw when any part of the paper first touches the ground. The origin is directly below the centre of mass at release. At first contact, take the horizontal coordinates of the centre of mass in metres. The distance is √(x² + y²), with x along the throw and y sideways. A plane that reaches 70 m and curls back to (30, 40) scores 50 m for that throw. All horizontal directions count equally. Average the five individual distances. Each flight has a 100-second simulated time limit. If first contact has not been confirmed by then, or a run cannot finish within the solver budget, the whole five-flight attempt is unresolved and receives no score. We never use the distance at timeout or average a subset. The review uses one published error series for every entry, redrawing only velocity elevations outside the allowed range. No flight is reserved for a perfect release.

Ordinary achievements use the best qualifying single flight. Stability achievements require all five releases of one nominal throw to pass. Actions accumulate within a flight, not across flights. Experimental achievements display observations without credit. Read the packaged event rules for the individual targets.

### Check the wing area before accepting a result

When folded layers lie on top of one another, their mass counts separately but their shared aerodynamic surface counts once. In a 45° wingtip test, v0.1 counted 37.25 mm² twice on one side. The [supplemental surface check](https://github.com/yuema137/paper-airplane-challenge/blob/main/tools/surface_guard.py) compares each plane's paper footprint with the aerodynamic strips and checks for overlaps and gaps. This works for asymmetric designs too.

From a checkout of the community repository in the kit environment, run `python tools/surface_guard.py design.json`. Compare its `source_sha256` with the evaluator's input digest. Hold any mismatch or unresolved result for review. This check runs outside the archived v0.1 download. It does not change the flight equations or fix an affected score.

## Try it for real

Real folding and flight tests are encouraged. Publish your exact instructions and settings so others can reproduce them. Clearly identify physical measurements and simulation results.

The versioned model is supported by numerical checks, reference flights and comparisons with available physical data. Its distances remain subject to physical-model discrepancies. See Flight lab for the physical comparison and the evaluator README for the solver settings. The reference results are simulated distances.


# Paper Airplanes v0.1 · offline evaluator

Start with one sheet of A4, 210 × 297 mm, 80 g/m² and 110 µm nominal thickness. Submit your fold operations and final material map in `design.json`. Straight cuts are allowed, but keep one connected piece. No added material or weight. The evaluator reconstructs the paper and checks the final map. Publish your complete human-readable fold and cut instructions alongside any entry.

Choose release speed above zero and at most 40 m/s. Choose velocity elevation from −90° to 90° and body orientation independently using a scalar-first quaternion. Initial spin is zero. We launch the centre of mass at 1.5 m in still air at 25°C.

The score is the average horizontal displacement at first paper contact across five completed flights. Each flight has a 100-second simulated horizon. Without confirmed first contact by then the entire attempt is unresolved and receives no score. The aerodynamic solver has separate safeguards of 350,000 calls and 2,700 seconds of wall time per flight. Exhausting either also leaves the attempt unresolved. All five use the same model. The fixed public protocol adds independent Gaussian roll and nose errors with standard deviation 3° each, and velocity-elevation error with standard deviation 1°. An out-of-range velocity elevation is redrawn. The published seed makes every draw reproducible. A missing or incomplete flight leaves the entry unresolved with no score.

## Install

Use Python 3.12.14 and a dedicated environment. From the extracted folder:

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -I preflight.py
```

The requirements are pinned. Installation needs packages or network access. Evaluation itself uses local files and starts no submission service.

## Run an example

```sh
.venv/bin/python -I validate.py examples/stable.json
.venv/bin/python -I evaluate.py examples/stable.json --output /absolute/path/to/new-result
```

Choose a new result directory on every run. `result.json` contains the completed score and all five distances. `verification.json` records independent checks of the five saved numerical flights. `awards.json` records award hits and their flight evidence. `trials/1` through `trials/5` contain the sampled input, exact draw, flight receipt, full trajectory and paper geometry.

The two included designs are demonstration inputs. Their names identify their source reconstruction. Their scores are generated by the current command and are not inherited from an earlier three-flight edition. For another entry, copy a design, change the fold and final map consistently, and run the validator before evaluating. The input cannot select the physics model, paper properties, solver, sampling seed or award thresholds.

## Check saved results

```sh
.venv/bin/python -I check_trials.py /absolute/path/to/new-result/source.json /absolute/path/to/new-result/trials
```

The checker independently reconstructs the five draws, replays the fold, checks true initial conditions and saved contact gaps, binds artifact hashes and first-contact receipts, and recomputes the five distances and average. It does not integrate another flight. Numerical agreement does not establish the accuracy of real-world flight distances.

The model keeps the paper rigid during flight. It uses the origin-aligned 1 nm projection grid and 8 nm boundary simplification consistently, with the same aerodynamic and contact solver for every design. `BINDING.json` names this model and protocol. `SHA256SUMS` binds all supplied files. Keep queues and personal information outside a static website.
