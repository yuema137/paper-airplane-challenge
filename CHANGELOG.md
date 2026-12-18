# Changelog

## v1.0.1

Documentation, review-tool and test changes only. The evaluator and every score are unchanged: the v1.0 evaluator download `docs/paper-airplanes-v1.0.zip` (SHA-256 `b1777a3a64bee1fb2524c79a3bcb10c7d940f6b770976596f3ddc492ab3cae8c`), `kit/` and `docs/results.json` are byte-identical to v1.0. Thanks to the Physics Commons maintainers for their offline retest.

- Shape-check margin: the `slender` flag in `tools/shape_guard.py` now fires below 0.18 × the equivalent length (was 0.19). The v1.0 limit flagged ordinary darts: the maintainers' Basic Dart has an equivalent width of 50.39 mm over 267.97 mm (ratio 0.188), 0.52 mm short of the old limit. A flat strip a quarter of the A4 width (ratio 0.177) and all thick sticks and compact stacks stay flagged. The `compact envelope`, `small` and `round section` limits are unchanged. New fixtures cover the maintainers' Basic Dart and V-Wing designs (eligible) and two of their compact stacks (ineligible).
- Mechanical eligibility: a design flagged by `tools/shape_guard.py` is ineligible and not ranked. There is no hold for review, no case-by-case clearance and no originality or instruction-matching check. The tool reports `ineligible` (exit 3) instead of `held-for-review`; `tools/leaderboard.py` accepts only `shape_check: "eligible"` (`cleared-after-review` is removed). The rules note that the evaluator download's `kit/README.md`, kept byte-identical, still describes the v1.0 check (0.19, "held for review") and is superseded by `PROBLEM.md` and `tools/shape_guard.py`. `tools/surface_guard.py` is described as a diagnostic that does not affect eligibility, in line with v1.0's statement that shape eligibility is the only model-range rule.
- Test tolerance: `tests/ranking.py` compares stored release noise with recomputed draws to 1e-12° instead of exact float equality, since the inverse normal CDF can differ in the last digit across platforms. The acceptance check in the kit is unchanged.
- Redraw wording: rules and docs now say every design gets the same ten ranking draws (seed and index), and that a velocity elevation outside the allowed range is redrawn, so realized perturbations can differ near the elevation limits. `kit/protocol.py` is unchanged; `kit/README.md` already notes the redraw and is unchanged.
- `COMMUNITY.md` lists the best known results from the Physics Commons maintainers' documented short optimization.

## v1.0

### Competition policy

- The competition is always open. There are no rounds, deadlines or commit–reveal submissions, and entries and rankings are open. Removed the remaining "preview", "closed" and "official entries await approval" wording from the README, rules, community page, issue form and site.
- Practice and ranking draws are separate. The five public draws from seed `openphysics-paper-airplane/preview-01` are the practice set (the seed name is unchanged). Rankings use the mean over 10 public draws from seed `openphysics-paper-airplane/ranking-v1`, shared by every design (`tools/ranking.py`). If any of the 10 flights lacks confirmed first contact, the entry is unranked.
- Ties: entries are tied when their scores differ by less than 0.05 m, or when the paired 95% t-interval of their differences over the 10 ranking draws contains zero (`python tools/ranking.py compare`). `tools/leaderboard.py` applies the 0.05 m rule.
- Shape eligibility: `tools/shape_guard.py` holds shapes that fall outside the range where the thin-wing model is valid. The check asks whether the simulator is valid for the shape, not whether the design looks like a plane. Held shapes are reviewed case by case and are not scored until a reviewer records `shape_check` (`eligible` or `cleared-after-review`) in `community-results.json`.
- All distances are called simulation scores, as opposed to measured throws.
- Python: any 3.12.x patch release (previously pinned to 3.12.14).

### Evaluator

- Added spanwise skin friction (Blasius and Prandtl–Schlichting flat plate) where two or more paper layers overlap, and blunt-edge pressure drag on the edges and ends of folded stacks using the real stack thickness (110 µm per layer, C_pair = 1.0). Both are a separate compiled force term (`stack_drag.py`).
- Single-sheet regions still get no spanwise skin friction, as in v0.1. This is a known omission. Applying the friction to single sheets made long-glide designs such as the V-Wing jump between flight modes (single draws from 50 to 108 m in a sensitivity sweep), so v1.0 keeps it to stacked regions. `kit/MODEL.md` gives the sweep.
- The finite-wing factors use a yawed-wing aspect ratio, which equals the v0.1 aspect ratio in chordwise flow and never exceeds it.
- Fixed coplanar overlapping layers being counted twice in the aerodynamic surface (37.25 mm² on one side in the 45° wingtip test). Triangles are now grouped into planes independently of normal orientation (`tests/coplanar_grouping.py`). `tools/surface_guard.py` stays as an independent cross-check.
- Added a flight-validity diagnostic (`kit/validity.py`). `result.json` reports `model_validity`: for each of the five flights, the fraction of flight time with body angle of attack above 20° (`high_alpha_fractions`), with spanwise-dominant flow beyond 60° sweep over more than half the planform (`spanwise_flow_fractions`), or either (`outside_validity_fractions`), plus their five-flight mean (`mean_outside_validity_fraction`). `validity.json` has the per-flight details. The diagnostic is reported for information only (`advisory`). It never holds, unranks or changes a score. Shape eligibility (`tools/shape_guard.py`) is the only hold mechanism. `tools/ranking.py` records the same fractions for the 10 ranking draws, also advisory only.
- `kit/MODEL.md` documents the force model, the v1.0 changes, their sources and the remaining limitations.
- Evaluator download: `docs/paper-airplanes-v1.0.zip`, SHA-256 `b1777a3a64bee1fb2524c79a3bcb10c7d940f6b770976596f3ddc492ab3cae8c` (deterministic; rebuild with `python tools/build_kit.py`). The v0.1 download stays available as an archive.

### Score changes

Reference scores were regenerated with the v1.0 evaluator. They are not comparable with v0.1 scores.

- Reference flights (9 designs, 15 settings, 75 flights), five-draw means from `docs/results.json`:

| Design | Speed (m/s) | Elevation / pitch | v0.1 mean (m) | v1.0 mean (m) | Change (m) |
|:---|---:|:---|---:|---:|---:|
| V-Wing | 40 | 25° / 25° | 59.00 | 56.09 | -2.91 |
| V-Wing | 40 | 35° / 35° | 56.53 | 62.00 | +5.47 |
| V-Wing | 40 | 60° / 55° | 16.37 | 19.49 | +3.12 |
| V-Wing | 5 | 0° / 4° | 8.48 | 8.09 | -0.39 |
| Basic Dart | 40 | 30° / 30° | 38.60 | 35.83 | -2.77 |
| Rapier +5° | 40 | 30° / 30° | 38.60 | 34.45 | -4.15 |
| Rapier | 40 | 30° / 30° | 30.46 | 26.63 | -3.83 |
| Rapier | 40 | 45° / 45° | 23.95 | 20.80 | -3.15 |
| The Buzz | 40 | 45° / 45° | 16.14 | 14.43 | -1.71 |
| The Buzz | 5 | 0° / 4° | 6.43 | 6.30 | -0.13 |
| The Raven | 40 | 30° / 30° | 6.91 | 6.99 | +0.08 |
| Bailey Arrow | 40 | 45° / 45° | 10.16 | 9.26 | -0.90 |
| Bailey Arrow | 30 | 45° / 45° | 7.83 | 7.12 | -0.71 |
| Wide dart | 10 | 15° / 20° | 9.36 | 8.77 | -0.59 |
| The Stable | 5 | 0° / 4° | 3.68 | 3.65 | -0.03 |

- V-Wing 40 m/s, 25°/25°: 59.00 m → 56.09 m (draws 42.5, 65.0, 51.9, 52.7 and 68.3 m). V-Wing 40 m/s, 35°/35°: 56.53 m → 62.00 m, so the 35° throw now leads the board. The V-Wing is a flat single-sheet wing and is very sensitive to small side forces near the low-speed apex of its climb. With spanwise skin friction on single sheets as well, its 25° mean was 103.9 m. In a sensitivity sweep, that single-sheet friction scaled by ×0.25, ×0.5, ×1 and ×2 gave 25° means of 67.1, 85.6, 103.9 and 99.2 m, against 56.1 m with friction on stacked regions only. Basic Dart moved only between 35.8 and 39.3 m. v1.0 therefore applies spanwise friction to stacked regions only (`kit/MODEL.md`).
- Other references change by a few metres, mostly downwards from the added edge drag and the friction on folded keels and other stacked layers (Basic Dart 38.60 → 35.83 m, Rapier +5° 38.60 → 34.45 m, Rapier 30.46 → 26.63 m).
- Top 10: V-Wing 35° moves to first (62.00 m) and V-Wing 25° to second (56.09 m). Basic Dart (35.83 m) is now third, ahead of Rapier +5° (34.45 m); in v0.1 the two were tied within 0.05 m. Places 5 to 10 keep their v0.1 order and designs.
- Stunts and medals: the earned medals are unchanged (Distance, Hang time and Gentle throw). Full roll best falls from 4 to 3 turns (Basic Dart 30°). Inverted flight best rises from 7.74 s to 8.45 s (Rapier 45°). Best counts fall for Thread three hoops (1/5 → 0/5), Low flight (1/5 → 0/5) and S-turns (3/5 → 2/5). Vertical loop and Horizontal orbit remain open.
- Community entries: none. `community-results.json` has no verified entries, so no community scores change.

### Site and documentation

- Updated `README.md`, `PROBLEM.md`, `COMMUNITY.md`, `CONTRIBUTING.md`, `kit/README.md`, the entry issue form, `docs/guide.html`, `docs/index.html` and the site script for v1.0. Rebuilt `docs/problem.md` and `docs/agent-brief.md`, and updated `kit/SHA256SUMS`.
- Added `tests/ranking.py`, `tests/shape_guard_cases.py` and `tests/shape_guard_designs.py`.
