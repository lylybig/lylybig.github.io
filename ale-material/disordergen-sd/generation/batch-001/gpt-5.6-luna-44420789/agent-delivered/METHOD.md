# Generation method

`generate.py` is a deterministic, source-free classical structure generator. It
reads the supplied `cases.json` and reproduces the delivered files with:

```bash
python3 generate.py --cases cases.json --output outputs --seed 20261220
```

For each case, the program computes a compact orthorhombic parent cell from the
composition mass and a chemistry-family density prior. Parent sites are placed
on a three-dimensional farthest-point grid with a small seeded Cartesian jitter.
The jitter makes the framework asymmetric (P1-like) while retaining ordinary
inter-site distances and a nonempty 3-D periodic cell.

The average CIF uses the exact occupancy-vector multiset from the input. The
requested diagonal supercell is expanded explicitly using the row-vector rule

```text
(parent_fractional_coordinate + cell_offset) @ inverse(supercell_matrix)
```

Every explicit configuration is generated independently per parent site from a
shuffled multiset whose counts are the exact integer products of the input
fractions and `abs(det(S))`. The manifest mapping is emitted alongside the same
site order used for the CIF, so each atom has an unambiguous parent and image
coset.

Four-member occupation ensembles are selected by a reproducible classical
restart search (384 restarts normally; 4096 for a single mixed parent at the
larger multipliers). Each restart preserves all per-parent counts and is scored
by the supplied `disorder_v1.py` finite-population pair-TV calculation. The
lowest-TV ensemble is written; no neural network, external structure, source
retrieval, credential, or other-model call is used.

The transparent structural validator is the authority for composition, exact
counts, geometry, parent-image uniqueness, disorder statistics, and duplicate
configuration checks. Its physics flag is intentionally not inferred here: the
private MatterSim single-point quantities and source-reference energies are not
available in this workspace.
