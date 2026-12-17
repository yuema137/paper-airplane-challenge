# Share what you tried

[Open an issue](https://github.com/yuema137/paper-airplane-challenge/issues/new/choose) and choose the closest topic. You can write in English or Chinese. Reports, sketches and measurements are welcome without code. Search existing issues first so comparisons stay together.

- **Aircraft designs.** Give the paper size, fold steps, cuts and settings. Label each version so someone else can make it. Credit the starting design. If the instructions are incomplete, tell us which step you are still working on.
- **Real flights.** Share individual distances, including short flights. Say how you measured them and what you could not measure. Keep physical measurements separate from simulation results. Use a clear, safe space.
- **Bugs.** Include the smallest example that shows the problem. Remove personal information, credentials and private file paths. Report sensitive security concerns privately to the maintainer.
- **Stunts.** Describe what a spectator should see and how to tell a near miss from a success.
- **Physics.** Link the measurement or paper behind your idea. A simple test that could contradict the model is especially useful.

Issues are public. Only post material you have permission to share. Link to other people's instructions rather than copying them. Only the [competition form](https://github.com/yuema137/paper-airplane-challenge/issues/new?template=00-enter.yml) enters the community challenge. Reviewers verify permission and rerun eligible designs before publishing results. [Standings and transfer policy](COMMUNITY.md).

## Code changes

Start from the [setup guide](kit/README.md). Run the checks from the repository root with the kit environment active.

```sh
python -B tests/preview.py
python -B tests/reject.py
```

Describe what changed and include before and after results. For physics changes, identify the affected model version and keep the existing v0.1 reference data reproducible. Never silently mix scores from different rule sets. See [project licensing](docs/LICENSING.md).
