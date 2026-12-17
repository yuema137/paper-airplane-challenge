[![Paper Airplane Challenge — an orange paper dart loops over green hills](assets/paper-airplane-challenge.png)](https://yuema137.github.io/paper-airplane-challenge/)

Remember racing paper airplanes as a kid? Fold one sheet of A4, pick a throw and see where it lands. Try the same design on screen and in your living room or gym.

**[Play with the flight viewer](https://yuema137.github.io/paper-airplane-challenge/) · [Fold a plane](https://yuema137.github.io/paper-airplane-challenge/folds.html) · [Share an experiment or idea](https://github.com/yuema137/paper-airplane-challenge/issues/new/choose)**

**[Enter the GitHub community competition](https://github.com/yuema137/paper-airplane-challenge/issues/new?template=00-enter.yml) · [Community standings](COMMUNITY.md)**

Share a numbered design with complete folds and a throw. We independently replay every eligible entry before ranking it. You can also opt in to a future transfer for OpenPhysics review. The [Physics Commons proposal](https://github.com/OpenRSI-Foundation/physics-commons/issues/1919) is separate. Official intake and rankings await organizer approval.

## Try a flight

1. Choose a plane on the reference board. Select any of its five throws to replay it.
2. Open the full viewer and choose **Compare flights** to see up to four flights together.
3. Try the [illustrated folds](docs/folds.html) with real paper. Tell us what you observed, even if the plane dives straight into the floor.

The reference flights all landed in under 14 seconds with the earlier 45-second limit. The current evaluator allows 100 seconds. V-Wing at 25° and The Stable were run again at the new limit. All ten distances matched. Original replay hashes are preserved.

The v0.1 examples cover **9 designs, 15 launch settings and 75 simulated flights**. V-Wing averaged **59.00 m** with a 40 m/s release and both angles set to 25°. At 35° it averaged **56.53 m**. These are simulation results. The speed cap is a simulation limit, not a suggested throwing speed.

## Run your own design

[Read the problem](PROBLEM.md) · [Download the evaluator](docs/paper-airplanes-v0.1.zip) · [Installation and commands](kit/README.md) · [Reference inputs](docs/inputs) · [Results](docs/results.json)

The evaluator reconstructs the folds and cuts. It flies the rigid shape five times in still air at 25 °C. Roll, nose angle and throw angle vary with standard deviations of 3°, 3° and 1°. Speed stays fixed. Each flight must reach confirmed ground contact within 100 simulated seconds. An incomplete set gets no score.

Distance is the five-flight average. Ordinary achievements use a single qualifying flight. Stability achievements require five successes out of five. See [Flight lab](https://yuema137.github.io/paper-airplane-challenge/#lab) for the calibration comparison and known model limitations.

## Join the community

We welcome new designs, real flight measurements, bug reports, stunt ideas and physics improvements. [Choose a topic](https://github.com/yuema137/paper-airplane-challenge/issues/new/choose) or read [how to contribute](CONTRIBUTING.md). A sketch or a small observation is enough to start.

[Sources](docs/SOURCES.md) · [Licences](docs/LICENSING.md) · [Previous three-release preview](https://github.com/yuema137/paper-airplane-challenge/tree/10ae107913ea04446620f699e0e0d96ce52953af)
