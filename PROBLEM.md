# Paper Airplane Challenge

Remember folding a paper airplane as a kid and racing your friends to see whose plane would fly the farthest? Maybe you sharpened the nose, bent the wings up a little, or changed the way you threw it. Here you can try all three, starting with one sheet of A4 paper. Choose both the folds and the throw. The objective is to maximize the mean horizontal displacement over three specified releases in the fixed, rigid-aircraft simulation supplied with this problem. A solution must show how to make the aircraft and reproduce the flights.

Start with a single 210 × 297 mm sheet of paper with an areal mass of 80 g/m² and thickness of 110 μm. The uncut sheet weighs 4.9896 g. You may fold it along straight creases and trim it with scissors. Each cut passes through all layers along a plane and discards one side. Keep a single connected piece of the original paper. No glue, tape, ballast or reattachment is allowed. A folded layer contributes to the mass and inertia even when it is hidden inside the nose.

Release the centre of mass 1.5 m above level ground with zero initial spin. Choose a speed greater than zero and at most 40 m/s. This is the chosen benchmark ceiling, not a claim that every person can throw at that speed. Choose a velocity elevation between −90° and +90° and independently choose the aircraft's orientation. For example, you can throw upwards at 15° with the nose pointing 20° above horizontal. The air is still at 25°C and 101,325 Pa. The aircraft has no propulsion.

Use a fixed horizontal x axis and a vertical z axis pointing upwards, with y pointing left. For elevation θ and speed v the initial velocity is (v cos θ, 0, v sin θ). For each run the verifier rotates the submitted body orientation around the fixed world x axis by −0.5°, 0° or +0.5°. It leaves the velocity unchanged. Each run ends when any part of the aircraft first touches the ground. If the horizontal displacement of the centre of mass in run i is (Δxᵢ, Δyᵢ), the score in metres is

$$D=\frac{1}{3}\sum_{i=1}^3\sqrt{(\Delta x_i)^2+(\Delta y_i)^2}.$$

To improve the reference, submit a reproducible design and throw whose unrounded mean exceeds the unrounded Basic Dart reference in the same verifier. A claim of global optimality would also require an upper bound covering every admissible design and release. A plane that circles back to its starting point scores close to zero even if it travelled a long way. The three releases test sensitivity to one small tilt. They do not model the full variability of human throws.

### Best known result

The Basic Dart leads these fourteen entries with **53.5535 m**. Can you beat its mean? The optimum is unknown.

| Aircraft | Speed | Throw / nose | −0.5° | 0° | +0.5° | Mean |
|---|---:|---:|---:|---:|---:|---:|
| Basic Dart | 40 m/s | 30° / 30° | 51.0143 m | 58.6317 m | 51.0144 m | 53.5535 m |
| V-Wing | 40 m/s | 35° / 35° | 50.8856 m | 50.8863 m | 50.8856 m | 50.8858 m |
| Rapier +5° | 40 m/s | 30° / 30° | 42.5333 m | 55.3354 m | 42.2607 m | 46.7098 m |
| Rapier | 40 m/s | 30° / 30° | 37.4641 m | 49.0335 m | 36.2989 m | 40.9322 m |
| V-Wing | 40 m/s | 60° / 55° | 36.5168 m | 36.5239 m | 36.5168 m | 36.5192 m |
| Rapier | 40 m/s | 45° / 45° | 27.8616 m | 36.9667 m | 28.0069 m | 30.9451 m |
| The Buzz | 40 m/s | 45° / 45° | 15.2896 m | 31.0676 m | 15.2896 m | 20.5489 m |
| The Raven | 40 m/s | 30° / 30° | 6.6547 m | 37.3980 m | 6.6503 m | 16.9010 m |
| Bailey Arrow | 40 m/s | 45° / 45° | 19.5464 m | 7.8447 m | 19.7091 m | 15.7001 m |
| Wide dart | 10 m/s | 15° / 20° | 13.5273 m | 16.8208 m | 13.5273 m | 14.6251 m |
| Bailey Arrow | 30 m/s | 45° / 45° | 13.0279 m | 8.8846 m | 13.0279 m | 11.6468 m |
| The Buzz | 5 m/s | 0° / 4° | 7.7387 m | 7.8936 m | 7.7387 m | 7.7904 m |
| V-Wing | 5 m/s | 0° / 4° | 5.2768 m | 5.2770 m | 5.2768 m | 5.2768 m |
| The Stable | 5 m/s | 0° / 4° | 3.8834 m | 6.8118 m | 3.8834 m | 4.8595 m |

### What has been tried

The three V-Wing runs use identical folds. The three gentle throws instead hold release conditions fixed while changing the design. These comparisons separate two ways to improve a result. In an earlier screening model, Rapier reached 97.88 m on one throw. Replaying the same folds and launch with the current aerodynamics gives 49.03 m without tilt and 40.93 m across the three releases. Only the latter counts. Changing one crease can also change which layers a later cut reaches. The fold choices and release angles vary together, so these tests leave many possible improvements open.

Ng and colleagues measured aerodynamic forces on a paper-aircraft model. Obayashi and colleagues linked fold settings to flight outcomes with robotic experiments. Their results motivate the design question. The rules and numerical comparison here are new.

### Why it matters

One fold can change both the lifting surface and the balance point. Cutting paper from the tail can reduce drag but also change how fast the nose turns. A successful design must keep these effects working together as it loses speed. A repeatable comparison makes it possible to test which changes actually help under the same conditions.

### How an answer can be checked

The [25°C replay kit](docs/paper-airplanes-8c9de42da519.zip) includes the problem, an editable folding recipe, the input schema, fourteen example submissions and the verifier. The ZIP has SHA-256 `8c9de42da519a6783a73b4854da99001770d624a9545f96750a649f384f06e1f`. Use Python 3.12.14 in an isolated environment. From the unpacked folder run

```sh
python -m pip install -r baseline/files/requirements.txt
python -I baseline/smoke.py
python -I ensemble/run_ensemble.py baseline/files/examples/basic-30 --kit baseline --output results
```

Submit a directory containing `design.json`. Include the ordered operations, a triangulated map from the original sheet to the folded aircraft and the nominal release. The verifier replays the instructions, checks the map, derives mass properties and computes all three primary flights. See `README.md` for instructions to generate a new submission. Scores supplied by entrants have no role.

A stunt needs one successful flight. A consistency challenge needs **all three tilts of the same throw**. Three hits split between throws do not qualify. The consistency list is Single hoop, Thread three hoops, Target landing, Clear the fence and land, Straight flight and Boomerang. The last two are experimental. See the bundled challenge catalogue for thresholds. Ten challenges award badges. Nine remain experimental.

You may nominate two additional throws of the same aircraft in extra.json. Each adds three flights. Only the main throw counts toward distance. Different badges may use different throws. Repeated tricks count within one flight only. Each badge reports the number and identities of successful flights and any qualifying groups. If an optional run is incomplete, the badge report remains provisional.

The numerical task fixes the shape in flight and uses the bundled aerodynamic approximation and time integrator. The checker tests for paper crossing at intervals of at most 15° and probes additional poses around potential geometric transitions. Crossings between sampled poses and the physical stacking of thick layers can escape this check. Invalid inputs, unsupported geometries and incomplete runs earn no score. The top-level CLI can report unresolved for all three. Inspect the planning and flight receipts for the reason. A solver timeout gives no information about how far the aircraft could fly.

The scores compare designs in the supplied simulation. A static replay with the packaged aerodynamic model used a dart with a 160 mm span at a length-based Reynolds number of 91,000. Its lift coefficients were about 26–51% lower than six points read from Figure 8 of Ng et al. The experiment used a scaled aluminium model. We used an approximate reconstruction and the published full-size reference area of 0.023 m². These differences do not bound flight-distance error.

One model choice changed whether a simulated aircraft returned to its launch point. With the same folded Suzanne shape and release, the aerodynamic library used effective spans of 19.73 cm for a connected full wing and 19.27 cm for a mirrored half wing. Only the latter returned within 30 cm of release. Applying the same effective-span and area correction in a separate full-wing test also restored the return. The competition uses the fixed full-wing convention. Real flights would help distinguish the two approximations.

Folds stay fixed during flight. Crease stiffness, interacting layers and unsteady aerodynamics remain sources of uncertainty. A real flight record under different construction and throwing rules cannot establish a score here.

### Sources

- Ng, Kng, Pey and Schlüter, “On the Aerodynamics of Paper Airplanes,” AIAA 2009-3958. Flight tests, flow visualization and water-tunnel force measurements provide experimental comparisons. [DOI](https://doi.org/10.2514/6.2009-3958) · [Inspected full text](https://lactea.ufpr.br/wp-content/uploads/2018/08/On_the_Aerodynamics_of_Paper_Airplanes.pdf).
- Obayashi, Junge, Ilić and Hughes, “Robotic automation and unsupervised cluster assisted modelling for solving the forward and reverse design problem of paper airplanes,” Scientific Reports 13, 4212 (2023). Related design and trajectory-data work. [DOI](https://doi.org/10.1038/s41598-023-31395-0).
- John Collins, “World’s Best Paper Airplane,” published folding and adjustment instructions for Suzanne. [Author's tutorial](https://makezine.com/projects/worlds-best-paper-airplane/).
- Guinness World Records, official report of Research's 98.43 m flight. [Official report](https://www.guinnessworldrecords.cn/news/2026/1/farthest-flight-by-a-paper-aircraft).
- The Paper, original reporting on Liu Liwen and the Research team, including the reported 132 km/h throwing speed and its context. [Interview](https://m.thepaper.cn/newsDetail_forward_32475408).
- Guo and Sun, “Uncontrolled tailless gliding: Paper aeroplanes geometry, aerodynamics and flight duration analysis,” ICAS 2026. Geometry and steady-glide comparisons for seven paper aircraft. Its assumed 15 m steady-glide calculation is not a direct prediction of a complete launch from 1.5 m. [Conference paper](https://www.icas.org/icas_archive/icas2026/data/papers/icas2026_0392_paper.pdf).

- Fold ’N Fly instructions for [Basic Dart](https://www.foldnfly.com/1.html), [The Buzz](https://www.foldnfly.com/3.html), [V-Wing](https://www.foldnfly.com/39.html) and [The Stable](https://www.foldnfly.com/2.html). The kit documents the dimensions used in the adaptations.
