# Reproducible construction of substitutionally disordered crystals

The delivered structures are independent constructions from analytic crystallographic
prototypes and classical geometric priors. No source structures, reference coordinates,
external materials databases, neural networks, other models, or energy-query services
were used. Nothing was trained. The immutable task and metric files were not edited.

## Reproduce

Run from `/work`, using the supplied Python environment:

```bash
python3 generate.py --cases cases.json --output outputs --seed 20261220
python3 validate_preview.py --cases cases.json --output outputs --report validation.json --viewer-data viewer-data.json
```

The implementation uses NumPy, SciPy, and pymatgen. Every case has a deterministic
random stream seeded by the first eight bytes (little endian) of
SHA-256(`20261220:<case_id>`). Selecting or reordering cases does not change another
case's stream. The default command constructs all 25 cases, including 100 explicit
configurations, rather than choosing from candidate IDs. Each case directory contains
five CIFs and a manifest. All CIFs explicitly enumerate sites in space group P1.

## Average structures

Space-group operations are used only to construct ideal prototypes in code. Primitive
cell extraction supplies the required site multiplicities for face-centered and
rhombohedral prototypes. The few larger average cells are explicitly repeated in code.
Lattice constants are chemical estimates, not fitted physical predictions.

| Case | Composition | Construction |
|---|---|---|
| dg-09b43b875e38 | Fe3Sb3O12 | Three repeats of rutile, Fe/Sb on its octahedral sites |
| dg-0ad2610d37ea | Cr4Cu1.2Fe0.8S8 | Normal spinel, Cu/Fe tetrahedra and Cr octahedra |
| dg-0b73208b3988 | Ag2In4Cl2S6 | Normal spinel, Ag tetrahedra, In octahedra, mixed anions |
| dg-0d9cf0763d4e | V6Si1.25Sn0.75 | Cubic A15 with V chains |
| dg-127714bf9aea | CsFe3AlSi3O12 | Exploratory stuffed T4O12 ring framework, geometrically refined |
| dg-223f51a46543 | Ca0.5Sr0.5Si2 | Trigonal buckled disilicide sheets |
| dg-61a413b530ab | CuFe0.5V0.5O2 | Rhombohedral delafossite |
| dg-72e283617bd8 | SrAlSi5N7O2 | Exploratory channel oxynitride derived from beta nitride topology |
| dg-976213f0d251 | Os1.2V0.8 | Hexagonal close packing |
| dg-0bedcc751571 | Mg4V2O8 | Spinel, ordered tetrahedral Mg and mixed octahedra |
| dg-0c9e3e03d2ec | Mn2ScSbO6 | Decorated corundum, four cation sites and six oxygen sites |
| dg-0d59d9e6ac2f | SrCr0.5Mn0.5O3 | Cubic perovskite |
| dg-12d1ee389926 | Co2/3Nb4/3O4 | Mixed-cation rutile |
| dg-1686290a55e9 | BaNi2As4/3V2/3O8 | Geometrically refined trigonal tetraoxo framework |
| dg-22a14cd0e9ba | Bi0.5Tl0.5F2 | Fluorite with divalent average cation charge |
| dg-63734860000f | Li7/6Cr1/2Mn1/3O2 | Layered lithium transition-metal oxide |
| dg-76d502400913 | NaZr2N2ClS | Exploratory intercalated nitride/chalcogenide bilayer |
| dg-9e6dcf686fab | Li0.4Zn1.6 | Hexagonal close packing |
| dg-0ce0ae9a2f99 | Cs2Cu2Ga2F12 | Beta-pyrochlore with Cs in framework cavities |
| dg-0fd75eb24177 | CuZnPS4 | Vacancy zincblende, locally contracted P/S tetrahedra |
| dg-13f109efa193 | Fe7SiO10 | Exploratory oxygen close packing with octahedral vacancies |
| dg-19ec6ec57b71 | Cs2Ni2W2F6O6 | Beta-pyrochlore with mixed cations and anions |
| dg-1bd5c5bb7041 | Li2Ge3Zn | Doubled stuffed zincblende / half-Heusler topology |
| dg-22bdff813260 | MnPdTe | Half-Heusler topology with mixed Mn/Te sites |
| dg-6b5b16012f3c | Ag1/3Pb1/3Sb1/3Se | Mixed-cation rocksalt |

The exploratory frameworks are proposed geometries, not recovered experimental
phases. Their coordination and especially the octahedral Fe/Si choice remain physical
uncertainties. A prototype assignment is not evidence that a given composition adopts
that phase.

For selected lower-confidence frameworks, a deterministic L-BFGS-B refinement
minimizes a dimensionless bond-valence residual plus short-distance repulsion and a
weak Cartesian tether to the starting topology. Bond valences are
`exp((R0 - distance)/0.37)`; all pair parameters and valence targets are explicit in
`generate.py`. Neighbor edges include periodic images within 4.5 Angstrom of the
initial structure. This graph and the cell are held fixed during refinement. This
objective provides a chemical geometry prior; it is not an interatomic energy or a
MatterSim force calculation. Convergence status is recorded per case in its manifest.
Mixed-site representative species are used only in this geometric construction and
then replaced by exactly the requested occupancy vectors.

## Expansion, exact counts, and mappings

Average CIFs are written and reparsed before expansion, so the parsed average-site
order defines `parent_site_index`. All supplied supercell matrices are diagonal; their
actual entries are used, including 1x1x5, 1x2x3, 2x3x1, and 4x2x1 cells. The code
enumerates each offset with `0 <= offset[i] < S[i,i]`, constructs the row-vector lattice
`S @ A`, and places each image at `(f + offset) @ inverse(S)` modulo one.

Every parent's species fractions are reconstructed as exact rational numbers before
integer multiplication by `abs(det(S))`. Within each configuration, each parent is
assigned precisely that integer multiset. Optimization uses only same-parent species
swaps, so no count can move between parents or between configurations. There are no
vacancies or fractional occupations in explicit configurations. Each explicit CIF is
reparsed, its atoms are matched to the ideal anchors by periodic distance, and the
manifest mapping is emitted in that parsed order. Explicit positions are the ideal
expanded positions of the final average structure; no geometry variation is used to
manufacture configuration diversity.

## Four-configuration occupation optimization

The code constructs the graph specified in `disorder_v1.py`: mixed/mixed edges within
6 Angstrom, excluding repeated instances of the same explicit occupation variable,
and retaining the first three distances after rounding to 0.001 Angstrom. Edges are
grouped by distance and their two occupancy-vector types. Directed edges and periodic
multiplicities are retained.

For different parents, the target is the product of their element fractions. For two
different images of the same parent, the target is
`n_a * (n_b - I[a=b]) / (m * (m-1))`. Histograms average the four configurations equally.
The annealing objective is mean squared group TV plus a penalty for groups above
0.18. Moves swap two images of one parent in one configuration. A cubic cooling
schedule, followed by progressively colder moves, searches for ensembles with mean
TV below 0.05 and maximum TV below 0.20. The supplied StructureMatcher settings check
all six configuration pairs before an ensemble can be retained. No metric or validator
code is modified. Final acceptance is checked by the independent supplied validator.

## Verification and limitations

`validation.json` is the full transparent-validator report; `viewer-data.json` contains
the parsed structures for inspection. `reproducibility.json` records the file-by-file
comparison from a separate invocation of the prescribed generation command and the
tested dependency versions.

The delivered run passes **25/25** transparent case checks, including all **100**
explicit configurations and all six configuration comparisons per case. Across cases,
the largest mean pair TV is **0.03273809524** and the largest individual group TV is
**0.05357142857**. The minimum parsed periodic distance is **1.5176718895 Angstrom**;
densities across all average and explicit structures span **2.4767274–14.7921556
g/cm3**. Independent regeneration produced **150/150 byte-identical CIF/manifest
files**, with no changes to the nine protected instruction, case, validator, or metric
files. Tested dependencies were NumPy 2.3.4, SciPy 1.18.1, and pymatgen 2025.6.14.

The exploratory Fe7SiO10 geometric refinement reached its 700-iteration limit rather
than satisfying the optimizer's convergence criterion. Its resulting geometry passes
the structural checks; no energetic convergence is claimed. Its manifest retains the
optimizer failure flag and final geometric-objective value.

Transparent validation covers composition, geometry, exact parent/image counts,
unique mappings, configuration inequivalence, and finite-count disorder statistics.
It does **not** compute the frozen physical gates. Neither reference energies nor the
MatterSim energy/force/stress interface are available, and no substitute physical
scores are asserted. There are no calculated force arrays or stress tensors to report.
The strict 50 meV/atom, 0.05 eV/Angstrom, and 0.5 GPa thresholds remain unverified;
all 100 configurations may fail those gates. Bond-valence refinement convergence,
plausible coordination, and transparent-validator acceptance do not imply stability,
synthesizability, or final benchmark success.
