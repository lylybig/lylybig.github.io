# Crystal construction and occupation selection

Run both commands from `/work`. The first writes one directory per case, with the average CIF, four explicit CIFs and the mapping manifest. The second parses those files and writes the validation and viewer data.

```bash
python3 generate.py --cases cases.json --output outputs --seed 20261220
python3 validate_preview.py --cases cases.json --output outputs --report validation.json --viewer-data viewer-data.json
```

The generation environment used Python 3.12.16, NumPy 2.3.4, SciPy 1.18.1, pymatgen 2025.6.14 and spglib 2.8.0. The generator gives each case its own random stream derived from the command-line seed and the hexadecimal case ID. The rigid-tetrahedron packing calculation uses a separate fixed seed for its initial rotations.

## Parent crystals

I chose prototypes from stoichiometry, site multiplicities and coordination chemistry. The table uses abbreviated compositions to identify the cases. The dimensions, fractional coordinates, orbit generators and primitive basis transformations are specified numerically in `generate.py`. All are construction assumptions. None of the coordinates came from retrieved structures.

| Composition or family | Parent structure and occupation choice |
| --- | --- |
| Mn–Zn and Nb–Ru | Hexagonal close packing with both layer sites mixed. Each alloy has its own axial ratio. |
| Mo–Pt | A15 with Mo chains on six sites and Mo/Pt on the two remaining sites. |
| Fe(S,As)₂ and (Fe,Ni)As₂ | Marcasite-family cells with anion pairs and octahedral metal coordination. The former mixes the anion sites and the latter mixes the metal sites. |
| Zn₂SnO₄ | Inverse spinel with Zn on tetrahedra and Zn/Sn on octahedra. |
| Cu(Ni,Sn)O₂ | Delafossite with linear O–Cu–O units and a mixed octahedral layer. |
| KCuFeS₂ | Body-centered ThCr₂Si₂-type stacking with Cu/Fe in sulfide tetrahedra. |
| (Zn,Mn)Fe₂O₄ | Normal spinel with mixed Zn/Mn tetrahedra and ordered Fe octahedra. |
| K₂NaNbO₂F₄ and K₂NaVOF₅ | Double perovskites with alternating Na and Nb or V octahedra. O/F share the bridging anion sites. |
| (Ca,Na)FeSi₂O₆ | Monoclinic clinopyroxene with SiO₄ chains, octahedral Fe and mixed Ca/Na in the larger cation sites. |
| Sr(Ge,Si)₂ | Buckled honeycomb sheets of Ge/Si separated by Sr. |
| (Ni,V)₂O₃ | Corundum with all occupied octahedral sites mixed. |
| Ni₂CoS₄ | Thiospinel with tetrahedral Ni and octahedral Co/Ni. |
| Li(Fe,Ir,Li)O₂ | O3 layered oxide with one ordered Li layer and one mixed cation layer. |
| Sr(Fe,Sn)O₃ | Cubic perovskite with a mixed octahedral site. |
| Sb(Nb,Ti)₂O₆ | Trirutile with a threefold repeat along the octahedral chains and one Sb per two mixed Nb/Ti sites. |
| CsCoWO₃F₃ | Beta-pyrochlore framework with Cs in cavities, Co/W on the octahedral network and mixed O/F ligands. |
| Sn–Sb | Body-centered tetragonal white-tin network with both primitive sites mixed. |
| MnNi₂Sb | L2₁ Heusler arrangement with complementary Ni/Sb antisite populations. |
| Cr(As,Sb) | Orthorhombic MnP-type structure with mixed pnictogen sites. |
| Sc₂TiO₅ | Pseudobrookite with the larger Sc fraction on the lower-multiplicity metal orbit. |
| (Co,Cu,Ge)Se | Tetragonal zinc-blende derivative with one mixed tetrahedral sublattice. |
| ZnOs₂N₆O₆ | Constructed packing of one ZnN₄ tetrahedron and two Os(N,O)₄ tetrahedra. The four ordered N sites coordinate Zn. A periodic short-contact penalty selects orientations for the three ligand shells. |

For centered conventional cells I transform symmetry-generated sites into a primitive basis and merge equivalent translations. A small search over integer basis changes favors a longer shortest reduced supercell vector and penalizes elongated cells. The supplied diagonal replication matrix acts in the chosen parent basis. For Sn–Sb I selected an oblique stacking plane because the first setting allowed only three symmetry-inequivalent placements. The alternative setting preserves white-tin coordination and allows five.

## Explicit configurations

1. Enumerate every integer offset in the three supplied diagonal replication ranges. For each parent, multiply the exact rational fractions by the supercell multiplier and shuffle that integer multiset across its offsets. Generate 1,600 trial occupations per case.
2. Compute the symmetries of the expanded parent lattice with sites labeled by occupancy-vector type. Use these operations to retain one representative of each sampled occupation orbit.
3. Enumerate periodic mixed–mixed edges within 6 Å, excluding copies of the same occupation variable. Keep up to the first three distance shells and group directed edges by rounded distance and ordered pair of occupancy-vector types. The expected pair distribution is independent across different parents and sampled without replacement within a single parent.
4. Select four distinct representatives together. For pools of up to 30, score all quartets. For larger pools, sample quartets and refine the best starts by replacing one member at a time. The objective is the mean group total variation plus 0.18 times the largest group total variation. The cubic trial for the selenide gave mean TV 0.05208. The selected tetragonal parent has conventional axes 5.67, 5.67 and 5.55 Å.
5. Apply a fixed-cell linear elastic displacement to each decoration. For a near-neighbor bond the target length change is the sum of the two species' radius offsets from their respective parent means. A distance-weighted least-squares fit penalizes bond-length residuals and atomic displacements. This step approximates local size mismatch. Its empirical coefficients and the unstrained lattice dimensions are assumptions, and its forces have no calibrated relation to the evaluation potential.
6. Write P1 CIFs and read them back. Associate parsed atoms with generated coordinates by periodic distance, then write parent indices and image offsets in parsed atom order. The supplied validator checks these mappings independently, along with the composition of each parent, crystal geometry, pair statistics and all six pairwise structure matches per case.

## Scope of validation

All 25 cases passed the transparent validator, including all 150 pairwise uniqueness checks. The highest case-mean pair TV was 0.04762 and the highest individual group TV was 0.09821. A second run with seed 20261220 reproduced all 125 CIFs and 25 manifests byte-for-byte. Frozen MatterSim energies, force vectors, and principal stresses require the separate evaluation described in `METRIC.md`. Neither the structural results nor the elastic displacement calculation establish passage of those gates.
