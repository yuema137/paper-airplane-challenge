# Paper Airplanes v1.0 · aerodynamic model and limitations

This note describes what changed from v0.1 and why. v0.1 scores are not comparable with v1.0 scores.

## Force model in brief

The evaluator replays the folds, groups the paper triangles into planes and builds one aerodynamic surface per plane footprint. Overlapping layers on one plane count once for the aerodynamic surface and separately for mass. Each plane is cut into span strips. AeroSandbox `AeroBuildup` computes section lift, drag and moment for every strip from NeuralFoil polars of a symmetric 110 µm paper section. The section sees only the flow in its own chord–normal plane. The resulting force and moment function is compiled once per design (`compiled_function_sha256`) and used by a rigid-body RK45 integrator.

Relevant files, under `runtime/baseline/check_data/round2/`:

- `multisection-pilot/surfaces.py`: plane grouping (`planar_groups`, `plane_of`) and the chord/span axes of each plane.
- `multiwing-asb/.../integrated_air/flight_sources/section_angle.py`: the section-plane projection of the flow, and the v1.0 yawed-wing aspect ratio.
- `multiwing-asb/.../integrated_air/flight_sources/trim_v6.py`: near-coplanar blending of planes.
- `multiwing-asb/.../integrated_air/flight_sources/stack_drag.py`: the v1.0 spanwise friction on stacked regions and the stack-edge drag.
- `multiwing-asb/.../integrated_air/flight_adapter.py`: installs the three pieces in that order and sums the section function and the stack-drag function.

## Why v0.1 gave a folded stick almost no drag

A sheet folded in half three times along its long side gives a flat stick 26.25 mm × 297 mm with 8 coincident layers (0.88 mm). The plane-axis rule takes the 297 mm direction as the span and 26.25 mm as the chord, so the section model treats the stick as a wing of aspect ratio 11.3.

When the stick flies along its long axis, almost all of the flow is spanwise. The section model removes the spanwise component of the flow, so it sees nearly zero velocity and produces nearly zero force. At 40 m/s along the span, the v0.1 force function returns exactly 0 N. The thickness of the stack was also lost. Every section uses the thickness ratio of one 110 µm sheet, so the blunt 0.88 mm faces of the stack had no pressure drag.

v1.0 gives 0.061 N for the same state: 0.039 N of skin friction on the 0.0156 m² wetted area and 0.022 N on the two blunt 26.25 × 0.88 mm ends. The stick weighs 0.049 N.

## What v1.0 does and does not settle for the stick

With the v1.0 drag, the aligned stick decelerates from 40 m/s to about 15 m/s in 4 s, instead of keeping almost all of its speed. At the throw that maximised it in a short search (40 m/s, 10° elevation, 10° nose up), the five-flight mean falls from 412.4 m to 140.0 m. This is still above the 52–85 m aligned estimate from the Physics Commons review. A trace of the force function along the flight shows the cause. The stick flies with its long axis about 7° to the flow. The section model then sees a crossflow at a large section angle and gives a normal force close to the weight. Its size agrees with Allen–Perkins crossflow theory for a slender flat plate, about ½ ρ (V sin α)² C_Dc S with C_Dc ≈ 2. The remaining question is whether a real stick would stay aligned at that incidence. Its centre of mass and crossflow centre are both at mid-length, so it has no pitch stiffness and would probably tumble. The rigid section model cannot settle this. Every flight of this stick spends 100 % of its time outside the section model's range, and v1.0 reports this in the advisory `model_validity` fractions. The stick is held by the shape check (`tools/shape_guard.py`), not by this diagnostic. **Open:** a physical stability criterion for slender stacks is not part of v1.0.

## v1.0 changes

### 1. Spanwise skin friction where layers are stacked

Spanwise skin friction is applied only where two or more paper layers overlap (layer coverage ≥ 2, the stacked part of a fold). Single-sheet regions get none, as in v0.1. This is a known omission, explained below under *Why single sheets get no spanwise friction*.

For every skin element of the stacked part of a plane footprint, of area A with two wetted sides and air velocity w relative to the element, the chordwise and spanwise components are w_c and w_s. The added force is

    F = ½ ρ (2A) C_f(Re) |w_t| w_s ŝ,   |w_t| = √(w_c² + w_s²)

    C_f = max(1.328 / √Re, 0.074 / Re^0.2 − 1742 / Re),   Re = max(10³, (|w_c| L_c + |w_s| L_s) / ν)

These are the Blasius laminar plate and the Prandtl–Schlichting transitional plate with transition at Re = 5 × 10⁵ (Hoerner, *Fluid-Dynamic Drag*, 1965, chapter 2; Schlichting, *Boundary-Layer Theory*). L_c and L_s are the chordwise and spanwise extents of the whole connected footprint (including its single-sheet part), so the run length follows the flow direction. Only the spanwise component is added, because the section polar already contains the chordwise skin friction. For an 8-layer stick at 40 m/s with chordwise flow, v0.1 gives 0.0736 N and a two-sided Blasius plate gives 0.0754 N.

Elements are the intersections of the stacked footprint with a fixed 20 mm grid, so the force is distributed and gives the correct rotational damping.

### 2. Blunt-edge pressure drag with the real stack thickness

Each exposed edge face has height h = 110 µm per layer step. Superlevel sets of the layer count are used, so a k-layer boundary carries k faces, and the total height equals the real stack thickness. The face has length l and in-plane unit normal n̂. Its force is

    F = ½ ρ (C_pair / 2) h l |v_n| v_n n̂,   C_pair = 1.0

C_pair is the drag of a front face plus its base, referred to the frontal area h·l, for a long rectangular section parallel to the flow. Hoerner (1965, chapter 3, two-dimensional rectangular sections and blunt trailing edges) gives about 0.9–1.0 for length-to-thickness ratios above about 5. Each face carries half, so a front and rear face together give C_pair. The model is quadratic and symmetric in n̂, so it needs no upwind/downwind decision. **Uncertain:** at the low thickness Reynolds numbers of paper (Re_h ≈ 2 × 10³ at 40 m/s), the base drag could be lower. A plausible range is 0.6–1.2.

To avoid double counting with the single-sheet section, the first layer uses only the spanwise flow, v_n = (n̂·ŝ)(ŝ·w). It therefore covers the spanwise ends, which the section never sees. Layers 2…k use the full v_n = n̂·w. These are the extra thickness missing from the section. Edge segments on another plane's footprint, such as a crease into another panel or a keel junction, are not exposed and carry no edge drag.

### 3. Yawed-wing aspect ratio for the finite-wing factors

In `section_angle.py`, the lift-slope ratio `CL_over_Cl` and the induced drag CL²/(π AR e) now use

    AR_yawed = [(b cos ψ)² + (c′ sin ψ)²] / S,   c′ = min(MAC, b)

Here ψ is the angle between the in-plane flow and the chord. At ψ = 0, AR_yawed equals the v0.1 aspect ratio. It never exceeds the v0.1 value. In flow along the span, it tends to the slender-wing value. This represents the width of the planform seen normal to the flow (R. T. Jones, *Wing Theory*, 1990, on oblique and slender wings). **Uncertain:** the interpolation between the two limits is a modelling choice, not a fitted law.

### 4. Orientation-independent plane grouping

v0.1 chose each triangle's normal sign by its largest component. At exactly 45° roundoff could flip it, putting coplanar triangles in two plane groups and counting their footprint twice (37.25 mm² in a V-Wing wingtip test). v1.0 assigns a triangle to an existing plane when its normal is parallel or antiparallel within 1e-8 and its vertex lies on the plane within 1e-8 m. The same rule is used in the crease and blending modules. `tools/surface_guard.py` remains as a regression check. `tests/coplanar_grouping.py` reproduces the old split.

### 5. Model-validity diagnostic (advisory only)

`validity.py` reports, for each flight, the fraction of flight time in which either of these holds:

- the body angle of attack exceeds 20°, which is well past thin-plate stall at 8–15°;
- more than half of the planform sees in-plane flow swept more than 60° from the chord, which is the usual limit of simple-sweep strip theory.

`result.json` lists the fractions as `model_validity` and repeats the note in `advisory`. The diagnostic is reported for information only. It never holds, unranks or changes a score. Shape eligibility (`tools/shape_guard.py` in the community repository) is the only hold mechanism.

## Why single sheets get no spanwise friction

The first v1.0 candidate applied spanwise friction to every footprint, single sheets included. On the V-Wing, a flat single-sheet wing, that friction is a side force of a few per cent of the weight near the low-speed apex of the climb, where v0.1 had no wing side force at all. With it, the flight could leave the apex in one turn and glide straight instead of spiralling down. In steady symmetric flight the term changes forces by less than 0.1 %. The distance then depended on which of these flight modes a release fell into, not on a smooth trend.

A sensitivity sweep scaled the single-sheet friction while keeping all other v1.0 terms. Five-draw means for V-Wing 40 m/s, 25°/25°:

| Single-sheet spanwise friction | V-Wing 25° mean (m) |
|---|---:|
| ×0.25 | 67.1 |
| ×0.5 | 85.6 |
| ×1 | 103.9 |
| ×2 | 99.2 |
| none (stacked regions only, v1.0) | 56.1 |

Single draws ranged from 50 to 108 m across the sweep. Basic Dart moved only between 35.8 and 39.3 m. The response of the long glide is not monotonic in the friction and is dominated by a mode switch, so v1.0 keeps the v0.1 behaviour on single sheets and applies spanwise friction only where layers are stacked. **Open:** single-sheet spanwise friction is physically present. Adding it needs a lateral model that is trustworthy near the apex, which is outside v1.0.

## Effect on the reference designs

Most references change by a few metres, mostly downwards from the edge drag and the friction on folded keels and stacked layers (Basic Dart 38.60 → 35.83 m). The V-Wing at 40 m/s goes from 59.0 m to 56.1 m (25°) and from 56.5 m to 62.0 m (35°). `CHANGELOG.md` lists all 15 reference settings. **Uncertain:** the V-Wing's sensitivity to lateral dynamics at the apex is a property of this rigid model, not a measured behaviour.

## Limitations that remain

- Single-sheet regions have no spanwise skin friction (see above).
- The section polars come from NeuralFoil for an attached, symmetric 110 µm section. They are extrapolations at high angle of attack, and the model has no dynamic stall or tumbling (autorotation) physics.
- Stacked layers thicken the section only through the added edge drag. The NeuralFoil section still uses one sheet, so lift and moment changes due to thickness are not modelled.
- The edge-drag coefficient and the yawed aspect ratio are standard engineering estimates, not calibrated against paper experiments.
- Body-to-body interference, keel–wing junction flow and ground effect are not modelled.
- Scores are simulation scores. They are not predictions of measured throws.
