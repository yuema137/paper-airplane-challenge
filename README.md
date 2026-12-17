[![Paper Airplane Challenge — an orange paper dart loops over green hills](assets/paper-airplane-challenge.png)](https://yuema137.github.io/paper-airplane-challenge/)

Remember racing paper airplanes as a kid? Fold one sheet of A4, pick a throw and see where it lands. Try the same design on screen and in your living room or gym.

**[Enter your plane](https://github.com/yuema137/paper-airplane-challenge/issues/new?template=00-enter.yml) · [Watch flights](https://yuema137.github.io/paper-airplane-challenge/) · [Learn the folds](https://yuema137.github.io/paper-airplane-challenge/folds.html) · [Share feedback](https://github.com/yuema137/paper-airplane-challenge/issues/new/choose)**

## Top 10

Each row is one design and throw setting. We rank by the mean of all five flights. Verified community entries compete alongside the reference flights.

<!-- top-ten:start -->
| Rank | Aircraft | Five-throw mean | Speed · Throw / nose | Credit | Flight |
|:---:|:---|---:|:---|:---|:---|
| 🥇 | [<img src="docs/covers/v.svg" width="44" alt="">](https://yuema137.github.io/paper-airplane-challenge/folds.html#v) [V-Wing](docs/inputs/v-25.json) | **58.9993 m** | 40 m/s · 25° / 25° | Reference | [Replay](https://yuema137.github.io/paper-airplane-challenge/flight.html?run=v-25&trial=0) |
| 🥈 | [<img src="docs/covers/v.svg" width="44" alt="">](https://yuema137.github.io/paper-airplane-challenge/folds.html#v) [V-Wing](docs/inputs/v-35.json) | **56.5302 m** | 40 m/s · 35° / 35° | Reference | [Replay](https://yuema137.github.io/paper-airplane-challenge/flight.html?run=v-35&trial=0) |
| 🥉 | [<img src="docs/covers/raised.svg" width="44" alt="">](https://yuema137.github.io/paper-airplane-challenge/folds.html#raised) [Rapier +5°](docs/inputs/rapier-5deg.json) | **38.6012 m** | 40 m/s · 30° / 30° | Reference | [Replay](https://yuema137.github.io/paper-airplane-challenge/flight.html?run=rapier-5deg&trial=0) |
| 4 | [<img src="docs/covers/basic.svg" width="44" alt="">](https://yuema137.github.io/paper-airplane-challenge/folds.html#basic) [Basic Dart](docs/inputs/basic-30.json) | **38.5976 m** | 40 m/s · 30° / 30° | Reference | [Replay](https://yuema137.github.io/paper-airplane-challenge/flight.html?run=basic-30&trial=0) |
| 5 | [<img src="docs/covers/rapier.svg" width="44" alt="">](https://yuema137.github.io/paper-airplane-challenge/folds.html#rapier) [Rapier](docs/inputs/rapier-30.json) | **30.4649 m** | 40 m/s · 30° / 30° | Reference | [Replay](https://yuema137.github.io/paper-airplane-challenge/flight.html?run=rapier-30&trial=0) |
| 6 | [<img src="docs/covers/rapier.svg" width="44" alt="">](https://yuema137.github.io/paper-airplane-challenge/folds.html#rapier) [Rapier](docs/inputs/rapier-v40-e45-p45.json) | **23.9510 m** | 40 m/s · 45° / 45° | Reference | [Replay](https://yuema137.github.io/paper-airplane-challenge/flight.html?run=rapier-v40-e45-p45&trial=0) |
| 7 | [<img src="docs/covers/v.svg" width="44" alt="">](https://yuema137.github.io/paper-airplane-challenge/folds.html#v) [V-Wing](docs/inputs/v-wing-fast40.json) | **16.3731 m** | 40 m/s · 60° / 55° | Reference | [Replay](https://yuema137.github.io/paper-airplane-challenge/flight.html?run=v-wing-fast40&trial=0) |
| 8 | [<img src="docs/covers/buzz.svg" width="44" alt="">](https://yuema137.github.io/paper-airplane-challenge/folds.html#buzz) [The Buzz](docs/inputs/3-v40-e45-p45.json) | **16.1395 m** | 40 m/s · 45° / 45° | Reference | [Replay](https://yuema137.github.io/paper-airplane-challenge/flight.html?run=3-v40-e45-p45&trial=0) |
| 9 | [<img src="docs/covers/arrow.svg" width="44" alt="">](https://yuema137.github.io/paper-airplane-challenge/folds.html#arrow) [Bailey Arrow](docs/inputs/bailey-arrow-v40-e45-p45.json) | **10.1648 m** | 40 m/s · 45° / 45° | Reference | [Replay](https://yuema137.github.io/paper-airplane-challenge/flight.html?run=bailey-arrow-v40-e45-p45&trial=0) |
| 10 | [<img src="docs/covers/wide.svg" width="44" alt="">](https://yuema137.github.io/paper-airplane-challenge/folds.html#wide) [Wide Dart](docs/inputs/wide-dart-10.json) | **9.3570 m** | 10 m/s · 15° / 20° | Reference | [Replay](https://yuema137.github.io/paper-airplane-challenge/flight.html?run=wide-dart-10&trial=0) |
<!-- top-ten:end -->

[Competition rules](PROBLEM.md) · [Community entries and review](COMMUNITY.md) · [All reference flights](https://yuema137.github.io/paper-airplane-challenge/preview.html)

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
