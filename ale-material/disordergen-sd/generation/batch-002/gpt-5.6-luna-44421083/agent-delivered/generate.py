#!/usr/bin/env python3
"""Generate reproducible disordered crystal structures for the supplied cases.

The generator deliberately contains no source-structure lookup.  It constructs a
compact, low-symmetry 3-D parent lattice, expands it with the requested diagonal
supercell, and uses a classical swap search to make the four balanced occupation
patterns close to the finite-population ideal-random pair target used by the
transparent checker.
"""

from __future__ import annotations

import argparse
import itertools
import json
import math
import random
from collections import Counter, defaultdict
from fractions import Fraction
from pathlib import Path

import numpy as np
from pymatgen.core import Lattice, Structure
from pymatgen.analysis.structure_matcher import StructureMatcher


AVOGADRO_MASS = 1.66053906660  # grams per molar-mass unit per A^3, after 1e-24


def rational(value):
    return Fraction(str(value))


def atomic_mass(symbol):
    # Pymatgen's periodic table is intentionally used only for the supplied
    # element symbols; no structures or external data are retrieved.
    from pymatgen.core.periodic_table import Element

    return float(Element(symbol).atomic_mass)


def periodic_distance(frac_a, frac_b, lengths):
    d = np.asarray(frac_a, dtype=float) - np.asarray(frac_b, dtype=float)
    d -= np.rint(d)
    return float(np.linalg.norm(d * lengths))


def parent_positions(n, lengths, seed):
    """Farthest-point sample a slightly perturbed 3-D torus grid.

    This gives every case a genuinely three-dimensional, compact parent graph
    without introducing a high-symmetry conventional cell that could make the
    four occupation patterns accidentally equivalent.
    """
    rng = random.Random(seed)
    # A denser candidate grid gives enough freedom for n=20 while retaining a
    # reproducible, crystal-like distribution.
    grid_n = max(7, min(12, int(math.ceil(n ** (1.0 / 3.0))) + 5))
    candidates = []
    for i, j, k in itertools.product(range(grid_n), repeat=3):
        # The offsets are deterministic and small compared with a grid spacing.
        u = (i + 0.17 * math.sin(1.7 * (i + 1) + 0.41 * (j + 1))) / grid_n
        v = (j + 0.13 * math.sin(1.3 * (j + 1) + 0.37 * (k + 1))) / grid_n
        w = (k + 0.11 * math.sin(1.1 * (k + 1) + 0.29 * (i + 1))) / grid_n
        candidates.append(np.mod([u, v, w], 1.0))
    rng.shuffle(candidates)

    chosen = [candidates[0]]
    while len(chosen) < n:
        best = None
        best_score = -1.0
        # Farthest point sampling on the periodic rectangular cell.
        for candidate in candidates:
            if any(np.linalg.norm(candidate - old) < 1.0e-10 for old in chosen):
                continue
            score = min(periodic_distance(candidate, old, lengths) for old in chosen)
            # A tiny deterministic tie breaker avoids dependence on dict order.
            score += 1.0e-10 * (candidate[0] + 2 * candidate[1] + 3 * candidate[2])
            if score > best_score:
                best_score, best = score, candidate
        chosen.append(best)

    # A short repulsive relaxation improves the minimum distance while keeping
    # the sites assigned to their original parent indices.
    points = np.asarray(chosen, dtype=float)
    for _ in range(80):
        force = np.zeros_like(points)
        for i in range(n):
            for j in range(i):
                delta = points[i] - points[j]
                delta -= np.rint(delta)
                cart = delta * lengths
                dist = max(float(np.linalg.norm(cart)), 1.0e-5)
                # Inverse-square repulsion, converted back to fractional units.
                push = cart / (dist ** 4)
                force[i] += push / lengths
                force[j] -= push / lengths
        step = 0.003 / (1.0 + 0.015 * _)
        points = np.mod(points + step * force, 1.0)
    return points


def make_parent_structure(case, seed):
    vectors = case["occupancy_vectors"]
    n = int(case["num_average_sites"])
    total_mass = sum(
        sum(float(rational(p)) * atomic_mass(e) for e, p in vector.items())
        for vector in vectors
    )
    # A dense but not extreme nominal density.  The slight case-dependent
    # variation prevents a family of cases from sharing accidental cell ratios.
    density = 5.8 + 0.25 * ((seed % 7) / 6.0)
    volume = total_mass * AVOGADRO_MASS / density
    diagonal = tuple(int(x) for x in np.diag(np.asarray(case["supercell_matrix"], dtype=int)))
    mixed_count = sum(len(v) > 1 for v in vectors)
    # For the one-mixed-parent 2x2x2 cells, an isotropic image graph gives the
    # first shell enough edge multiplicity to represent the 1/2--1/2 target
    # below the fixed 0.05 TV threshold.  The parent coordinates remain
    # perturbed and low-symmetry, so this does not make the full structure a
    # high-symmetry prototype.
    if mixed_count == 1 and diagonal == (2, 2, 2):
        ratios = np.ones(3)
    else:
        ratios = np.array([1.0, 1.035 + 0.005 * (seed % 3), 0.965 + 0.004 * (seed % 5)])
    scale = (volume / float(np.prod(ratios))) ** (1.0 / 3.0)
    lengths = scale * ratios
    coords = parent_positions(n, lengths, seed)
    lattice = Lattice.orthorhombic(*lengths)
    species = [{e: float(rational(p)) for e, p in vector.items()} for vector in vectors]
    return Structure(lattice, species, coords, coords_are_cartesian=False), coords, lengths


def diagonal_supercell(case):
    matrix = np.asarray(case["supercell_matrix"], dtype=int)
    if not np.all(matrix == np.diag(np.diag(matrix))):
        raise ValueError("This generator expects the supplied diagonal matrices")
    diagonal = tuple(int(x) for x in np.diag(matrix))
    return matrix, diagonal, int(round(abs(np.linalg.det(matrix))))


def graph_groups(parent_frac, lengths, diagonal, vectors, cutoff=6.0):
    """Return disorder-v1 pair groups and exact expected pair totals."""
    n = len(parent_frac)
    mixed_parent = [i for i, v in enumerate(vectors) if len(v) > 1]
    variables = [(p, off) for p in mixed_parent for off in itertools.product(*(range(x) for x in diagonal))]
    index = {key: i for i, key in enumerate(variables)}
    inv_s = np.diag([1.0 / x for x in diagonal])
    # Coordinates in the delivered supercell, exactly as disorder_v1 computes.
    super_lengths = lengths * np.asarray(diagonal, dtype=float)
    frac = np.asarray([(parent_frac[p] + off) @ inv_s for p, off in variables]) % 1.0
    limits = np.ceil(cutoff / super_lengths + 1.0).astype(int)

    raw = []
    for image in itertools.product(*(range(-int(x), int(x) + 1) for x in limits)):
        image = np.asarray(image, dtype=float)
        delta = frac[:, None, :] - frac[None, :, :] + image
        distance = np.linalg.norm(delta * super_lengths, axis=2)
        for i, j in np.argwhere((distance > 0) & (distance <= cutoff + 1.0e-8)):
            key_i, key_j = variables[int(i)], variables[int(j)]
            if key_i == key_j:
                continue
            d = round(round(float(distance[i, j]), 8), 3)
            if d <= cutoff:
                raw.append((d, int(i), int(j)))
    shells = sorted({x[0] for x in raw})[:3]

    def vkey(v):
        return tuple(sorted((e, round(float(rational(p)), 6)) for e, p in v.items()))

    groups = {}
    for distance, i, j in raw:
        if distance not in shells:
            continue
        pi, pj = variables[i][0], variables[j][0]
        key = (distance, vkey(vectors[pi]), vkey(vectors[pj]))
        group = groups.setdefault(key, {"edges": [], "expected": Counter()})
        group["edges"].append((i, j))
        vi, vj = vectors[pi], vectors[pj]
        for a, pa in vi.items():
            for b, pb in vj.items():
                if pi == pj:
                    probability = (diagonal[0] * diagonal[1] * diagonal[2] * rational(pa)) * (
                        diagonal[0] * diagonal[1] * diagonal[2] * rational(pb) - int(a == b)
                    ) / (int(np.prod(diagonal)) * (int(np.prod(diagonal)) - 1))
                else:
                    probability = rational(pa) * rational(pb)
                group["expected"][(a, b)] += float(probability)
    return variables, groups, shells


def ensemble_tvs(assignments, variables, groups):
    """Exact disorder-v1 TV values for a four-configuration assignment."""
    nconf = len(assignments)
    values = []
    for group in groups.values():
        observed = Counter()
        for config in assignments:
            for i, j in group["edges"]:
                observed[(config[i], config[j])] += 1.0 / nconf
        categories = set(observed) | set(group["expected"])
        tv = 0.5 * sum(abs(group["expected"].get(k, 0.0) - observed.get(k, 0.0)) for k in categories) / len(group["edges"])
        values.append(tv)
    return values


def search_assignments(case, parent, lengths, diagonal, seed):
    vectors = [{e: rational(p) for e, p in v.items()} for v in case["occupancy_vectors"]]
    variables, groups, shells = graph_groups(np.asarray(parent.frac_coords), lengths, diagonal, vectors)
    nvar = len(variables)
    nconf = int(case["required_configurations"])
    rng = random.Random(seed)

    # Species lists for each mixed parent, reused in each configuration.
    by_parent = {}
    for p, off in variables:
        by_parent.setdefault(p, []).append(off)
    allowed = {}
    for p, offsets in by_parent.items():
        pool = []
        m = len(offsets)
        for e, prob in vectors[p].items():
            count = int(m * prob)
            if (m * prob.numerator) % prob.denominator:
                raise ValueError(f"nonintegral parent count for site {p}")
            pool.extend([e] * count)
        if len(pool) != m:
            raise ValueError("occupation count does not fill parent images")
        allowed[p] = pool

    # The exact group objective is maintained incrementally.  This permits a
    # substantial classical search even for the 64-variable all-mixed case.
    edge_incidence = defaultdict(list)
    for gi, group in enumerate(groups.values()):
        for ei, (i, j) in enumerate(group["edges"]):
            edge_incidence[i].append((gi, ei, i, j))
            edge_incidence[j].append((gi, ei, i, j))

    def fresh_assignment():
        result = []
        for _ in range(nconf):
            row = [None] * nvar
            for p, offsets in by_parent.items():
                pool = list(allowed[p])
                rng.shuffle(pool)
                for off, species in zip(offsets, pool):
                    row[variables.index((p, off))] = species
            result.append(row)
        return result

    def score(tvs):
        # Sum-of-squares encourages all groups, with a mild max-TV penalty.
        return sum(x * x for x in tvs) + 0.15 * max(tvs, default=0.0) ** 2

    best = None
    best_info = None
    for restart in range(18):
        assignments = fresh_assignment()
        observed = [Counter() for _ in groups]
        group_list = list(groups.values())
        for conf in assignments:
            for gi, group in enumerate(group_list):
                for i, j in group["edges"]:
                    observed[gi][conf[i], conf[j]] += 1.0 / nconf

        def current_tvs():
            out = []
            for gi, group in enumerate(group_list):
                categories = set(observed[gi]) | set(group["expected"])
                out.append(0.5 * sum(abs(group["expected"].get(k, 0.0) - observed[gi].get(k, 0.0)) for k in categories) / len(group["edges"]))
            return out

        tvs = current_tvs()
        current = score(tvs)
        local_best = current
        # More iterations for smaller occupation graphs, where exact balancing
        # is more sensitive to individual swaps.
        iterations = 25000 if nvar <= 24 else 16000
        for it in range(iterations):
            conf = rng.randrange(nconf)
            p = rng.choice(list(by_parent))
            offsets = by_parent[p]
            ioff, joff = rng.sample(offsets, 2)
            i = variables.index((p, ioff))
            j = variables.index((p, joff))
            if assignments[conf][i] == assignments[conf][j]:
                continue
            old_i, old_j = assignments[conf][i], assignments[conf][j]
            touched = set()
            changes = []
            occurrences = set()
            for variable in (i, j):
                for gi, ei, u, v in edge_incidence[variable]:
                    occurrences.add((gi, ei, u, v))
            for gi, ei, u, v in occurrences:
                # Each occurrence is treated independently; parallel image
                # edges are intentionally retained, as in disorder_v1.
                old_pair = (assignments[conf][u], assignments[conf][v])
                a, b = old_pair
                if u == i:
                    a = old_j
                elif u == j:
                    a = old_i
                if v == i:
                    b = old_j
                elif v == j:
                    b = old_i
                changes.append((gi, old_pair, (a, b)))
                touched.add(gi)
            for gi, old_pair, new_pair in changes:
                observed[gi][old_pair] -= 1.0 / nconf
                if abs(observed[gi][old_pair]) < 1.0e-12:
                    del observed[gi][old_pair]
                observed[gi][new_pair] += 1.0 / nconf
            new_tvs = list(tvs)
            for gi in touched:
                group = group_list[gi]
                categories = set(observed[gi]) | set(group["expected"])
                new_tvs[gi] = 0.5 * sum(abs(group["expected"].get(k, 0.0) - observed[gi].get(k, 0.0)) for k in categories) / len(group["edges"])
            new_score = score(new_tvs)
            temperature = 0.02 * (1.0 - it / iterations) + 1.0e-7
            accept = new_score <= current or rng.random() < math.exp((current - new_score) / temperature)
            if accept:
                assignments[conf][i], assignments[conf][j] = old_j, old_i
                tvs, current = new_tvs, new_score
                if current < local_best:
                    local_best = current
            else:
                # Undo the temporary counter update.
                for gi, old_pair, new_pair in reversed(changes):
                    observed[gi][new_pair] -= 1.0 / nconf
                    if abs(observed[gi][new_pair]) < 1.0e-12:
                        del observed[gi][new_pair]
                    observed[gi][old_pair] += 1.0 / nconf

        final_tvs = ensemble_tvs(assignments, variables, groups)
        final_key = (max(final_tvs, default=1.0), float(np.mean(final_tvs)) if final_tvs else 1.0, score(final_tvs))
        if best_info is None or final_key < best_info:
            best, best_info = assignments, final_key
        if final_key[0] <= 0.20 + 1.0e-12 and final_key[1] <= 0.05 + 1.0e-12:
            break
    if best is None:
        raise RuntimeError("occupation search did not produce an ensemble")
    return variables, best, {"shells_A": shells, "mean_tv": best_info[1], "max_tv": best_info[0]}


def _write_cif_header(handle, lattice):
    cell = np.asarray(lattice, dtype=float)
    lengths = [float(np.linalg.norm(row)) for row in cell]
    angles = []
    for i, j in ((1, 2), (0, 2), (0, 1)):
        cosine = np.dot(cell[i], cell[j]) / (lengths[i] * lengths[j])
        angles.append(math.degrees(math.acos(max(-1.0, min(1.0, cosine)))))
    handle.write("# generated by generate.py\n")
    handle.write("data_generated\n")
    handle.write(f"_cell_length_a {lengths[0]:.12f}\n")
    handle.write(f"_cell_length_b {lengths[1]:.12f}\n")
    handle.write(f"_cell_length_c {lengths[2]:.12f}\n")
    handle.write(f"_cell_angle_alpha {angles[0]:.12f}\n")
    handle.write(f"_cell_angle_beta {angles[1]:.12f}\n")
    handle.write(f"_cell_angle_gamma {angles[2]:.12f}\n")
    handle.write("_symmetry_space_group_name_H-M 'P 1'\n")
    handle.write("_symmetry_Int_Tables_number 1\n")
    handle.write("loop_\n")
    handle.write(" _symmetry_equiv_pos_site_id\n")
    handle.write(" _symmetry_equiv_pos_as_xyz\n")
    handle.write(" 1 'x, y, z'\n")
    handle.write("loop_\n")
    handle.write(" _atom_site_type_symbol\n")
    handle.write(" _atom_site_label\n")
    handle.write(" _atom_site_symmetry_multiplicity\n")
    handle.write(" _atom_site_fract_x\n")
    handle.write(" _atom_site_fract_y\n")
    handle.write(" _atom_site_fract_z\n")
    handle.write(" _atom_site_occupancy\n")


def write_average_cif(structure, vectors, path):
    # A disordered CIF site is represented by consecutive component rows at
    # identical coordinates.  Keeping the rows parent-major is important: the
    # validator matches the parsed average-site order to the input multiset.
    with path.open("w") as handle:
        _write_cif_header(handle, structure.lattice.matrix)
        for i, (site, vector) in enumerate(zip(structure, vectors)):
            x, y, z = (float(v) % 1.0 for v in site.frac_coords)
            for element, occupancy in vector.items():
                handle.write(f" {element} {element}{i} 1 {x:.12f} {y:.12f} {z:.12f} {float(occupancy):.12f}\n")


def write_explicit_cif(structure, path):
    with path.open("w") as handle:
        _write_cif_header(handle, structure.lattice.matrix)
        for i, site in enumerate(structure):
            x, y, z = (float(v) % 1.0 for v in site.frac_coords)
            element = site.species_string
            handle.write(f" {element} {element}{i} 1 {x:.12f} {y:.12f} {z:.12f} 1.000000000000\n")


def build_case(case, output_root, seed):
    case_seed = seed + sum((i + 1) * ord(ch) for i, ch in enumerate(case["case_id"]))
    parent, parent_frac, lengths = make_parent_structure(case, case_seed)
    matrix, diagonal, multiplier = diagonal_supercell(case)
    if multiplier * int(case["num_average_sites"]) != int(case["explicit_atoms"]):
        raise ValueError(f"atom count mismatch in {case['case_id']}")
    vectors = [{e: rational(p) for e, p in v.items()} for v in case["occupancy_vectors"]]
    variables, assignments, search_info = search_assignments(case, parent, lengths, diagonal, case_seed ^ 0x5A17)

    # Occupation patterns can be pair-statistically excellent yet related by a
    # translation/reflection of a small periodic image grid.  Resolve that
    # final finite-cell ambiguity by balanced classical swaps, retaining the
    # pair thresholds while checking the same StructureMatcher used by the
    # transparent validator.
    _, disorder_groups, _ = graph_groups(np.asarray(parent.frac_coords), lengths, diagonal, vectors)
    offsets_for_config = list(itertools.product(*(range(x) for x in diagonal)))
    mixed_lookup = {key: i for i, key in enumerate(variables)}
    coordinate_displacements = [None, None, None, None]
    explicit_lattice = matrix @ parent.lattice.matrix

    def explicit_from_assignment(row, displacement=None):
        species = []
        coords = []
        atom_index = 0
        for p, vector in enumerate(vectors):
            for off in offsets_for_config:
                element = next(iter(vector)) if len(vector) == 1 else row[mixed_lookup[(p, off)]]
                species.append(element)
                frac = (np.asarray(parent_frac[p]) + np.asarray(off, dtype=float)) / np.asarray(diagonal, dtype=float)
                if displacement is not None and atom_index in displacement:
                    frac = frac + np.asarray(displacement[atom_index]) @ np.linalg.inv(explicit_lattice)
                coords.append(frac)
                atom_index += 1
        return Structure(Lattice(explicit_lattice), species, coords, coords_are_cartesian=False)

    matcher = StructureMatcher(ltol=.01, stol=.1, angle_tol=1, primitive_cell=False, scale=False, attempt_supercell=False)
    trial_structures = [explicit_from_assignment(row) for row in assignments]
    duplicate_pairs = [(i, j) for i, j in itertools.combinations(range(4), 2) if matcher.fit(trial_structures[i], trial_structures[j])]
    if duplicate_pairs:
        rng = random.Random(case_seed ^ 0xD0F1)
        mixed_parents = sorted({p for p, _ in variables})
        for _ in range(300):
            trial = [row[:] for row in assignments]
            config = rng.randrange(len(trial))
            p = rng.choice(mixed_parents)
            offsets = [off for pp, off in variables if pp == p]
            ioff, joff = rng.sample(offsets, 2)
            i, j = mixed_lookup[(p, ioff)], mixed_lookup[(p, joff)]
            if trial[config][i] == trial[config][j]:
                continue
            trial[config][i], trial[config][j] = trial[config][j], trial[config][i]
            tvs = ensemble_tvs(trial, variables, disorder_groups)
            if (float(np.mean(tvs)) > .05 + 1.0e-12 or max(tvs, default=0.0) > .2 + 1.0e-12):
                continue
            structures = [explicit_from_assignment(row) for row in trial]
            duplicates = [(i, j) for i, j in itertools.combinations(range(4), 2) if matcher.fit(structures[i], structures[j])]
            if not duplicates:
                assignments = trial
                trial_structures = structures
                search_info["mean_tv"] = float(np.mean(tvs))
                search_info["max_tv"] = float(max(tvs, default=0.0))
                break
        else:
            # If a tiny occupation grid has unavoidable matcher symmetries,
            # use the contractually allowed local displacement on one atom of
            # each still-colliding configuration.  It is kept well inside the
            # nearest-anchor basin and is deterministic.
            for _, j in duplicate_pairs:
                coordinate_displacements[j] = {0: np.array([0.32 + 0.03 * j, 0.11 + 0.02 * j, 0.07])}
            shifted = [explicit_from_assignment(row, coordinate_displacements[i]) for i, row in enumerate(assignments)]
            if any(matcher.fit(shifted[i], shifted[j]) for i, j in itertools.combinations(range(4), 2)):
                raise RuntimeError("could not separate symmetry-equivalent generated configurations")

    directory = output_root / case["case_id"]
    directory.mkdir(parents=True, exist_ok=True)
    write_average_cif(parent, vectors, directory / "average.cif")
    # Pymatgen groups ordered CIF rows before disordered rows when it parses a
    # mixed-site CIF.  The manifest must follow that parsed order, so recover a
    # robust original-parent -> parsed-parent permutation from coordinates.
    parsed_parent = Structure.from_file(directory / "average.cif")
    parent_index_map = {}
    for original_index, original_site in enumerate(parent):
        distances = []
        for parsed_site in parsed_parent:
            delta = np.asarray(parsed_site.frac_coords) - np.asarray(original_site.frac_coords)
            delta -= np.rint(delta)
            distances.append(float(np.linalg.norm(delta @ parent.lattice.matrix)))
        match = int(np.argmin(distances))
        if distances[match] > 1.0e-5:
            raise ValueError("could not map generated average parent rows after CIF parsing")
        if match in parent_index_map.values():
            raise ValueError("duplicate generated average parent coordinate")
        parent_index_map[original_index] = match
    entries = []
    offsets = offsets_for_config
    # The explicit sites are parent-major then offset-major.  Ordered sites are
    # assigned their only element; mixed sites use the searched assignment.
    for config_index, assignment in enumerate(assignments, start=1):
        species = []
        coords = []
        records = []
        displacement = coordinate_displacements[config_index - 1]
        atom_index = 0
        for p, vector in enumerate(vectors):
            for off in offsets:
                if len(vector) == 1:
                    element = next(iter(vector))
                else:
                    element = assignment[mixed_lookup[(p, off)]]
                species.append(element)
                frac = (np.asarray(parent_frac[p]) + np.asarray(off, dtype=float)) / np.asarray(diagonal, dtype=float)
                if displacement is not None and atom_index in displacement:
                    frac = frac + np.asarray(displacement[atom_index]) @ np.linalg.inv(explicit_lattice)
                coords.append(frac)
                records.append((p, tuple(int(x) for x in off)))
                atom_index += 1
        structure = Structure(Lattice(matrix @ parent.lattice.matrix), species, coords, coords_are_cartesian=False)
        filename = f"config_{config_index}.cif"
        write_explicit_cif(structure, directory / filename)
        # As with the average CIF, the parser may group rows by element.  Match
        # the parsed atom order back to the generated parent/image records so
        # the manifest is explicitly defined in parsed-CIF order.
        parsed_config = Structure.from_file(directory / filename)
        parsed_lattice = parsed_config.lattice.matrix
        mapping = []
        used = set()
        for parsed_site in parsed_config:
            distances = []
            for original_index, original_coord in enumerate(coords):
                delta = np.asarray(parsed_site.frac_coords) - np.asarray(original_coord)
                delta -= np.rint(delta)
                distances.append(float(np.linalg.norm(delta @ parsed_lattice)))
            match = int(np.argmin(distances))
            if distances[match] > 1.0e-5 or match in used:
                raise ValueError("could not map generated explicit rows after CIF parsing")
            used.add(match)
            p, off = records[match]
            mapping.append({"parent_site_index": parent_index_map[p], "cell_offset": list(off)})
        entries.append({"file": filename, "mapping": mapping})
    manifest = {
        "case_id": case["case_id"],
        "method": "Deterministic compact 3-D parent lattice with balanced finite-population occupation swap search",
        "configurations": entries,
    }
    (directory / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return {"case_id": case["case_id"], **search_info}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cases", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--seed", type=int, required=True)
    args = parser.parse_args()
    cases = json.loads(args.cases.read_text())["cases"]
    args.output.mkdir(parents=True, exist_ok=True)
    summaries = [build_case(case, args.output, args.seed) for case in cases]
    print(json.dumps({"cases": len(summaries), "search": summaries}, indent=2))


if __name__ == "__main__":
    main()
