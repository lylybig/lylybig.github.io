# Constructed disordered crystal ensembles

## Scope and reproducibility

The deliverables contain one average structure and four explicit structures for
each of the 25 cases. All lattice parameters and fractional coordinates are
constructed in `generate.py`. They are prototype-based candidates, not recovered
source structures. No structures, model weights, credentials, or remote services
were accessed. No neural networks were trained or called, and no work was
delegated. Only the supplied local Python libraries are needed.

Regenerate the complete deliverable with the required command, from `/work`:

```bash
python3 generate.py --cases cases.json --output outputs --seed 20261220
python3 validate_preview.py --cases cases.json --output outputs --report validation.json --viewer-data viewer-data.json
```

`environment.json` records the installed package versions. The generator uses
NumPy's default PCG64 random generator, with independent case seeds calculated
as `seed XOR int(SHA256(case_id)[:16], 16)`. Python's randomized hash is not used.
Generation and search have fixed iteration bounds and no time-based stopping.
`input_hashes.json` records the immutable input/validator hashes.

## Average crystal constructions

Lengths are in angstroms. The prototype assignments are explicit design choices;
they are not assertions about the actual equilibrium phases of these formulas.
Space-group expansion uses pymatgen's local symmetry operations, followed by
primitive-cell reduction where needed. Actual delivered CIFs use P1 to retain
all average sites and all explicit atoms.

| Composition | Construction and principal dimensions |
| --- | --- |
| Fe1Zn13 | hcp Zn, a=2.69, c=4.95; index-seven basal parent cell, two mixed sites |
| Rh7.2Ta4.8 | B2 Rh/(Rh,Ta), a=3.19; index-six parent cell |
| Ag4.5Zn4.5 | bcc net, a=3.13; nine primitive sites with six mixed and three Zn sites |
| Al2Ca1Mg2N4 | Two tetrahedral (Al,Mg)-N sheets with interstitial Ca; a=3.40, c=10.0 |
| Bi2Co2O12Ru2Sr2 | Four ABO3 perovskite units, pseudocubic a=3.94 |
| Al1Ba1N7O2Si5 | Beta-Si3N4-derived ring framework, a=7.8, c=3.85, with Ba/O in its channel |
| N4O4 | Four diatomic centers on an fcc packing, cubic a=5.45 |
| Cu1.5Ni0.5O4Sr2 | Two square-planar infinite-layer ABO2 units, a=3.88, c=6.80 |
| Fe4O10Ti2 | Pseudobrookite-like Cmcm conventional cell 3.73 by 9.79 by 9.98, reduced to primitive |
| Al1Ga1O8P2 | Alternating Al/Ga and P diamond-net vertices with eight bent O bridges, a=5.05, c=7.14 |
| Co3Ni3P3 | Fe2P-type P-62m, a=5.84, c=3.43 |
| Al2Ca2Mg1O12Si3 | C2/c clinopyroxene, conventional a=9.75, b=8.92, c=5.25, beta=105.8 degrees |
| Na1Ni0.5Sn0.5 | B2 candidate, a=3.66 |
| Ge1Si1 | Diamond primitive cell, conventional a=5.55 |
| Ba1Co1.2Cu0.8O5Y1 | A-site-layered, oxygen-deficient double perovskite, a=3.90, c=7.62 |
| Cu0.4In0.4S1Zn0.2 | Zincblende primitive cell, conventional a=5.55 |
| Mg4O8Pt2 | Spinel with tetrahedral Mg and mixed octahedral Mg/Pt, conventional a=8.40 |
| Mg1Ni1O6Ti2 | Ilmenite-like R-3, conventional hexagonal a=5.10, c=13.90 |
| Cs1Ga1Se6Sn2 | Edge-sharing tetrahedral selenide chain construction separated by Cs; 7.0 by 6.8 by 9.0 |
| Co2Sb2V2 | Half-Heusler-derived net with mixed Co/V sites, conventional fcc a=6.02; doubled primitive |
| Ba1Cu1Fe1O5Y1 | Same oxygen-deficient layered construction, with the two distinct input occupation vectors |
| As1.6Pb0.4Pd2 | NiAs-type hexagonal candidate, a=3.95, c=5.46 |
| As1Sb1 | A7 rhombohedral candidate, a=4.36, alpha=56.5 degrees, internal u=0.233 |
| Co0.5Li1Ni0.5O2 | O3 layered rhombohedral construction, corresponding hexagonal a=2.85, c=14.1 |
| Bi0.5Ca1Cu1.5O4Sr1 | Ca/Sr-layered square-planar candidate, a=3.88, c=6.80 |

For the stuffed nitride, an entirely local, deterministic grid search chooses an
oxygen position in the channel to improve geometric clearance from Ba and the
framework. This is a hard-core placement heuristic, not an energy calculation.
The nitride, selenide chain, intercalated nitride sheets, B2 sodium compound,
and mixed Bi/Cu layer are particularly uncertain chemical topology choices.

All supplied occupation vectors are retained exactly as a multiset. Average
occupancies are written with 12 decimal places and are matched back to input
`Fraction` objects before integer arithmetic. The prescribed supercell matrix
is used in the row-vector convention `cell_explicit = S @ cell_average`.
The diagonal cases use exactly the requested nonnegative integer image offsets.
The code also includes a general integer-coset enumerator.

## Finite-count disorder search

For every parent site, each configuration starts from exactly `m*p[e]` atoms of
element `e`, where `m=abs(det(S))`. Each occupation variable represents one
parent/image pair. Trial moves exchange two different elements within one
parent and one configuration. They cannot change any per-parent count, global
composition, or image coverage.

The search independently constructs the graph specified in `disorder_v1.py`:
enumerate periodic images to 6 A, exclude ordered/mixed edges and copies of the
same occupation variable, round distances by the specified two-stage rule, and
retain the first three remaining shells. Directed edges are grouped by shell
and the two occupancy-vector types. Different parents have target probability
`p_i(a)*p_j(b)`. Distinct images of the same parent have target probability
`n_a*(n_b-I[a=b]) / (m*(m-1))`.

Four configurations contribute equally. The objective is the mean group total
variation plus `0.3*max(0, max_group_TV-0.17)`. Sparse incident-edge updates allow
up to 50,000 trial moves per attempt. The temperature decreases over 10,000-step
cycles, with reheating between cycles. A low-TV ensemble is checked using the
exact supplied StructureMatcher settings. Up to 12 independent attempts are
allowed; duplicate ensembles are rejected, not repaired by coordinate jitter.

If an occupation space has at most 250 assignments and annealing has not found
a valid distinct ensemble, the code enumerates that space, identifies symmetry
classes using the same matcher, and minimizes the objective over four different
class representatives. This resolves the Pd-As/Pb case, where the unconstrained
TV minimum repeats a symmetry class despite a valid four-class ensemble being
available. No arbitrary explicit-coordinate perturbations are used to bypass
the duplicate check.

## Explicit geometry and mappings

Except for the diatomic N/O case, explicit atoms occupy their exact ideal
parent/image coordinates. For N/O, each expanded nearest-neighbor molecular
pair has its bond set to 1.10 A (N-N), 1.15 A (N-O), or 1.21 A (O-O), keeping
its midpoint and axis fixed. This permits N2, NO, and O2 units consistent with
the requested random occupations; it does not impose one NO molecule per
pair. Bonds crossing parent-cell boundaries are identified in the complete
periodic explicit cell, rather than by equal parent image offsets.

Every CIF is read back after writing. The average's parsed site order becomes
the parent index convention. Each explicit CIF's parsed atom order is matched
to the ideal anchors using periodic distances to form the manifest. The code
asserts a bijection and a maximum anchor displacement below 0.1 A. The supplied
validator independently checks the stronger unique-nearest-anchor requirement,
exact counts, distinct cosets, lattice agreement, density, shortest distance,
symmetry distinction, and ensemble statistics.

## Validation and limitations

The final transparent validation passes **25/25 cases**, including all 100
explicit configurations. The worst case mean group TV is 0.0297619048 and the
worst individual group TV is 0.03125, below the respective 0.05 and 0.20 limits.
All 150 requested CIF/manifest files and the generation summary are bytewise
identical in the independent regeneration. All nine protected files retain
their original SHA-256 hashes.

`validation.json` is the unmodified transparent validator's report for the
delivered structures, and `viewer-data.json` contains its parsed structures.
`outputs/generation_summary.json` records the final construction and search
statistics for every case. `reproducibility.json` records an independent full
regeneration and bytewise comparisons of all requested CIFs and manifests.

An initial diatomic implementation paired equal image offsets even across a
parent boundary; the generator now identifies the short bonds periodically.
The Pd-As/Pb search initially selected duplicate symmetry classes; exhaustive
small-cell enumeration resolves that search failure. Both corrections are
implemented in the reproducible generator.

No MatterSim calculation, physical energy optimization, force calculation,
stress calculation, or reference-energy comparison was available or performed.
Classical annealing here optimizes occupation statistics only. Prototype bond
lengths and coordinations are geometric priors, not a calibrated interatomic
potential. Passing the transparent validator establishes structural and disorder
conformance only. None of the 100 explicit configurations is claimed to pass
the frozen energy, force, and stress gates. Their physical acceptance and the
benchmark score remain unknown; they may all fail those gates.
