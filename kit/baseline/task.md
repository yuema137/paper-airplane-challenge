# How far can you fly one sheet of A4 paper?

Design a paper aircraft and choose its release conditions to maximize the mean horizontal distance of three perturbed flights. You may also seek flight-performance, obstacle and aerobatic achievements with the same aircraft.

## Common material and release conditions

Start with one sheet measuring **210 by 297 mm**, with areal mass **80 g/m2** and nominal thickness **110 micrometres**. You may fold it and cut material away. Keep one connected piece and add no material. The evaluator counts the retained paper in every layer when it computes mass, centre of mass and inertia.

The air is still and fixed at **25 C (298.15 K), 101325 Pa**. Gravity is **9.80665 m/s2**. Release the centre of mass **1.5 m above the ground**, with zero initial angular velocity. Choose a speed satisfying **0 < v <= 40 m/s** and a velocity elevation between **-90 and +90 degrees**. Choose the aircraft's attitude independently of that velocity direction.

Both public frames are right-handed, with x forward, y left and z up. The submitted unit quaternion has order **w, x, y, z** and maps body vectors into world vectors. The prescribed velocity has no lateral component; aircraft yaw, pitch and roll remain independent choices.

## What to submit

Place `design.json` in a submission directory. It must contain the ordered fold and cut operations, the final triangulated material map, and one primary release condition. The material map records where each retained part of the original sheet ends up. The evaluator replays the operations and compares that result with the submitted map.

To seek additional achievements, optionally add `extra.json`, a JSON array with up to two additional distinct release objects in the same format as the primary `launch`. All releases use the same reconstructed aircraft. Repeated release states are deduplicated before evaluation. Do not submit scores, saved trajectories, executable model code, material constants or weather settings.

The input format is in `baseline/files/submission.schema.json`. The authoring helper accepts millimetre recipes and emits metre-based submissions. Its editable recipe format is in `baseline/check_data/paper-a4/authoring/recipe.schema.json`. Follow [the participant guide](files/participant-guide.md) to construct a new input.

## Evaluate a submission

From the archive root, install `baseline/files/requirements.txt` in a Python 3.12.14 environment. The local example can then be evaluated with:

```sh
python -I ensemble/run_ensemble.py baseline/files/examples/basic-30 --kit baseline --output results
```

Replace the example directory with your own submission directory. The output directory must be new and outside `baseline`. Each `design.json` and `extra.json` file has a 4,000,000-byte limit. The output preserves each independently checked flight and the release to which it belongs.

Use `baseline/check.py` for diagnostic tests only. The enclosing `ensemble/run_ensemble.py` entry applies the distance aggregation, all-tilt achievement checks and consistency requirements used for comparison.

## Distance score

For the primary release, the evaluator rotates the body-to-world attitude by **-0.5, 0 and +0.5 degrees about the fixed world x axis**. The rotation is left-multiplied onto the submitted quaternion. Release speed, velocity direction, initial position, aircraft geometry and zero initial spin remain unchanged.

Each flight ends at the first ground contact. Its distance is the horizontal straight-line displacement of the centre of mass between release and contact. The main score is the arithmetic mean of the three primary distances. All three primary flights must complete and pass their checks. An unresolved or missing primary flight leaves the main score empty. A missing result is never replaced by zero or dropped from the mean.

Extra releases also receive all three tilts and challenge checks. They do not contribute distance to the primary mean. An incomplete extra release can leave the primary score intact while challenge coverage is marked provisional.

The three tilts are fixed sensitivity cases. They do not describe a measured distribution of human throwing errors, and they do not test changes in release speed or velocity direction.

## Flight achievements

All completed tilts of the primary and optional releases are checked. For ordinary achievements, one qualifying flight is sufficient and the evaluator retains the best single-flight value. Complete rolls or loops may accumulate within one flight. Values and partial actions from separate flights cannot be added.

The following six targets require all three tilts of one and the same release to meet the target: **Single hoop, Thread three hoops, Boomerang, Straight flight, Target landing, Clear the fence and land**. A negative tilt from one release cannot combine with a positive tilt from another. The evaluator records the complete winning groups and individual hits.

**Boomerang and Straight flight remain Pilot targets**, even when a complete group succeeds. Pilot targets report their observations and consistency results but award no credit. The other four named targets can earn consistency badges. There are 19 targets in total, including ten credit-bearing targets and nine Pilot targets. Read [the challenge guide](files/challenges.md) for their geometric and temporal thresholds.

## Numerical model and unresolved cases

The common evaluator holds folded geometry fixed in flight and uses approximate aerodynamic sections with AeroSandbox and NeuralFoil. It integrates rigid-body motion using RK45 with a maximum step of 0.005 s, relative tolerance 1e-7, absolute tolerance 1e-9 and a 15 s flight horizon. These are numerical settings, not an error bound against physical flight.

The fold check screens sampled poses and additional poses around geometric transitions. A witnessed transverse crossing rejects the design. Passing those checks does not certify finite-thickness layer order or every point of the continuous folding motion. A valid fold can also produce a shape that the current aerodynamic representation cannot evaluate. Such runs remain unresolved.

The baseline kit declares the process, geometry-search and aerodynamic-call budgets in its source. The enclosing runner's `--timeout` is a wall limit per isolated release evaluation, including that release's three tilts. The default is 3600 seconds. Reaching a budget does not establish physical failure and supplies no missing flight result. All results retain `official_score=false` in this research release.

Rapier 5 degrees uses the same Rapier folds, opening the wings to 85 degrees on each side of the centre panel. The wingtips sit five degrees above horizontal.

Bailey Arrow follows [Kevin Bailey Arrow](https://www.paperairplanedesign.com/pdf/Arrow_Sample.pdf) adapted to A4.

The Raven adapts [Fold ’N Fly instructions](https://www.foldnfly.com/50.html) to A4.
