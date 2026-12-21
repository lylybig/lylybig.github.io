# Generation method

`generate.py` is a deterministic, self-contained classical generator.  It
does not read external structures, credentials, model weights, or energy
oracles.

For each case, the program computes a compact orthorhombic parent cell from
the supplied composition and site count.  Parent fractional coordinates are
chosen by periodic farthest-point sampling on a 3-D grid.  The resulting cells
have finite volume, moderate density, and no short periodic distances.  Three
small cases use cubic parent cells to increase ideal-site distance-shell
degeneracy; the six mixed Y/Zr sites in `dg-265860343303` are placed on an
octahedral sublattice for the same finite-cell statistics reason.

Occupancies are parsed as exact `Fraction` values.  Each explicit structure is
formed by enumerating every supplied supercell image coset and assigning each
parent exactly `abs(det(S)) * p[e]` atoms of element `e`.  Four initial
fixed-count assignments are shuffled with a seed derived from the requested
global seed and case ID.  A classical swap annealer minimizes the validator's
mixed/mixed pair total variation.  If needed, small single-parent occupation
sets are enumerated to obtain four pairwise non-equivalent configurations under
the fixed `StructureMatcher` settings.

The CIF writer emits P1 files with explicit fractional coordinates.  Pymatgen
canonically sorts parsed CIF sites, so the generator writes the files first,
reads them back, and records manifest mappings in that actual parsed atom
order.  This keeps `parent_site_index` and `cell_offset` aligned with the
validator's interpretation.

Reproduction command:

```bash
python3 generate.py --cases cases.json --output outputs --seed 20261220
```

The supplied transparent validator was run as:

```bash
python3 validate_preview.py --cases cases.json --output outputs \
  --report validation.json --viewer-data viewer-data.json
```

Result: 25/25 cases passed the structural, mapping, symmetry, geometry, and
disorder gates.  The validator reports no physics calculation; hidden
MatterSim energy, force, and stress gates were not evaluated in this
workspace.
