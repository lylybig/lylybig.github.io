# Construction of the 25 disordered crystals

Each case has a P1 average CIF, four fully occupied supercell CIFs and a manifest under `outputs/<case_id>/`. The atom positions, cell dimensions and site assignments come from the constructions in `generate.py`. The parent sites within a prototype can have higher symmetry than the P1 file declaration.

## Reproduction

Run these commands in the supplied environment under `/work`.

```sh
python3 generate.py --cases cases.json --output outputs --seed 20261220
python3 validate_preview.py --cases cases.json --output outputs --report validation.json --viewer-data viewer-data.json
```

The generator uses Python, NumPy, SciPy, spglib and pymatgen. All prototype parameters are in the program. The seed and the numeric part of the case ID jointly initialize each case's NumPy random generator, so changing the order of the cases does not change their seeds. The generator uses a single BLAS thread.

## Parent structures

The following motifs are construction choices. The formulas follow the order of the supplied cases.

| Composition | Parent construction and site placement |
|---|---|
| Fe₁Zn₁₃ | A sevenfold basal repeat of hcp Zn has one Fe/Zn site in each of its two layers. |
| Rh₇.₂Ta₄.₈ | A sixfold B2 repeat has a pure Rh sublattice opposite the Ta-rich sites. |
| Ag₄.₅Zn₄.₅ | An omega-type hexagonal cell has Ag-rich honeycomb layers and pure Zn on the remaining sublattice. |
| Al₂CaMg₂N₄ | A primitive cell of an I-centered UCr₄C₄-type framework places Ca in channels surrounded by nitride. The four-coordinate sites share Al and Mg. |
| Bi₂Co₂O₁₂Ru₂Sr₂ | A four-unit perovskite has Bi/Sr on the large sites and Co/Ru in oxygen octahedra. Alternating transverse oxygen shifts rotate the octahedra about the stacking axis. |
| AlBaN₇O₂Si₅ | Two sheets of tetrahedra share apical anions. Outer nitride sites each join three tetrahedra. The inner anion plane has the pure O and mixed N/O sites. Ba occupies the interlayer gap. |
| N₄O₄ | Four oriented diatomic molecules occupy fcc-packed centers. Both molecular ends are substitutional sites. Explicit molecules can be N₂, NO or O₂. |
| Cu₁.₅Ni₀.₅O₄Sr₂ | Doubled infinite-layer cell with Cu/Ni in square-planar oxygen coordination and Sr between planes. |
| Fe₄O₁₀Ti₂ | A C-centered pseudobrookite construction gives two families of distorted metal octahedra. Both families share Fe and Ti. |
| AlGaO₈P₂ | A cristobalite-derived net alternates P and Al/Ga tetrahedra. Each bridging oxygen is displaced transverse to its cation–cation line to bend the linkage. |
| Co₃Ni₃P₃ | The two metal triplets in the hexagonal Fe₂P motif receive the Ni-rich and Co-rich vectors, respectively. |
| Al₂Ca₂MgO₁₂Si₃ | A monoclinic clinopyroxene places Si/Al in tetrahedral chains, Mg/Al in octahedra, and Ca in larger interchain sites. |
| NaNi₀.₅Sn₀.₅ | A rocksalt-type cell separates Na and the Ni/Sn sublattice. |
| GeSi | Both sites of primitive diamond share Si and Ge. |
| BaCo₁.₂Cu₀.₈O₅Y | An oxygen-deficient layered double perovskite has two Co/Cu square pyramids, an apical oxygen in the Ba plane, and an oxygen vacancy layer at Y. |
| Cu₀.₄In₀.₄SZn₀.₂ | Zincblende sulfur framework with ternary cation occupations. |
| Mg₄O₈Pt₂ | An inverse-spinel primitive cell has pure Mg on tetrahedral sites and Mg/Pt on the four octahedral sites. |
| MgNiO₆Ti₂ | An ilmenite cell has alternating Mg/Ni and Ti octahedral layers. |
| CsGaSe₆Sn₂ | A quartz-derived net of corner-sharing (Ga,Sn)Se₄ tetrahedra accommodates Cs in a channel. |
| Co₂Sb₂V₂ | A doubled half-Heusler cell places Co/V on both transition-metal sublattices and Sb on its own sublattice. |
| BaCuFeO₅Y | The layered square-pyramidal construction assigns different Fe/Cu populations to the two pyramids. |
| As₁.₆Pb₀.₄Pd₂ | A NiAs-type Pd–pnictogen array uses an oblique primitive basis with the supplied fivefold repeat. The pnictogen sites share As and Pb. |
| AsSb | A rhombohedral A7 structure provides puckered bilayers, with both sites mixed. |
| Co₀.₅LiNi₀.₅O₂ | A primitive layered rocksalt derivative alternates Li and Co/Ni octahedral sheets. |
| Bi₀.₅CaCu₁.₅O₄Sr | Two square-planar Bi/Cu layers alternate along the stacking direction, with distinct Ca and Sr interlayers. |

## Occupations and mappings

1. Read the input probabilities as rational numbers. Assign each supplied vector once to its designated type of prototype site. Write and reparse the average CIF to establish the parent index order. CIF occupancy fields are decimal representations of the exact rational inputs.
2. For each supplied diagonal matrix, enumerate its image offsets as a Cartesian product. Construct the explicit lattice as `S @ A` and ideal fractional positions as `(parent_fraction + offset) @ inv(S)`. At each parent, generate permutations of a multiset with exactly `abs(det(S)) * p` entries of each species. Every configuration independently has the required per-parent population.
3. For cells with at most two mixed parents, enumerate the occupations and prune symmetry orbits using spglib operations on the supercell decorated by allowed species sets. For larger cases, draw 768 fixed-count occupations. The candidates in this search differ only in element placement.
4. From the ideal anchors, enumerate directed mixed-site neighbor edges within 6 Å. Drop edges that reuse the same occupation variable. Retain the first three available distance shells at 0.001 Å resolution and group by ordered parent-vector pair. For distinct parents, the expected pair frequency is the product of the two probabilities. For two images of one parent, use the two-draw distribution without replacement.
5. Select four distinct candidates by repeated coordinate exchange. For each member, evaluate all possible replacements while holding the other three fixed. The objective is the ensemble mean group total variation plus one quarter of the largest group total variation. Use up to 24 starts and seven sweeps per start.
6. Refine atomic coordinates at fixed cell as described below. Reparse every explicit CIF, match its parsed coordinates to the generated atoms, and write the parent index and image offset in that parsed order. The supplied validator independently checks the nearest-anchor identity and all six structure comparisons for each case.

## Local coordinates and physical limits

For most compositions the local objective is a weighted sum of squared contact-length residuals. Contacts come from periodic neighbors within 5.2 Å. The equilibrium length for a contact starts at its parent value and changes with the difference between each occupant's effective size and its sublattice mean. More distant shells have weaker weights and smaller size corrections. A small positional restraint and a 0.27 Å bound per Cartesian component keep the refinement local. Diatomic pairs have separate N–N, N–O and O–O length targets of 1.105, 1.158 and 1.221 Å.

Si/Ge diamond and the ternary sulfide use a Keating valence-force objective. It includes stretching of all four bonds and bending of all six angles at each center, with a tetrahedral angle target. The generator minimizes these analytic objectives with L-BFGS-B. Effective sizes, preferred lengths, force constants and lattice parameters are estimates. The common cell for a case is fixed throughout the occupation search and coordinate refinement.

The transparent validator measures geometry, stoichiometry, mappings, symmetry inequivalence and ensemble pair statistics. The private energy comparison and the frozen MatterSim force and stress calculations are separate. The generation procedure has no access to those values.

## Delivered run

All 25 cases passed the transparent validator. All 100 configurations passed the structural checks, and each four-member ensemble passed the disorder gate. Across cases, the largest mean group TV was 0.029762 and the largest individual group TV was 0.031250. A second generation into a separate directory with the same task seed reproduced all 125 CIFs and 25 manifests byte for byte. The frozen physical gates remain unevaluated.
