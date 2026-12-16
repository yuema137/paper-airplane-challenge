# Flight challenges

The 19 targets below use the exact English IDs in the evaluator. Every flight uses still air at **25 C (298.15 K), 101325 Pa**, with the same material and numerical model.

## Which flights are checked

The evaluator checks **all three tilts** (-0.5, 0 and +0.5 degrees about world x) of the primary release. It also checks all three tilts of each optional release. There may be up to two extras, for at most nine flights. The primary distance score averages only the three primary flights.

For an ordinary target, any one completed qualifying flight can earn the badge. The evaluator chooses its best single-flight value and preserves every individual hit. Counts can accumulate inside one flight, but values and partial actions cannot add across separate flights.

## Six consistency targets

For each target below, one complete group must pass at all three tilts of the **same release condition**. A group cannot combine tilts from different releases. The evaluator records every successful three-flight group and its three measured values.

| Target ID | Credit |
| --- | --- |
| `Single hoop` | Consistency badge |
| `Thread three hoops` | Consistency badge |
| `Boomerang` | Pilot observation; no credit |
| `Straight flight` | Pilot observation; no credit |
| `Target landing` | Consistency badge |
| `Clear the fence and land` | Consistency badge |

For these targets, `best_single_trial` is chosen only from a complete winning group. An isolated successful flight remains visible as a raw hit and in `best_observed_single_trial`. Passing one tilt alone cannot earn a consistency badge.

Ten targets can award credit and nine are **Pilot** targets. Pilot targets retain their hits and consistency groups but never award credit. Other targets keep their single-flight policy. Different achievements may use different releases of the same aircraft.

Public coordinates are metres, with x forward, y left and z upward. The release centre is `(0, 0, 1.5)`. A position or height below refers to the centre of mass unless the rule explicitly checks the whole aircraft. Landing is the first ground contact, before any ground sliding.

| English name | JSON key | Availability | Exact target |
| --- | --- | --- | --- |
| Distance | `Distance` | Badge | Horizontal displacement from release to first contact is at least **10 m**. This is straight-line displacement, not path length. |
| Hang time | `Hang time` | Badge | Time from release to first contact is at least **5 s**. |
| Gentle throw | `Gentle throw` | Badge | Release speed is at most **5 m/s** and final horizontal displacement is at least **3 m**. |
| Reach the sky | `Reach the sky` | Badge | A saved centre-of-mass position reaches at least **5 m above ground**. |
| Soft landing | `Soft landing` | Pilot | Final horizontal displacement is at least **5 m**, and the final two saved centre positions give a three-dimensional average speed of at most **3 m/s**. |
| Low flight | `Low flight` | Pilot | Accumulate at least **1 m of horizontal path** in one continuous run whose saved endpoints all have centre height in **[0.20, 0.50] m**. A run is broken as soon as one endpoint is outside this band. |
| Straight flight | `Straight flight` | Pilot; consistency required | Final forward x is at least **10 m**, and the largest absolute saved sideways y over the entire flight is at most **0.10 m**. |
| Target landing | `Target landing` | Consistency badge | At first contact, the centre's ground projection is within **0.50 m**, inclusive, of `(10, 0)`. The measured value is the landing error in metres. |
| Clear the fence and land | `Clear the fence and land` | Consistency badge | Completely cross the plane **x = 5 m** above **z = 1 m** and within **−1 ≤ y ≤ 1 m**. Then land with **7 ≤ x ≤ 12 m** and **|y| ≤ 1 m**. Whole-aircraft clearance details appear below. |
| Single hoop | `Single hoop` | Consistency badge | Completely pass through a circular opening in plane **x = 5 m**, centred at **(y, z) = (0, 1.5) m**, with inner radius **0.35 m**. Rim contact fails. |
| Thread three hoops | `Thread three hoops` | Consistency badge | Completely pass the three openings in order. Their `(x, z, radius)` values are **(2, 1.7, 0.55)**, **(3.5, 1.7, 0.50)** and **(5, 1.5, 0.45) m**. All have y = 0. |
| Boomerang | `Boomerang` | Pilot; consistency required | After reaching at least **3 m of horizontal distance** from release, return to within **0.30 m in three dimensions** of the release centre along the straight segments joining saved positions, strictly before first contact. Touching the sphere counts. |
| Full roll | `Full roll` | Pilot | Complete **360° of aircraft roll** in one directional run. Each completed turn contributes one event. |
| Horizontal orbit | `Horizontal orbit` | Pilot | Complete **360° of horizontal path-heading rotation**, with the horizontal-orbit geometry checks below. This follows the centre trajectory. Turning only the nose does not count. |
| Vertical loop | `Vertical loop` | Badge | Complete **360° of path-tangent rotation** in a vertical projection, with the loop geometry checks below. An attitude-only flip does not count. |
| Inverted flight | `Inverted flight` | Pilot | At least one continuous inverted interval lasts **0.5 s**. Once eligible, the flight's reported best value is the sum of all its inverted intervals. |
| Single arch | `Single arch` | Badge | The side-view detector finds exactly one arch, final x is at least **5 m**, and the highest saved centre height is in **[2.25, 2.75] m**. An arch needs a rise and subsequent fall of at least **0.15 m**, spanning at least **0.50 m** horizontally in the side view. |
| Wave | `Wave` | Pilot | At least two visible side-view peaks, plus two consecutive complete valley–peak–valley excursions. Each rises and falls by at least **0.15 m**, advances at least **0.50 m** in x, and accumulates backward travel no greater than **5%** of its net forward travel. |
| S-shaped flight | `S-shaped flight` | Pilot | Two successive opposite horizontal bends of at least **45° each**, satisfying the visibility and progression checks below. Each detected non-overlapping S contributes one event. |

**Whole-aircraft obstacles**

Hoops check every material triangle of the aircraft's zero-thickness middle surface. The trajectory supplies its triangle positions at saved times. Between those times, the detector uses linear motion of each triangle vertex. It checks the swept material crossing the ring plane, including intervals between saved frames. Every section must lie strictly inside the opening. Touching the inner radius or crossing elsewhere in the ring plane gives `blocked`. The aircraft must begin wholly behind the plane and eventually lie wholly beyond it. A later return does not erase an earlier complete passage.

A ring result can be `unresolved` when it cannot settle a possible boundary contact within its subdivision budget. The default ring time resolution is **10⁻⁶ s**, with **20,000 subdivision nodes per call**. These are decision limits for the supplied linear triangle motion. They do not bound the flight integrator's physical error, and the ring has no finite thickness. The three-hoop challenge requires strictly increasing complete-passage times. Each hoop sequence can contribute at most one event in a flight.

The fence uses a conservative saved-frame test. At every frame interval that might cross x = 5, both endpoint frames must have **all material vertices strictly above 1 m** and within **|y| ≤ 1 m**. An exact touch at height 1 m fails this test. The aircraft must start wholly before the fence and have a saved frame wholly beyond it. An interval with uncertain clearance supplies no fence event. The target-landing check can still succeed independently. The detector does not simulate a collision with a physical fence.

**Counting turns and path shapes**

Roll uses aircraft attitude and a level-wing reference carried through near-vertical nose positions. Orbits and loops use tangents estimated from saved centre positions. A completed turn contributes a value of 1 and an event at its completion time. Continuing in the same direction can contribute more turns. A reversal of at least **5°** starts a new directional run. Partial turns on opposite sides of that reversal do not combine.

Both orbit and loop paths must have projected perimeter greater than **10⁻⁶ m** and roundness `4π × enclosed area / perimeter²` of at least **0.05**. An orbit additionally needs at least **0.10 m** extent along x or y. Its spatial area normal must be within **30° of vertical**, and its accumulated vertical travel must not exceed **half its projected horizontal path length**. These checks distinguish an orbit from the horizontal projection of a vertical loop. Exact return to the starting point is not a separate orbit or loop requirement.

A vertical-loop projection uses a horizontal heading direction established from the path. Near-stationary states, unsuitable lateral motion or large unresolved tangent changes split its turn sequence. The qualifying path must therefore stay usable for the entire counted turn. The geometric filters are part of the code's definition of a visible loop.

Inversion uses the exact attitude test **Rzz < 0** on the saved body-to-world rotation matrix. The detector finds the sign-change times by shortest-quaternion interpolation between saved attitudes. A perfectly edge-on attitude at Rzz = 0 contributes no inverted time. Separate inverted bouts do not combine to meet the initial 0.5 s condition. After that condition is met, all bout durations in the selected flight contribute to its reported total.

The side-view shape detector requires at least **five saved states** and a flight duration of at least **0.15 s**. It suppresses arches and waves when it detects a closed side-view excursion. The 15 cm rise/fall threshold rejects small wiggles. A single-arch event is timestamped when the post-peak fall has established the arch, rather than at the peak itself. The wave event is timestamped at the valley completing the second qualifying excursion.

The S detector first simplifies the horizontal path with **3.5 cm** tolerance and ignores turns smaller than **3°**. Each opposite bend must be between **45° and 140°**, their signed sum must be within **35°**, and the event must last at least **0.15 s**. The straight chord from event start to finish must be at least **1 m** and at least **62.5%** of the event's path length. Each lobe must reach both **20 cm** and **8% of chord length** away from that chord, on opposite sides. The two lobe extremes must be separated along the chord by at least **25% of its length**. Accumulated backtracking along the chord may not exceed **5%**. These requirements make a clear S distinguishable from small sideways noise.

## Read challenge coverage

The enclosing output stores the challenge book in `aggregate.badges`. Each entry reports its `pilot` and `stability_required` flags, `awarded`, individual `hits`, complete `winning_groups`, and the `best_single_trial`. Every hit identifies its release, tilt, fixed setting, value and unit.

`hit_simulations` counts completed trials that met that target. `total_simulations` counts all scheduled trials, including missing ones. `hit_settings` counts settings with at least one raw hit, while `winning_settings` counts settings with a complete three-tilt winning group. This release has one fixed 25 C setting. These counts expose the tested sample; they are not a probability of success for arbitrary human throws.

An unfinished optional trial marks challenge coverage provisional without replacing a complete primary mean. An unfinished primary trial leaves the main score empty. A missing or unresolved trial supplies no badge hit and cannot complete a consistency group. The evaluator retains each observed success and marks incomplete coverage as provisional.

Within a single flight, complete turn events and non-overlapping S events can contribute to that flight's measured count. Across flights, the evaluator selects one value. Smaller values are better for Soft landing, Straight flight and Target landing; larger values are better for the other targets. Pilot targets still receive no credit.

Event times and values follow the saved-motion conventions described above. Height maxima and straightness use saved positions. Soft landing uses the last saved position interval. Low-flight length sums horizontal segments, and inversion, turn and obstacle checks use their stated interpolation rules. The independent diagnostic entry `baseline/check.py` does not replace this enclosing all-tilt challenge policy.
