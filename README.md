# Paper Airplane Challenge

Remember racing paper airplanes as a kid? Start with one sheet of A4 paper. Choose the folds, cuts and throw. Can you beat **53.5535 m** across three slightly different releases?

This is an independent research preview for a proposed Physics Commons problem. The leaderboard contains reference flights only. The score measures performance in the supplied simulation. It does not establish a real-world distance record.

[Problem and sources](PROBLEM.md) · [Download the replay kit](docs/paper-airplanes-8c9de42da519.zip) · [Build your first design](kit/baseline/files/participant-guide.md) · [Badge rules](kit/baseline/files/challenges.md)

## Replay the Basic Dart

Use Python 3.12.14 on macOS or Linux. From this repository, start in `kit/`. If you downloaded the ZIP alone, start in its extracted directory and skip the first line.

```sh
cd kit
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r baseline/files/requirements.txt
python -I baseline/smoke.py
python -I ensemble/run_ensemble.py baseline/files/examples/basic-30 --kit baseline --output results
```

Look for `aggregate.score` in `results/result.json`. Use a fresh output directory for every run. A submitted design supplies `design.json` and optionally `extra.json`. The evaluator reconstructs the aircraft and recomputes the flights.

| Basic Dart, 40 m/s | −0.5° | 0° | +0.5° | Mean |
| --- | ---: | ---: | ---: | ---: |
| Horizontal displacement | 51.0143 m | 58.6317 m | 51.0144 m | 53.5535 m |

The wind is zero, the air temperature is 25°C and the release height is 1.5 m. The shape stays fixed in flight. See the [model and limitations](kit/baseline/task.md) and [14 reference throws](kit/README.md). Only the primary throw contributes to distance.

## Explore the page

Open [docs/index.html](docs/index.html) locally after downloading the repository, or serve the `docs/` directory from any static web server. The page includes flight replays, nine aircraft designs, challenges and comparisons with measured data. It accepts no uploads. No competition entries are being collected.

## Check the release

From the repository root with the environment above activated, run the scoring tests and eight deliberately invalid designs.

```sh
(cd kit/ensemble && python -m unittest test_aggregate)
python -I tests/reject.py docs/paper-airplanes-8c9de42da519.zip
```

[Expected input diagnostics](tests/controls.json) · [Release checks](tests/checks.json) · [Preparation summary](kit/baseline/preparation.md)

The replay ZIP is identical to the kit used for the reference flights. SHA-256: `8c9de42da519a6783a73b4854da99001770d624a9545f96750a649f384f06e1f`. Use an isolated environment for independent evaluation. A public intake service would need separate resource controls and review.

## Credits

Developed by Yue Ma with AI assistance. The [references](PROBLEM.md#sources) and [design notes](kit/baseline/task.md) identify the published folds, experiments and software used. Third-party dependencies are installed separately and retain their respective licenses.
