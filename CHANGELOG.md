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

- Added stack-thickness drag on the edges and ends of thick folded stacks.
- Fixed coplanar overlapping layers being counted twice in the aerodynamic surface (37.25 mm² on one side in the 45° wingtip test). `tools/surface_guard.py` stays as an independent cross-check.
- Added a flight-validity diagnostic: <<TBD>> (output name and fields).
- Evaluator download and kit SHA-256: <<TBD>>.

### Score changes

Reference scores were regenerated with the v1.0 evaluator. They are not comparable with v0.1 scores.

- Reference flights (9 designs, 15 settings, 75 flights): <<TBD>> (old and new means for each setting).
- V-Wing 40 m/s, 25°/25°: 59.00 m → <<TBD>>. V-Wing 40 m/s, 35°/35°: 56.53 m → <<TBD>>.
- Changes in Top 10 order and stunt or medal results: <<TBD>>.
- Community entries: <<TBD>> (replayed under v1.0, with the v0.1 results recorded separately).

### Site and documentation

- Updated `README.md`, `PROBLEM.md`, `COMMUNITY.md`, `CONTRIBUTING.md`, `kit/README.md`, the entry issue form, `docs/guide.html`, `docs/index.html` and the site script for v1.0. Rebuilt `docs/problem.md` and `docs/agent-brief.md`, and updated `kit/SHA256SUMS`.
- Added `tests/ranking.py`, `tests/shape_guard_cases.py` and `tests/shape_guard_designs.py`.
