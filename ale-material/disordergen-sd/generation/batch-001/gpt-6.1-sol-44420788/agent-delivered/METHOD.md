# Construction method and limits

The structures are generated independently from crystallographic prototypes,
the supplied compositions and occupancy multisets. No source structure, network
retrieval, energy service, pretrained model, neural-network training, other
model call or delegated work is used. All task work is under `/work`.

## Reproduction

From `/work`, with the supplied Python environment:

```sh
python3 generate.py --cases cases.json --output outputs --seed 20261220
python3 validate_preview.py --cases cases.json --output outputs --report validation.json --viewer-data viewer-data.json
```

The generator requires Python, NumPy and pymatgen; pymatgen uses the supplied
crystallographic dependencies. It accepts `--inspect` to print prototype
geometry and `--only case_id[,case_id...]` for targeted regeneration. Neither
option changes the default full run. Each case receives a deterministic RNG
seed derived by SHA-256 from the requested seed and case ID, so targeting a
case does not change its result. All final configurations come from the same
code path as full reproduction.

## Average crystal geometry

The following are construction priors, not recovered experimental phases.
Explicit lattice constants, symmetry operations and internal parameters are
defined in `prototype()` in `generate.py`. Conventional prototypes are reduced
to primitive cells where necessary to attain the required average-site count.
The chemical species used temporarily to label inequivalent geometric site
classes are replaced with the exact requested occupancy vectors before output.

| Case | Construction prior |
|---|---|
| dg-03fd455ff105 | Hexagonal close-packed Mn/Zn alloy |
| dg-28cfa33e0d97 | 2 × 2 × 1 bcc Mo cell with two Pt-bearing sublattices |
| dg-0211486019cd | Marcasite Fe(S,As)2 |
| dg-020da2cab825 | Loellingite/marcasite (Fe,Ni)As2 |
| dg-00ece1c131d2 | Inverse spinel Zn[Zn,Sn]2O4 |
| dg-44cd4f274bce | Delafossite Cu(Ni,Sn)O2 |
| dg-00ca2ae08406 | ThCr2Si2-type K(Cu,Fe)2S2 |
| dg-031f3a3dec8c | Normal spinel (Mn,Zn)Fe2O4 |
| dg-06191c16f18e | Elpasolite K2NaNb(O,F)6 |
| dg-0525b76a78e9 | Clinopyroxene (Ca,Na)FeSi2O6 |
| dg-094cec20386d | Hexagonal close-packed Ru/Nb alloy |
| dg-049a5a64bd26 | AlB2-type Sr(Ge,Si)2 |
| dg-034a13a10f30 | Corundum (Ni,V)2O3 |
| dg-03bcc8878489 | Inverse thiospinel Ni[Co,Ni]2S4 |
| dg-519a6f429253 | Layered rocksalt Li(Fe,Ir,Li)O2 |
| dg-04bac39df641 | Cubic perovskite Sr(Fe,Sn)O3 |
| dg-03f8e60e29b5 | Trirutile Sb(Nb,Ti)2O6 |
| dg-198014c481d6 | Elpasolite K2NaV(O,F)6 |
| dg-08974520b3ab | Beta-pyrochlore Cs(Co,W)2(O,F)6 |
| dg-187c60967449 | Body-centred tetragonal beta-Sn/Sb alloy |
| dg-12aacf5adea1 | L21-derived Ni2MnSb with antisite disorder |
| dg-079c597dd7cf | MnP-type Cr(As,Sb) |
| dg-0667f3a19264 | Pseudobrookite (Sc,Ti)3O5 |
| dg-57db87ae88b3 | Tetragonal zincblende-derived (Co,Cu,Ge)Se |
| dg-0648cd6e16a5 | Exploratory Zn-linked Os ligand octahedra |

Lattice scales and internal parameters are approximate coordination-based
choices: close-packed metals, tetrahedral chalcogenides, octahedral transition
metal oxides/fluorides, and a silicate chain prototype. The last Os-containing
case has particularly uncertain bonding: an octahedral ligand construction is
only a geometrical hypothesis for this unusual composition. No claim is made
that every chosen prototype is the lowest-energy phase at its composition.

## Exact counts and mappings

Occupancies are read with `fractions.Fraction`. Each parent's m images contain
exactly m times each rational occupancy in every individual configuration.
The actual per-case matrix S is used in the row-vector convention, giving
explicit cell S A and ideal coordinates `(f + offset) @ inverse(S)` modulo 1.
All supplied matrices are diagonal; each offset is enumerated once over their
three specified axis ranges. No cell multiplier is assumed globally.

Average and explicit files are written as full P1 CIFs, including every site.
After writing the average, the generator reparses it and matches occupancies
back to exact input fractions. This makes all parent indices refer to parsed
average atom order. Each explicit CIF is likewise reparsed; its atom order is
matched to ideal anchors to write `manifest.json` in parsed CIF order. Every
atom occupies its assigned ideal site without local displacement.

## Four-member occupation optimization

The generator independently builds the metric's mixed-site graph: periodic
pairs within 6 Angstrom, excluding ordered sites and repeated copies of the
same occupation variable, then the first three distance shells rounded to
0.001 Angstrom. Edges are grouped by distance and the ordered pair of
occupancy-vector types. Repeated periodic edges retain their multiplicity.

For distinct parents the expected element-pair probability is the product of
the exact occupancies. For two distinct images of one parent it is
`n_a * (n_b - (a == b)) / (m * (m - 1))`. Expectations are compared with the
equally weighted four-configuration ensemble, using the specified total
variation distance. Ordered/mixed edges never enter the objective.

Initial occupations are random permutations with exact counts. Classical
Metropolis annealing exchanges two different elements within one parent in
one configuration, preserving all individual parent counts. Incremental edge
updates track pair statistics. The objective is mean group TV plus a penalty
for groups above 0.17. Repeated cooling cycles and independent restarts escape
local minima. The normal early acceptance target is mean TV at most 0.046 and
maximum TV at most 0.19; a completed search may also accept the exact specified
0.05 / 0.20 limits. Acceptance additionally requires all four configurations
to be inequivalent under the supplied fixed StructureMatcher parameters.
Manifests record the prototype, seeds, iteration counts and attained TVs.

The initially attempted cubic zincblende case dg-57db87ae88b3 failed the
ensemble disorder gate. Enumeration of all 420 exact-count occupations and
their seven exact symmetry classes, followed by an integer optimization over
four distinct classes, gave a best mean TV of 0.0520833333. The required limit
is 0.05. `experiments/cubic_disorder_check.py` reproduces this rejected trial
and writes `experiments/cubic-disorder-result.json`. The final construction
uses a tetragonal zincblende-derived metric with c/a = 1.01, preserving
tetrahedral coordination. This is an explicit geometrical choice for the
delivered finite cell; it has not been justified by an energy calculation.
Its final ensemble has mean TV 0.0476190476 and maximum TV 0.1071428571.

## Validation and physical limitations

`validation.json` and `viewer-data.json` are produced by the original read-only
validator. The validator and metric files are never modified. Validation
covers the supplied structural and disorder gates, including density,
periodic distances, supercell lattices, exact per-parent counts, image cosets,
nearest-parent identities and all six configuration-pair comparisons.

There is no available energy-query interface and no MatterSim installation in
the supplied environment. No energy, force, stress, geometry relaxation or
private-reference comparison has been computed. Structures remain at their
constructed prototype coordinates. Passing transparent validation cannot
establish the frozen physical gates (50 meV/atom, 0.05 eV/Angstrom and 0.5 GPa),
thermodynamic stability or synthesizability. Physical acceptance is unverified
for every configuration and may fail even when the transparent checks pass.

## Delivered validation results

The unmodified transparent validator passes all 25 requested cases: 25 average
CIFs, 100 explicit CIFs, and 25 manifests. Every case has four inequivalent
configurations and passes both the structural and disorder gates. The largest
case mean TV is 0.0476190476 and the largest group TV is 0.1071428571. Across
all delivered structures the minimum periodic atom separation is
1.5787600671 Angstrom and the density range is 3.1697149852 to
11.6628065357 g/cm3. Detailed per-case results are in `validation.json`, with
parsed full coordinates in `viewer-data.json` and a compact `summary.json`.
These are transparent validation results only; the physical gates remain
unverified for all 100 explicit configurations.

`input-sha256.json` records immutable input hashes, `output-sha256.json` records
the delivered file hashes, and `environment.json` records dependency versions.
An independent full generation into `reproducibility/outputs` reproduced all
150 delivered files byte for byte, including the 125 CIFs and 25 manifests.
`reproducibility-report.json` records every compared SHA-256 digest. The
independent duplicate directory was removed after comparison; it did not
replace any delivered output. `reproduction.log` records the successful full
run. Rejected and targeted development runs are retained under `experiments`.
