# Generating the disordered crystal ensembles

The generator constructs one periodic parent and four explicit decorations for each of the 25 cases. The parent lattice, basis, and assignment of occupancy vectors are design choices. The input fixes the occupancy multiset and the supercell matrix. All geometry is constructed from the formulas and elementary crystallographic positions in the code.

## Reproduction

Run from `/work` with the supplied Python environment. The first command writes the 125 CIFs and 25 manifests. The second validates those files and writes the per-case results and parsed structures.

```sh
python3 generate.py --cases cases.json --output outputs --seed 20261220
python3 validate_preview.py --cases cases.json --output outputs --report validation.json --viewer-data viewer-data.json
```

The implementation uses NumPy, SciPy, pymatgen, and spglib. Each case draws from a separate NumPy random stream initialized with the command-line seed and numerical case ID.

## Parent structures

Cell dimensions and internal coordinates are specified in `prototypes` in `generate.py`. Dimensions were chosen to accommodate the proposed coordination shells. For example, the Cu/Fe chromium sulfide has four sulfur neighbors at about 2.30 Å around its mixed site and six at about 2.42 Å around chromium. The analogous magnesium oxide has an ordered tetrahedral site and disordered octahedral sites. The layer constructions include lateral offsets between slabs to give interlayer ions room.

| Case ID suffix | Parent construction | Site assignment |
|---|---|---|
| 09b43b875e38 | Three repeats of rutile along the chain axis | Fe/Sb on the six octahedral sites |
| 0ad2610d37ea | Sulfide spinel | Cu/Fe tetrahedra and Cr octahedra |
| 0b73208b3988 | Mixed-anion spinel | Ag tetrahedra and In octahedra share Cl/S ligands |
| 0d9cf0763d4e | A15 | Intersecting orthogonal sets of V chains surround the Si/Sn sites |
| 127714bf9aea | Mica-like sheet | Al/Si tetrahedra cap both faces of an Fe octahedral layer, with Cs between rings |
| 223f51a46543 | Puckered silicide honeycomb | Ca/Sr between Si layers |
| 61a413b530ab | Delafossite | Linear O–Cu–O units between Fe/V octahedral layers |
| 72e283617bd8 | Double tetrahedral oxynitride layer | Si and Al/Si tetrahedra share central O and N/O bridges. Sr faces outer N triangles |
| 976213f0d251 | Hexagonal close packing | Os/V on both basis sites |
| 0bedcc751571 | Inverse spinel | Mg in tetrahedra and Mg/V in octahedra |
| 0c9e3e03d2ec | Corundum derivative | Mn, Sb, Mn-rich, and Sc-rich sites in the occupied octahedra |
| 0d59d9e6ac2f | Cubic perovskite | Cr/Mn at the centers of oxygen octahedra |
| 12d1ee389926 | Rutile | Co/Nb on both octahedral sites |
| 1686290a55e9 | Honeycomb nickelate layer | As/V tetrahedra above and below Ni rings, with Ba between layers |
| 22a14cd0e9ba | Fluorite | Bi/Tl on the eight-coordinate sublattice |
| 63734860000f | O3 layered rocksalt | Alternating Li and Cr/Li/Mn octahedral layers |
| 76d502400913 | Intercalated nitride double layer | Zr coordinated by N and outer Cl/S planes, with interlayer Na |
| 9e6dcf686fab | Hexagonal close packing | Li/Zn on both sites. An oblique primitive basis gives distinct Li-pair placements in the five-cell repeat |
| 0ce0ae9a2f99 | Beta-pyrochlore | Cs in cavities and Cu/Ga at the centers of fluoride octahedra |
| 0fd75eb24177 | Cation-deficient zincblende | P and Cu/Zn occupy three of four tetrahedral positions. S moves toward P |
| 13f109efa193 | Ten-site close-packed oxygen array | Six Fe octahedra and two Fe/Si tetrahedra. Occupied tetrahedral and octahedral holes avoid sharing a face |
| 19ec6ec57b71 | Beta-pyrochlore | Ni/W octahedra with O/F ligands and Cs in cavities |
| 1bd5c5bb7041 | Li-stuffed wurtzite | Ge/Zn on the four-connected framework, with Li in its hexagonal channels |
| 22bdff813260 | Half-Heusler | Pd on one tetrahedral sublattice of the Mn/Te array |
| 6b5b16012f3c | Rocksalt | Ag/Pb/Sb opposite Se |

## Occupation search

The code writes and reparses the parent CIF, matches its sites to the input fractions, and expands each site into all images of the case's specified diagonal matrix. Each candidate is a permutation of the exact species counts for each parent. The search enumerates the occupation space when it contains at most 5,000 assignments. For larger spaces it samples 1,024 assignments before deduplication.

A periodic neighbor list on the mixed sites supplies the directed edges through 6 Å. The search removes edges to the same occupation variable, keeps the first three available distance shells, and groups each shell by the two occupancy vectors. Edge multiplicity is preserved. The target for distinct parents is the product of their occupancies. For distinct images of one parent the target is the ordered probability of two draws without replacement.

For each candidate the generator stores its deviation from these expected frequencies. Adding four such deviations before taking absolute values gives the ensemble TV for each group. Coordinate descent replaces one configuration at a time from the candidate pool. Random restarts and single-member perturbations allow alternative combinations. The objective is mean group TV with a penalty for maximum group TV above 0.18. Ideal supercell symmetry permutations identify equivalent decorations during selection. The transparent validator checks the six pairs of final CIFs independently with its specified StructureMatcher.

## Local coordinates and mappings

A fixed-cell spring fit adjusts the explicit coordinates after species assignment. Short cation–anion bonds have species-specific preferred lengths. The change from the ideal distance includes the difference between the selected species pair and the parent-average preference, plus a partial correction of the mean bond-length error. Metallic contacts use relative atomic sizes. Weaker springs brace neighboring ligand and coordination shells. A quadratic displacement penalty and a componentwise bound of 0.34 Å keep the solution local. SciPy L-BFGS-B minimizes this geometric objective.

Each manifest is built **after parsing the explicit CIF**. A periodic distance matrix assigns each parsed atom to its nearest ideal parent and image. The generator checks that the assignment is bijective and preserves the selected species. The supplied validator independently checks unique-nearest identities and per-parent counts.

## Interpretation

The spring objective gives a local size accommodation for each decoration. Its gradients and the choice of lattice constants do not establish the frozen MatterSim force or stress. The transparent report measures structural conformance and occupation statistics. Energy excess relative to the private reference ensemble, maximum force, maximum principal stress, and the final physical score remain unmeasured.

The final validator run passed all 25 cases, including all 150 within-case configuration-pair comparisons. Across cases the largest mean group TV was 0.03274 (limit 0.05), and the largest individual group TV was 0.05833 (limit 0.20). A second run with seed 20261220 reproduced all 125 CIFs and 25 manifests byte for byte.
