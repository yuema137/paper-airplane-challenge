# Create and evaluate a new design

Run commands from the archive root after installing `baseline/files/requirements.txt` in a Python 3.12.14 environment. The common conditions are still air at **25 C (298.15 K), 101325 Pa**, a 1.5 m release height and zero initial spin.

## Generate an editable design

```sh
mkdir -p submission
python -I baseline/check_data/paper-a4/authoring/author.py template --preset wide-dart --output my-recipe.json
```

The recipe is a sequence of construction operations using millimetres and degrees. For an original change, edit the `stand-body` step's `translation_mm` from `[0, 0, -10]` to `[0, 0, -12]`. The closed paper moves 12 mm below the fixed wing-opening axis before the wings open, giving a 12 mm body. Keep the other steps as exported.

```sh
python - <<'PY_EDIT'
import json
from pathlib import Path
p = Path('my-recipe.json')
r = json.loads(p.read_text())
r['name'] = 'My wide dart with a 12 mm body'
next(s for s in r['steps'] if s['id'] == 'stand-body')['translation_mm'] = [0, 0, -12]
p.write_text(json.dumps(r, indent=2) + '\n')
PY_EDIT
python -I baseline/check_data/paper-a4/authoring/author.py build --recipe my-recipe.json --speed 10 --elevation 15 --pitch 20 --output submission/design.json
python -I ensemble/run_ensemble.py submission --kit baseline --output my-results
```

`build` checks the reconstructed material and creates `design.json`. The evaluation command then checks the folding motion and calculates the three flights. It writes `my-results/result.json`; the output directory must not already exist. A packaged example can be tried directly with:

```sh
python -I ensemble/run_ensemble.py baseline/files/examples/basic-30 --kit baseline --output results
```

`baseline/check.py` is available for diagnostics. Use the enclosing runner for the final distance mean and challenge decisions.

## Fold and cut operations

Keep the recipe's `unit` as `mm`. The helper converts it into a submission using metres. Rebuild the submission whenever you change the recipe. Editing only its final coordinates breaks the comparison with the operation replay.

| Field or action | Meaning |
| --- | --- |
| `fold` | Rotate selected paper about `axis_point_mm` and `axis_direction` through the signed `angle_deg`. Positive rotation follows the right-hand rule. The angle is the change made by this operation. |
| `material_half` | Select material from the original sheet's positive-y half (`1`), negative-y half (`-1`), or both (`0`). The choice stays attached to that material as it moves. |
| `select_positive` | `null` selects all current layers in the selected material. A plane selects material currently satisfying `normal dot position > offset_mm`, including hidden layers in that region. |
| `pose` | Rotate and translate the entire sheet during construction. `translation_mm` changes construction coordinates, not release height. |
| `trim` | Cut through all current layers and keep `normal dot position <= offset_mm`. The plane normal must have length 1, and the retained material must remain connected. |

For example, append the following operation to this particular finished recipe to trim its last millimetre of tail. Its x direction runs from nose to tail.

```json
{
  "id": "trim-tail",
  "label": "Remove material beyond x = 296 mm",
  "action": "trim",
  "normal": [1, 0, 0],
  "offset_mm": 296
}
```

The evaluator calculates mass from the retained sheet. It counts overlapping layers separately and rejects added material or a disconnected remainder.

## Choose the release

`--speed` specifies centre-of-mass speed in m/s, satisfying `0 < speed <= 40`. `--elevation` specifies the velocity's angle above horizontal, between -90 and +90 degrees. `--pitch`, `--yaw` and `--roll` specify the aircraft orientation independently. In the example, velocity points upward at 15 degrees while the nose points upward at 20 degrees.

You may instead pass `--quaternion W X Y Z`, a unit quaternion from body to world. Use either the quaternion or the orientation-angle options. The helper defaults to speed 5 m/s, elevation 0 degrees, pitch 4 degrees, yaw 0 degrees and roll 0 degrees.

The evaluator applies -0.5, 0 and +0.5 degree tilts about the fixed world x axis to each requested release. It keeps velocity unchanged. Each flight ends at first ground contact. The primary result averages all three primary distances. Challenges inspect all completed tilts.

## Add optional releases for challenges

Generate another submission from the same recipe with different launch options, then copy only that generated document's `launch` object into `submission/extra.json`. The file must be a JSON array with at most two additional distinct releases. For example:

```sh
python -I baseline/check_data/paper-a4/authoring/author.py build --recipe my-recipe.json --speed 5 --elevation 0 --pitch 4 --output another-release.json
python - <<'PY_EXTRA'
import json
from pathlib import Path
launch = json.loads(Path('another-release.json').read_text())['launch']
Path('submission/extra.json').write_text(json.dumps([launch]) + '\n')
PY_EXTRA
python -I ensemble/run_ensemble.py submission --kit baseline --output my-results-with-extra
```

Every optional release receives three tilts too. One primary plus two extras therefore requires at most nine flights. Extras do not replace or improve the primary distance mean. Each ordinary achievement takes the best single qualifying flight. Six targets require one release's entire three-tilt group to succeed; the exact names and Pilot flags are in [the challenge guide](challenges.md).

## Read the result

The enclosing result includes an `aggregate` object. Its `score` is the mean primary distance in metres and its `status` is `scored` only when all primary trials are complete. The top-level `settings` records the fixed atmosphere and the checked runs. `rows` retains the verified individual trials.

For each challenge, `aggregate.badges` reports `awarded`, raw `hits`, `winning_groups`, `best_single_trial`, the hit counts and the planned denominators. `stability_required` identifies the six group-consistency targets. `pilot` identifies targets that cannot earn credit. `best_observed_single_trial` can show an isolated hit that has not satisfied a consistency requirement.

`bonus_status: provisional` means some planned challenge trials did not complete. Missing optional trials can leave the primary score intact. Missing primary trials leave it empty. Inspect `failures`, `issues` and the saved receipts before comparing results. Invalid folding, unresolved geometry or a resource limit must not be reported as a zero-distance flight.

The folded shape is rigid during flight. The geometry checks and aerodynamic model have stated limits, so the results describe this numerical evaluator rather than an experimentally calibrated flight prediction.
