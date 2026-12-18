# Changelog

## v1.0

### Competition policy

- The competition is always open. There are no rounds, deadlines or commit–reveal submissions, and entries and rankings are open. Removed the remaining "preview", "closed" and "official entries await approval" wording from the README, rules, community page, issue form and site.
- Practice and ranking draws are separate. The five public draws from seed `openphysics-paper-airplane/preview-01` are the practice set (the seed name is unchanged). Rankings use the mean over 10 public draws from seed `openphysics-paper-airplane/ranking-v1`, shared by every design (`tools/ranking.py`). If any of the 10 flights lacks confirmed first contact, the entry is unranked.
- Ties: entries are tied when their scores differ by less than 0.05 m, or when the paired 95% t-interval of their differences over the 10 ranking draws contains zero (`python tools/ranking.py compare`). `tools/leaderboard.py` applies the 0.05 m rule.
- Shape eligibility: `tools/shape_guard.py` holds shapes that fall outside the range where the thin-wing model is valid. The check asks whether the simulator is valid for the shape, not whether the design looks like a plane. Held shapes are reviewed case by case and are not scored until a reviewer records `shape_check` (`eligible` or `cleared-after-review`) in `community-results.json`.
- All distances are called simulation scores, as opposed to measured throws.
- Python: any 3.12.x patch release (previously pinned to 3.12.14).

### Evaluator

- Added spanwise skin friction (Blasius and Prandtl–Schlichting flat plate) on the true wetted area, and blunt-edge pressure drag on the edges and ends of folded stacks using the real stack thickness (110 µm per layer, C_pair = 1.0). Both are a separate compiled force term (`stack_drag.py`).
- The finite-wing factors use a yawed-wing aspect ratio, which equals the v0.1 aspect ratio in chordwise flow and never exceeds it.
- Fixed coplanar overlapping layers being counted twice in the aerodynamic surface (37.25 mm² on one side in the 45° wingtip test). Triangles are now grouped into planes independently of normal orientation (`tests/coplanar_grouping.py`). `tools/surface_guard.py` stays as an independent cross-check.
- Added a flight-validity diagnostic (`kit/validity.py`). `result.json` reports `model_validity`: for each of the five flights, the fraction of flight time with body angle of attack above 20° (`high_alpha_fractions`), with spanwise-dominant flow beyond 60° sweep over more than half the planform (`spanwise_flow_fractions`), or either (`outside_validity_fractions`), plus their five-flight mean (`mean_outside_validity_fraction`). `validity.json` has the per-flight details. The diagnostic is reported for information only (`advisory`). It never holds, unranks or changes a score. Shape eligibility (`tools/shape_guard.py`) is the only hold mechanism. `tools/ranking.py` records the same fractions for the 10 ranking draws, also advisory only.
- `kit/MODEL.md` documents the force model, the v1.0 changes, their sources and the remaining limitations.
- Evaluator download: `docs/paper-airplanes-v1.0.zip`, SHA-256 `c9002a4c1bf3a4daa907d742ce462b64630b78ec1fe18f8faf13e25e7c81ff65` (deterministic; rebuild with `python tools/build_kit.py`). The v0.1 download stays available as an archive.

### Score changes

Reference scores were regenerated with the v1.0 evaluator. They are not comparable with v0.1 scores.

- Reference flights (9 designs, 15 settings, 75 flights), five-draw means from `docs/results.json`:

| Design | Speed (m/s) | Elevation / pitch | v0.1 mean (m) | v1.0 mean (m) | Change (m) |
|:---|---:|:---|---:|---:|---:|
| V-Wing | 40 | 25° / 25° | 59.00 | 103.90 | +44.90 |
| V-Wing | 40 | 35° / 35° | 56.53 | 98.64 | +42.11 |
| V-Wing | 40 | 60° / 55° | 16.37 | 18.86 | +2.48 |
| V-Wing | 5 | 0° / 4° | 8.48 | 8.32 | -0.16 |
| Basic Dart | 40 | 30° / 30° | 38.60 | 38.03 | -0.57 |
| Rapier +5° | 40 | 30° / 30° | 38.60 | 36.58 | -2.02 |
| Rapier | 40 | 30° / 30° | 30.46 | 27.87 | -2.59 |
| Rapier | 40 | 45° / 45° | 23.95 | 21.48 | -2.48 |
| The Buzz | 40 | 45° / 45° | 16.14 | 14.76 | -1.38 |
| The Buzz | 5 | 0° / 4° | 6.43 | 6.57 | +0.14 |
| The Raven | 40 | 30° / 30° | 6.91 | 7.07 | +0.16 |
| Bailey Arrow | 40 | 45° / 45° | 10.16 | 10.84 | +0.67 |
| Bailey Arrow | 30 | 45° / 45° | 7.83 | 6.91 | -0.92 |
| Wide dart | 10 | 15° / 20° | 9.36 | 10.12 | +0.76 |
| The Stable | 5 | 0° / 4° | 3.68 | 3.68 | 0.00 |

- V-Wing 40 m/s, 25°/25°: 59.00 m → 103.90 m. V-Wing 40 m/s, 35°/35°: 56.53 m → 98.64 m. Spanwise skin friction gives a small side force in sideslip at the low-speed apex, so the flight turns once and glides straight instead of spiralling down (single-term ablations in `kit/MODEL.md`). <<TBD-vwing>> (decision on spanwise friction for single-sheet wings pending a sensitivity study).
- Other references change by a few metres, mostly downwards from the added drag (Basic Dart 38.60 → 38.03 m, Rapier +5° 38.60 → 36.58 m, Rapier 30.46 → 27.87 m).
- Changes in Top 10 order and stunt or medal results: <<TBD>>.
- Community entries: <<TBD>> (replayed under v1.0, with the v0.1 results recorded separately).

### Site and documentation

- Updated `README.md`, `PROBLEM.md`, `COMMUNITY.md`, `CONTRIBUTING.md`, `kit/README.md`, the entry issue form, `docs/guide.html`, `docs/index.html` and the site script for v1.0. Rebuilt `docs/problem.md` and `docs/agent-brief.md`, and updated `kit/SHA256SUMS`.
- Added `tests/ranking.py`, `tests/shape_guard_cases.py` and `tests/shape_guard_designs.py`.
