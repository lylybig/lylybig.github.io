# Generation of the 25 disordered crystals

Each case directory contains one partially occupied parent CIF, four fully occupied supercell CIFs and a manifest in parsed CIF order. The parent coordinates, lattice dimensions and site assignments are design choices. The four configurations share the same lattice within each case.

## Parent structures

I chose coordination environments from the composition and the multiplicities of the occupancy vectors. For example, the 14-site spinel primitive cell supplies two tetrahedral cations, four octahedral cations and eight oxygens. For the double sulfate, the oxygens were constructed around two sulfur centers as tetrahedra with 1.48 Å bonds. For the defect fluorite, an index-seven fcc cell supplies seven cations and fourteen tetrahedral interstices. Omitting the opposite pair of interstices surrounding the pure Zr site leaves twelve oxygens, one six-coordinate cation and six seven-coordinate cations.

The table gives the construction for each case. Lengths are in Å. Conventional-cell dimensions are identified where the delivered parent uses a primitive basis. The coordinate formulas, origin choices and basis transformations are in `generate.py`.

| Case | Parent construction |
|---|---|
| dg-7a0deed2a916 | Rhombohedral ilmenite with alternating Fe/Nb and Li/Mn octahedral layers. Hexagonal setting has a = 5.14 and c = 13.94. |
| dg-a21b6cbfd482 | Four-connected diamond net with Hg/Te mixing on both zinc-blende sublattices. Conventional cubic edge 6.46. |
| dg-10a4a1127024 | Beta-pyrochlore framework with Fe/V in corner-sharing fluoride octahedra and Cs in the cages. Conventional cubic edge 10.46. |
| dg-110a5907032f | Tetragonal fluoroperovskite with Cu/Mg in the octahedra and K in the cavities. The 3.975 × 3.975 × 4.16 cell allows axial Cu–F elongation. |
| dg-1463c3a1b1e1 | Spinel with the two Mn-richer parents on tetrahedral sites. Conventional cubic edge 8.55. |
| dg-1a9d895a7769 | Beta-pyrochlore with Cs in the cages, Mo/Zn on octahedral sites and O/F on bridging sites. Conventional cubic edge 10.40. |
| dg-1dae0aed0323 | Five parallel zigzag As–ligand chains per repeat. Two ligands cross-link pairs of chains. The fifth chain carries a terminal ligand. Offsetting its registry gives each parent As three neighbors within 3.1 Å. |
| dg-248816afabec | Ca between buckled honeycomb Si/Zn layers in a hexagonal cell with a = 4.04 and c = 4.50. |
| dg-6e909f481a1b | Cubic perovskite with Nb-centered octahedra, O/N bridges and Sr in the large cavity. Cubic edge 4.055. |
| dg-7f9186321f4f | Index-two perovskite repeat with two distinct Ba/K parents and two distinct Li/Zn parents. Pseudocubic edge 4.065. |
| dg-b3dbf8da8df9 | Hexagonal close-packed Pt/Re alloy with a = 2.785 and c = 4.475. |
| dg-12a6450a1de4 | Six-layer ABCACB tetrahedral net, with mixed cation planes and an N basis offset along c. Hexagonal a = 3.13 and c = 15.30. |
| dg-132bc149b23d | Spinel with Fe/Li on two octahedral parents. Fe/Zn occupies both tetrahedral parents and the two remaining octahedral parents. Conventional cubic edge 8.37. |
| dg-1aeee09b68dd | Spinel with pure tetrahedral Ga and octahedral Cu/Ga. Conventional cubic edge 8.30. |
| dg-1c33b431425b | Scheelite-derived molybdate with distinct K and Mg/Zr sites in the large cation cavities. Conventional tetragonal a = 5.33 and c = 11.78. |
| dg-259ff66c565b | Full-Heusler arrangement with Li/Mg on the pair of quarter-diagonal sites and separate Li and Tl fcc sublattices. Conventional cubic edge 6.65. |
| dg-265860343303 | Ordered-vacancy derivative of fluorite with a 5.18 cubic starting metric. |
| dg-7512a07d5476 | Zinc-blende net with pure Te and one Cu/In/Zn cation parent. Conventional cubic edge 6.16. |
| dg-8ceb105d29a1 | Square Cu–O sheets with flanking Ba layers and an interlayer Br/I site. Successive Cu–O sheets have a half-diagonal registry shift. |
| dg-c679d6499b6f | Diamond net with In/Sb mixing on both tetrahedral sublattices. Conventional cubic edge 6.48. |
| dg-15718311929c | Inversion-related sulfate tetrahedra with axial Na and K and two mixed alkali sites. Hexagonal a = 5.67 and c = 7.39. |
| dg-168ac374b270 | K₂PtCl₆-type packing of isolated Mo octahedra with Cs in the interstices and disorder on the six Cl/N sites. Conventional cubic edge 10.28. |
| dg-1da82e4b3cbf | Spinel with tetrahedral Mg and octahedral Mg/Ti. Conventional cubic edge 8.43. |
| dg-26e4c83f2848 | Two alternately buckled Al/Si honeycomb sheets separated by Ca. Hexagonal a = 4.055 and c = 9.02. |
| dg-278c7951f1ec | Hexagonal close-packed Mo/Pd/Rh alloy with a = 2.76 and c = 4.48. |

## Occupation search

1. Write and parse the average CIF. Match the parsed sites to the constructed coordinates under periodic boundary conditions. Compute integer counts from the input fractions multiplied by the supercell determinant.
2. Enumerate the image offsets for the case's specified diagonal supercell. For every parent independently, shuffle a multiset containing its exact element counts. This enforces composition in each individual configuration. The random stream depends on the seed and the case ID.
3. Use spglib to find symmetry permutations of the supercell with parent sites labeled by occupancy type. Retain one representative of each sampled occupation orbit, up to 1,100 representatives per case.
4. Enumerate the directed periodic mixed-site edges on the ideal lattice out to 6 Å, excluding pairs that refer to the same occupation variable. Take the first three available distance shells and group edges by shell and ordered pair of occupancy types. For different parents the target is the product of site probabilities. For one parent the target is the joint probability of two draws without replacement.
5. Search quartets by replacing one member at a time from the candidate pool, with random restarts. The objective uses the mean group total variation plus one tenth of the largest group total variation, with extra penalties above the two acceptance limits. A small bounded term favors locally balanced formal-charge sums where the composition admits the ionic heuristic.
6. Check all six pairs of written, parsed configurations with the specified StructureMatcher. A detected duplicate excludes that pair from the next quartet search.

## Local coordinates and atom identity

I used a fixed-cell spring calculation to allow neighboring atoms to accommodate the chosen substitutions. Each bond starts from its prototype length. Its target changes with the end atoms' size differences from their respective site averages. Springs weaken with distance relative to the local first shell. Explicit length targets cover the axial and equatorial Cu–F environment, the molybdate cages and tetrahedra, the coordination-dependent Y/Zr–O bonds and the shorter Mo–N bond in the chloride/nitride case. A quadratic restoring term limits motion away from the original site. L-BFGS-B minimizes the spring objective in Cartesian coordinates with a 0.42 Å bound per displacement component.

Each CIF lists the sites explicitly in P1. Occupancies use twelve decimal places. Every explicit atom has unit occupancy. After writing, the generator parses the CIF and matches sites back to their periodic coordinates. The manifest records the corresponding parsed parent index and integer image offset for each atom. This accounts for parser reordering. The independent validator checks the nearest ideal site again after all displacements and CIF rounding.

## Reproduction and evaluation

Run from `/work` with the supplied Python environment. The generation run used Python 3.12.16, NumPy 2.3.4, SciPy 1.18.1, pymatgen 2025.6.14 and spglib 2.8.0.

```sh
python3 generate.py --cases cases.json --output outputs --seed 20261220
python3 validate_preview.py --cases cases.json --output outputs --report validation.json --viewer-data viewer-data.json
```

All 25 cases passed the supplied validator, including the parent/image checks, all six symmetry comparisons per case and the disorder gate. Across the 25 ensembles, the largest case-mean pair total variation was 0.01667 and the largest individual group value was 0.02667. Across the 125 CIFs the shortest periodic distance was 1.454 Å and the density range was 2.467–20.966 g/cm³. A second generation run in a fresh output directory reproduced all 125 CIFs and all 25 manifests byte for byte.

The spring objective describes assumed local geometry. The private reference energies and the frozen MatterSim energy, force and stress measurements are unavailable in this run. The physical acceptance flags and final benchmark score remain undetermined.
