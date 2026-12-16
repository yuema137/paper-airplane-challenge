# Paper aircraft design challenge

Fold and cut one sheet of A4 paper, choose how to release it, and compare the resulting flights. The distributed evaluator reconstructs the aircraft and calculates its motion in still air at **25 C (298.15 K) and 101325 Pa**.

Unpack the archive into an empty directory. Run the following commands from the archive root with Python 3.12.14.

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r baseline/files/requirements.txt
python -I baseline/smoke.py
python -I ensemble/run_ensemble.py baseline/files/examples/basic-30 --kit baseline --output results
```

Use a new output directory for each evaluation. The command writes `results/result.json` and preserves the inputs, settings, individual trajectories and checked receipts. The evaluator requests CPU computation and needs no network during a run.

The main distance is the mean of three flights with initial attitude tilts of **-0.5, 0 and +0.5 degrees** about the fixed world x axis. All three flights also receive challenge checks. You may add up to two other release conditions for the same aircraft; each receives its own three flights, for at most **nine flights** in a complete submission.

Six named challenges require success on all three tilts of one release condition. Other challenges take the best single qualifying flight. Challenge counts and values never add across different flights. Pilot targets report observations without awarding credit. See [the challenge guide](files/challenges.md) for the exact targets and consistency requirements.

Create your own submission with [the participant guide](files/participant-guide.md). The [task statement](task.md) defines the common material, release limits and scoring. The evaluator rebuilds a design from its fold and cut operations; submitted distance values or trajectories are not accepted as evidence.

`baseline/check.py` is a diagnostic entry for individual kit tests. Its summary does not apply the enclosing evaluator's all-tilt consistency policy. Use `ensemble/run_ensemble.py` for the reported distance and challenge book.

The result is a fixed numerical-model comparison. Creases remain fixed during flight, and aerodynamic predictions still require physical validation. The supplied examples demonstrate complete, reproducible inputs. Their outcome depends on this evaluator version, so recompute them with the command above before making a comparison.
