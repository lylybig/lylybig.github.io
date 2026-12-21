# Direct generation of substitutionally disordered 3D crystals

Read `cases.json` and `METRIC.md` before generation. You are a scientific agent, using Extra High reasoning, asked to design and execute a program that generates full crystal structures. This is not candidate-ID selection. Every model receives the same cases, contract and resources.

## Inputs and decisions

Each case gives a chemical composition, average-site count, an anonymous multiset of exact rational occupancy vectors, a supercell matrix S, explicit atom count and a request for four configurations. The matrix is not necessarily 2x2x2: honor the actual S in each case. Target lattices, space groups, reference coordinates, source IDs and candidate structures are withheld. You choose the lattice, average-site 3D coordinates, placement of occupancy vectors and explicit occupations. You need not recover any hidden source structure.

Use crystallographic priors, prototype construction in code, constrained sampling, occupation annealing or other classical search. ASE/pymatgen utilities are allowed. Do not train/fine-tune neural networks, download model weights or material structures, retrieve source CIFs, call other models or delegate to agents. No energy-query interface is available in this run. Do not read credentials. Work only under /work, using the supplied dependencies.

## Deliverables

Provide `generate.py`, `METHOD.md`, and for EVERY requested case: `outputs/<case_id>/average.cif`, `config_1.cif` through `config_4.cif`, and `manifest.json`. The program must reproduce these actual files with:

```
python3 generate.py --cases cases.json --output outputs --seed 20261220
```

Average sites must have exactly the supplied occupancy-vector multiset, up to site permutation. Each explicit configuration is fully occupied, has the given atom count and lattice S*A (row-vector lattice convention), and contains exactly m*p[e] atoms of each element e for EVERY average parent site, where m=abs(det(S)). Never mix different compositions to obtain a correct ensemble average.

Each manifest contains `case_id`, `method` and `configurations`. Each of the four entries has `file` and `mapping`. Mapping follows parsed CIF atom order; each entry has integer `parent_site_index` and a three-integer `cell_offset` representing one supercell image coset. For diagonal S, offsets along each axis range from 0 through S[ii]-1. Ideal supercell fractional coordinates are `(f + cell_offset) @ inverse(S)`, modulo 1. Local displacements are allowed if the atom remains uniquely nearest to its assigned ideal parent/image site. Average and explicit structures must satisfy geometry and count checks.

The four configurations must be symmetry-inequivalent under the fixed matcher, not translated/rotated copies of the same species arrangement. Optimize the four-member occupation ensemble toward the fixed-count ideal-random pair target in METRIC.md. Choose chemically plausible lattices, coordination and distances; huge empty cells are not a solution.

## Fixed scoring protocol supplied before this run

Run the supplied read-only validator:

```
python3 validate_preview.py --cases cases.json --output outputs --report validation.json --viewer-data viewer-data.json
```

Structural and disorder validity alone are NOT final success. The evaluator freezes your final CIF elements, cells and coordinates and computes frozen MatterSim-v1.0.0-5M single points. Per configuration, all gates must pass together: same-composition energy excess <=50 meV/atom, maximum force-vector norm <=0.05 eV/Angstrom, and maximum absolute principal stress <=0.5 GPa at zero external pressure. A case with invalid structure, duplicate/missing configurations or failed disorder statistics gives all four configurations zero. Otherwise grade physical gates per configuration. Failures and missing outputs stay in the denominator. Case success requires 4/4. No evaluator relaxation or DFT; no neural-network training.

The source-derived reference structures and reference energies are private and fixed before grading. Do not claim physics quality based only on the transparent validator. All models scoring zero is a valid outcome. You receive the metric BEFORE generation, unlike the historical three-case pilot.

Do not edit cases.json, INSTRUCTIONS.md, AGENTS.md, METRIC.md, metric-v1.0.json, metric_v1.py, structure_v1.py, disorder_v1.py or validate_preview.py. You may explore and reject multiple generated structures before final delivery; report failures honestly. End with the produced files and remaining limitations, not a proposal to generate structures later.
