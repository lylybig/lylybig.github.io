# Construction and scope

`generate.py` constructs every one of the 25 cases in `cases.json`: 25 average
CIFs, 100 explicit CIFs, and 25 mapping manifests. All coordinates and lattice
parameters originate in the code. No external material structures, neural
networks, model calls, credentials, delegated work, or energy oracle are used.
The input and validator/metric files are read without modification.

The cells are crystallographic hypotheses chosen from stoichiometry and local
coordination priors. They are not reconstructions of private reference phases.
Most are standard prototype constructions generated from space-group operations;
the As-chalcogen stacking, vacancy fluorite derivative and sulfate packing are
constructed explicitly. Every average site is fully occupied in total. Disorder
is substitutional, without partial vacancies or composition averaging between
configurations.

## Reproduction

Run from `/work`, with the supplied Python environment:

```sh
python3 generate.py --cases cases.json --output outputs --seed 20261220
python3 validate_preview.py --cases cases.json --output outputs --report validation.json --viewer-data viewer-data.json
```

The generator runs the same immutable validator internally after writing all
files, saves `outputs/generation_validation.json`, and exits unsuccessfully if
any case fails. The separate command produces the requested standalone report
and viewer data. `outputs/generation_summary.json` records library versions and
SHA-256 hashes of the generator and case input. Per-case manifests contain hashes
of their five CIF files. Neither wall-clock time nor output directory is embedded
in the generated artifacts. Each case uses an independent NumPy RNG seed derived
from the first eight bytes, little endian, of SHA-256 of
`<global seed>:<case_id>`. The sulfate packing uses a fixed construction seed,
23017, independently of the occupation seed.

`reproducibility.json` records the byte comparison of an independent regeneration.
`validation_summary.csv` provides one row per final case. The complete reports
remain authoritative; the summary does not replace their individual checks.

## Lattice and coordinate construction

Distances below are in angstrom. Cubic parameters refer to the conventional
prototype cell, which is reduced to the required primitive site count before the
input supercell is applied. Every CIF is written explicitly in P1; the prototype
symmetry is a construction tool, not an enforced symmetry of an occupation.
`generate.py:prototype` contains every numerical coordinate and role assignment.

| Case | Construction and chosen lattice parameters |
| --- | --- |
| dg-7a0deed2a916 | Ilmenite-derived ABO3; hexagonal parent a=5.18, c=14.05; primitive 10 sites |
| dg-a21b6cbfd482 | Diamond-type primitive cell; conventional cubic a=6.46; both sites Hg/Te mixed |
| dg-10a4a1127024 | Cs-stuffed pyrochlore B2F6; a=10.35, anion x=0.320; primitive 18 sites |
| dg-110a5907032f | Cubic fluoride perovskite; a=4.02 |
| dg-1463c3a1b1e1 | Spinel; a=8.58; four 3/5 Mn sites octahedral, two 4/5 Mn sites tetrahedral |
| dg-1a9d895a7769 | Cs-stuffed pyrochlore with both anion and cation disorder; a=10.55, x=0.320 |
| dg-1dae0aed0323 | Two X-As-X-As-X slabs plus one X-As-X slab; hexagonal a=4.08, c=23.40 |
| dg-248816afabec | Buckled CaSi2-derived layers; hexagonal a=4.10, c=5.20, buckling z=0.38/0.62 |
| dg-6e909f481a1b | Cubic SrNb(O,N)3 perovskite; a=4.06 |
| dg-7f9186321f4f | Two stacked fluoride perovskite units; tetragonal a=4.08, c=8.16 |
| dg-b3dbf8da8df9 | Hcp Pt/Re alloy; a=2.77, c=4.48 |
| dg-12a6450a1de4 | Wurtzite nitride; basal determinant-three cell of a=3.13, c=5.08, u=0.382 |
| dg-132bc149b23d | Spinel; a=8.37; Fe/Li tetrahedral, Fe/Zn octahedral |
| dg-1aeee09b68dd | Inverse-spinel placement; a=8.30; ordered Ga tetrahedral, Cu/Ga octahedral |
| dg-1c33b431425b | Scheelite-derived double molybdate; tetragonal parent a=5.40, c=12.10 |
| dg-259ff66c565b | Four-sublattice Heusler-derived primitive cell; conventional a=6.72 |
| dg-265860343303 | Fluorite primitive 2x2x2 derivative; conventional fluorite a=5.18; one cation and four anions removed |
| dg-7512a07d5476 | Zinc-blende; conventional cubic a=6.12; tetrahedral Cu/In/Zn cation disorder |
| dg-8ceb105d29a1 | CuO2 square planes separated by Ba and halide layers; a=3.98, c=8.50 |
| dg-c679d6499b6f | Diamond-type primitive cell; conventional cubic a=6.48; both sites In/Sb mixed |
| dg-15718311929c | Constructed sulfate packing; hexagonal a=6.20, c=8.20; regular SO4 bonds 1.48 |
| dg-168ac374b270 | K2PtCl6-type isolated MoX6 octahedra; conventional a=10.25, ligand x=0.235 |
| dg-1da82e4b3cbf | Spinel; a=8.44; ordered Mg tetrahedral, Mg/Ti octahedral |
| dg-26e4c83f2848 | Two buckled CaSi2-derived layers; a=4.10, c=10.40 |
| dg-278c7951f1ec | Hcp Mo/Pd/Rh alloy; a=2.75, c=4.45 |

The spinel and pyrochlore constructions use explicit Fd-3m origin choice 2, and
the scheelite construction uses I41/a origin choice 2. Orbit multiplicities are
checked. Occupancy-vector roles are assigned independently of input ordering;
the complete anonymous multiset is checked before writing.

The As-Te-I construction consists of thirteen ABC-registered triangular layers.
Within each slab, consecutive planes are 1.35 apart. The three slab boundaries
have gaps 3.20, 3.20 and 3.50. Four surface chalcogen layers carry the I/Te vectors;
the remaining four chalcogen layers are Te. This constructed layered hypothesis
avoids the short heavy-atom contacts found in an earlier ring-network trial.
It is not established as an equilibrium phase.

The sulfate has two explicitly regular SO4 tetrahedra. Only the four alkali
coordinates undergo classical geometric packing: eight deterministic BFGS starts
minimize squared short-contact penalties and a weak six-neighbor distance
preference. The exact objective, target distances, weights, seed and iteration
limit are in `pack_sulfate_cations`. This is a dimensionless construction
objective, not a calibrated interatomic energy. It replaces an initial smaller
cell with an implausible approximately 1.80 alkali-O contact. No molecular or
atomic force is inferred from that objective.

## Exact counts, image mapping and CIF serialization

For each average parent, rational occupancies are retained with Python
`Fraction`. With m=abs(det(S)), the explicit species list contains exactly
`m * occupancy[element]` copies. Noninteger counts are rejected. Every move in
the occupation search swaps two images of the same parent within one
configuration. Thus every configuration independently maintains the exact
per-parent composition throughout the search.

All supplied matrices are diagonal and are used as given, including the 1x1x7,
1x1x5, 1x5x1, 3x1x1 and anisotropic mixed-axis cases. Offsets are the Cartesian
product of integer ranges 0 through S[ii]-1. The row-vector convention is

```
explicit_cell = S @ average_cell
explicit_fractional = ((parent_fractional + cell_offset) @ inverse(S)) % 1
```

No local displacements are applied to the explicit configurations. Geometry
packing, where used, defines the average parent coordinates first. Consequently
every atom sits at its assigned ideal anchor. The finite nonzero nearest-site
separation is checked by the validator.

CIF coordinates, lattice parameters and occupancies are printed with twelve
decimal places. The average CIF is parsed back before expansion, and its parsed
site order defines parent indices. Each explicit CIF is also parsed back, and a
one-to-one coordinate/species correspondence recovers its mapping in the exact
parsed atom order. This avoids depending on CIF parser species ordering. The
validator matches decimal occupancies to the exact input fractions before count
arithmetic.

## Four-member occupation search

The ideal-site graph is constructed from the delivered average sites expanded
with the specified S. Edges connect mixed sites within 6 angstrom, including
periodic images, excluding ordered/mixed pairs and periodic copies of the same
occupation variable. Distances are rounded by the same two-stage rule as
`disorder_v1.py`; the first three distinct distances are retained. Groups are
defined by distance and the ordered pair of occupancy-vector types. Periodic
edge multiplicities are retained.

For distinct parents, the expected element-pair probability is p_i(a)*p_j(b).
For distinct images of the same parent it is

```
q(a,b) = n_a * (n_b - int(a == b)) / (m * (m-1))
```

Observed histograms average the four configurations with equal weight. The
search minimizes squared normalized histogram residuals, plus penalties for a
group TV above 0.16 or mean TV above 0.042. It uses exact-count swaps, incremental
histogram updates and a Metropolis temperature decreasing geometrically from
0.006 to 0.00002. It can stop after 1500 proposals once mean TV <=0.038 and maximum
TV <=0.16. Initial budgets are 90000 proposals, followed, if needed, by longer
restarts of 240000 proposals. Up to twelve attempts are permitted; failure is
reported instead of silently omitting a case.

For systems with at most twenty mixed occupation variables, spglib operations on
the ideal supercell produce occupation permutations. Canonical occupation strings
reject symmetry duplicates during sampling. For larger systems, the final
matcher checks uniqueness. In every case, all six configuration pairs are
checked with the exact StructureMatcher settings supplied in the contract.
No displacement is introduced to distinguish otherwise equivalent occupations.

## Final checks and limitations

The standalone `validation.json` reports the result for every requested case,
including occupancy multisets, individual parent counts, image cosets, lattice
relations, nearest anchors, periodic distances, density, six symmetry comparisons
and the finite-count disorder statistics. The final deliverables pass all 25
structural and disorder case gates. No requested case or configuration is dropped
from the denominator.

There are 125 CIF files and 25 per-case manifests, covering 100 explicit
configurations and 5052 explicit atoms in total. The largest final case-mean TV
is 0.0370370370 (limit 0.05); the largest individual group TV is 0.0833333333
(limit 0.20). These numbers describe disorder conformance only.

The transparent validator does not evaluate the physical acceptance gates. No
MatterSim energies, forces, stresses or private reference energies were queried
or computed. In particular, the alloy occupations and all species-dependent
bond lengths remain unrelaxed; geometric plausibility does not establish small
forces, zero pressure, favorable energy, mechanical stability or synthesizability.
The mixed Mo-N/Cl ligand geometry, the constructed As-chalcogen stacking, the
vacancy fluorite arrangement and the sulfate packing have additional chemical
uncertainty. No physical-gate pass or complete metric success is claimed. A
physical score cannot be obtained from the available transparent checks.
