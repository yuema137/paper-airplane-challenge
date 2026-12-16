# Paper Airplane Challenge

Remember folding a paper airplane as a kid and racing your friends to see whose plane would fly the farthest? Maybe you sharpened the nose, bent the wings up a little, or changed the way you threw it. Here you can try all three, starting with one sheet of A4 paper.

Choose the folds and the throw that maximize the mean horizontal displacement in the three simulations below. Use one A4 sheet. No tape, glue or added mass.

## How to enter

Use Python 3.12.14 in an isolated environment. From the unpacked directory, run

```sh
python -m pip install -r baseline/files/requirements.txt
python -I baseline/smoke.py
python -I ensemble/run_ensemble.py baseline/files/examples/basic-30 --kit baseline --output results
```

Read `aggregate.score` in `results/result.json`. Use a fresh output folder each time. Replace `baseline/files/examples/basic-30` with your own submission directory. The [recipe tutorial](baseline/files/participant-guide.md) describes how to create design.json inside the baseline directory. Use baseline/check.py only for diagnostics. Only the ensemble command above produces the official result. Supply only design.json and optional extra.json. The operator chooses the kit and output directory.

## Design rules

Use one sheet of 210 × 297 mm, 80 g/m² paper. Release from 1.5 m with zero spin, at up to 40 m/s. Choose the throw direction and body orientation independently. See [the rules](baseline/task.md) for allowed cuts and folds.

## Distance

Every aircraft flies in still air at 25°C and 101,325 Pa. Fold angles stay fixed. Tilt the aircraft by −0.5°, 0° and +0.5° about the fixed forward axis without changing its velocity. Average the three horizontal distances from release to first contact. A missing primary flight leaves the score unresolved.

## Challenges

A stunt needs one successful flight. A consistency challenge needs **all three tilts of the same throw**. Three hits split between throws do not qualify. The consistency list is Single hoop, Thread three hoops, Target landing, Clear the fence and land, Straight flight and Boomerang. The last two are experimental. See [the catalogue](baseline/files/challenges.md) for thresholds. Ten challenges award badges. Nine remain experimental.

You may nominate two additional throws of the same aircraft in extra.json. Each adds three flights. Only the main throw counts toward distance. Different badges may use different throws. Repeated tricks count within one flight only. Each badge reports the number and identities of successful flights and any qualifying groups. If an optional run is incomplete, the badge report remains provisional.

## Reference results

| Aircraft | Speed | Throw / nose | −0.5° | 0° | +0.5° | Mean |
|---|---:|---:|---:|---:|---:|---:|
| Basic Dart | 40 m/s | 30° / 30° | 51.0143 m | 58.6317 m | 51.0144 m | 53.5535 m |
| V-Wing | 40 m/s | 35° / 35° | 50.8856 m | 50.8863 m | 50.8856 m | 50.8858 m |
| Rapier +5° | 40 m/s | 30° / 30° | 42.5333 m | 55.3354 m | 42.2607 m | 46.7098 m |
| Rapier | 40 m/s | 30° / 30° | 37.4641 m | 49.0335 m | 36.2989 m | 40.9322 m |
| V-Wing | 40 m/s | 60° / 55° | 36.5168 m | 36.5239 m | 36.5168 m | 36.5192 m |
| Rapier | 40 m/s | 45° / 45° | 27.8616 m | 36.9667 m | 28.0069 m | 30.9451 m |
| The Buzz | 40 m/s | 45° / 45° | 15.2896 m | 31.0676 m | 15.2896 m | 20.5489 m |
| The Raven | 40 m/s | 30° / 30° | 6.6547 m | 37.3980 m | 6.6503 m | 16.9010 m |
| Bailey Arrow | 40 m/s | 45° / 45° | 19.5464 m | 7.8447 m | 19.7091 m | 15.7001 m |
| Wide dart | 10 m/s | 15° / 20° | 13.5273 m | 16.8208 m | 13.5273 m | 14.6251 m |
| Bailey Arrow | 30 m/s | 45° / 45° | 13.0279 m | 8.8846 m | 13.0279 m | 11.6468 m |
| The Buzz | 5 m/s | 0° / 4° | 7.7387 m | 7.8936 m | 7.7387 m | 7.7904 m |
| V-Wing | 5 m/s | 0° / 4° | 5.2768 m | 5.2770 m | 5.2768 m | 5.2768 m |
| The Stable | 5 m/s | 0° / 4° | 3.8834 m | 6.8118 m | 3.8834 m | 4.8595 m |

The [single-setting engine notes](baseline/task.md) describe the rigid model, source designs and physical comparisons. They apply to each group separately. The archive includes reference results in reference.json for inspection. The evaluator never reads that file to score a design.
