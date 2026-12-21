# Fixed raw-structure acceptance protocol, expansion experiment

The frozen metric-v1.0.json defines numerical thresholds and score reduction. This new data protocol expands the element scope and uses the per-case supercell matrix, with multiplier <=8 and <=96 explicit atoms. Unlike the historical pilot, this complete contract is provided BEFORE generation. Original pilot artifacts and scores are unchanged.

## Structural gate (one flag per case)

Deliver the specified average-site count and exact occupancy-vector multiset, four explicit configurations, and complete parent/image mappings. Every explicit atom has one definite species. Exact integer counts are checked separately for every parent site in every configuration. The validator matches parsed average occupancies to input rational fractions before integer arithmetic; rounded decimal CIF occupancies must not be truncated to the wrong atom count.

Finite coordinates/cells, abs(det(cell))>1e-6 Angstrom^3, shortest periodic atom distance>=0.7 Angstrom and density 0.2–30 g/cm^3 are required for average and explicit structures. Explicit lattice must match S*A with rtol=1e-5, atol=1e-5 Angstrom. Every atom must have the unique nearest ideal parent/image identity, with >1e-5 Angstrom separation from alternative anchors. Local displacements already present in the submitted CIF are allowed. Each parent’s offsets must cover all distinct supercell image cosets once.

All six configuration pairs must be non-equivalent under StructureMatcher(ltol=.01,stol=.1,angle_tol=1,primitive_cell=False,scale=False,attempt_supercell=False).

## Disorder gate (one flag per four-configuration ensemble)

The target is ideal random occupation at the specified finite-cell counts, not equilibrium short-range order of real experimental materials. On the ideal-site graph from the delivered average structure, within 6 Angstrom first exclude ordered–mixed pairs and periodic copies of the same explicit occupation variable. Select the first three remaining mixed–mixed distance shells. Group by distance and the two occupancy-vector types.

For each group, compare empirical element-pair frequencies (four configurations equally weighted) to exact fixed-count expectations. Different parent sites are independently sampled at their fixed counts. For two different images of the same parent, q(a,b)=n_a*(n_b-I[a=b])/(m*(m-1)). TV=0.5*sum_ab|p(a,b)-q(a,b)|. Require mean group TV<=0.05, maximum group TV<=0.20, and at least one informative group. Full implementation: disorder_v1.py. The input need not be the same as the private source lattice or coordinates.

## Physical gate (per original explicit configuration)

The evaluator performs frozen MatterSim-v1.0.0-5M single points on the EXACT delivered elements, cell and coordinates. No evaluator relaxation, displacement, DFT or neural-network training. The checkpoint and geometry hashes are recorded and must remain unchanged.

- delta_e = raw energy per atom minus the mean energy per atom of four fixed same-composition source-derived references, <=0.05 eV/atom (50 meV/atom).
- Fmax = maximum atomic force VECTOR norm, <=0.05 eV/Angstrom.
- sigma_max = maximum absolute eigenvalue of the full symmetric stress tensor, <=0.5 GPa, with zero target external pressure. This is rotation invariant, not a maximum tensor component.

Reference coordinates and energies are private. References anchor energy, not guaranteed positives. They do not determine target coordinates, and their own force/stress failures do not relax any threshold. Save full forces/stress, not only their reductions. Numerical bound comparisons use 1e-10 absolute tolerance as in the fixed scorer.

## Score and failures

Structural or disorder gate failure gives all four configurations in that case zero. Otherwise each configuration passes only if all three physical gates pass together. Low energy cannot offset large forces or stress.

Score=100*mean_over_requested_cases(passing_configurations/4). Full case success requires 4/4. All cases and four requested configurations retain their denominator, including missing/invalid outputs and failed calculations. Do not select the best configuration or replace final files with independent regeneration. Independent regeneration measures reproducibility only.

One identical-input retry is allowed for infrastructure failure. Unresolved service failure invalidates the evaluation run rather than attributing generation failure to the model. All models scoring zero is valid. These are surrogate raw-structure acceptance rules, not a proof of thermodynamic/dynamical stability or synthesizability.
