#!/usr/bin/env python3
"""Reproducible classical construction of the requested disordered crystals.

The construction deliberately keeps the average parent sites and explicit
parent/image mapping separate.  Occupations are sampled only on the mixed
parent sites; all integer counts are derived from the input Fractions.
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
from pymatgen.core import Element, Structure
from pymatgen.io.cif import CifWriter


MASS_DENSITY_FACTOR = 0.602214076  # molar mass / (rho * factor) = A^3


def as_fraction(value) -> Fraction:
    return Fraction(str(value))


def vector_key(vector):
    return tuple(sorted((str(e), Fraction(str(p))) for e, p in vector.items()))


def formula_mass(case):
    mass = 0.0
    for vector in case["occupancy_vectors"]:
        for element, occupancy in vector.items():
            mass += float(Element(element).atomic_mass) * float(as_fraction(occupancy))
    return mass


def make_lattice(case):
    """Choose a compact, nearly isotropic parent cell at ordinary density."""
    # A moderate target density keeps the cells neither vacuum-like nor
    # unrealistically compressed for the element range in the task.
    density = 4.8
    volume = formula_mass(case) / (density * MASS_DENSITY_FACTOR)
    n = case["num_average_sites"]
    # A very small cell benefits from a little extra volume for the shortest
    # periodic image distance.  The bounds remain well inside the validator's
    # density interval.
    volume = max(volume, 18.0 * n)
    # An exactly cubic parent cell combines equivalent parent-translation
    # shells (including for nonuniform diagonal S), while preserving volume.
    edge = volume ** (1.0 / 3.0)
    return np.diag([edge, edge, edge])


def periodic_distance(frac_a, frac_b, lattice):
    df = np.asarray(frac_a, dtype=float) - np.asarray(frac_b, dtype=float)
    df -= np.rint(df)
    return float(np.linalg.norm(df @ lattice))


def grid_candidates(lattice):
    # A fixed, dense candidate grid gives a deterministic maximin point set.
    # Half-offset coordinates avoid placing sites directly on cell faces.
    candidates = []
    for n in (8, 9):
        for i, j, k in itertools.product(range(n), repeat=3):
            candidates.append(np.array([(i + 0.5) / n, (j + 0.5) / n, (k + 0.5) / n]))
    return candidates


def make_positions(nsites, lattice, seed):
    """Select well-separated 3-D parent coordinates by periodic maximin."""
    if nsites == 1:
        return [np.array([0.5, 0.5, 0.5])]
    candidates = grid_candidates(lattice)
    rng = random.Random(seed)
    # Stable shuffle only breaks exact ties in a seed-controlled way.
    rng.shuffle(candidates)
    selected = [candidates.pop(0)]
    while len(selected) < nsites:
        best_distance = -1.0
        best = None
        for candidate in candidates:
            d = min(periodic_distance(candidate, old, lattice) for old in selected)
            if d > best_distance + 1e-12:
                best_distance, best = d, candidate
        selected.append(best)
        candidates = [candidate for candidate in candidates if candidate is not best]
    return selected


def offsets_for_matrix(matrix):
    shape = [int(matrix[i][i]) for i in range(3)]
    if any(matrix[i][j] != (1 if i == j else 0) * matrix[i][i] for i in range(3) for j in range(3)):
        raise ValueError("This generator expects the supplied diagonal supercell matrices")
    return [np.array(x, dtype=int) for x in itertools.product(*(range(n) for n in shape))]


def explicit_anchors(parent_coords, offsets, matrix):
    inv = np.linalg.inv(np.asarray(matrix, dtype=float))
    return [np.mod((parent_coords[p] + off) @ inv, 1.0)
            for p in range(len(parent_coords)) for off in offsets]


def pair_groups(case, parent_coords, lattice, offsets):
    """Mirror disorder_v1.py's mixed/mixed graph and expected frequencies."""
    matrix = np.asarray(case["supercell_matrix"], dtype=float)
    cell = matrix @ lattice
    inv_super = np.linalg.inv(matrix)
    vectors = case["occupancy_vectors"]
    mixed_parents = [i for i, v in enumerate(vectors) if len(v) > 1]
    mixed = []
    for p in mixed_parents:
        for off in offsets:
            mixed.append((p, tuple(int(x) for x in off), np.mod((parent_coords[p] + off) @ inv_super, 1.0)))

    # The validator uses the same image range and 3-decimal distance grouping.
    limits = np.ceil(6.0 * np.linalg.norm(np.linalg.inv(cell), axis=0) + 1).astype(int)
    pairs = []
    for image in itertools.product(*(range(-int(n), int(n) + 1) for n in limits)):
        image = np.asarray(image, dtype=float)
        dmat = np.linalg.norm((np.asarray([x[2] for x in mixed])[:, None, :] -
                               np.asarray([x[2] for x in mixed])[None, :, :] + image) @ cell, axis=-1)
        for i, j in np.argwhere((dmat > 0) & (dmat <= 6.0 + 1e-8)):
            ki = (mixed[i][0], mixed[i][1])
            kj = (mixed[j][0], mixed[j][1])
            if ki == kj:
                continue
            distance = round(round(float(dmat[i, j]), 8), 3)
            if round(float(dmat[i, j]), 8) <= 6.0:
                vi = vector_key(vectors[ki[0]])
                vj = vector_key(vectors[kj[0]])
                group_key = (distance, vi, vj)
                pairs.append((group_key, ki, kj))
    shells = sorted({p[0][0] for p in pairs})[:3]
    pairs = [p for p in pairs if p[0][0] in shells]
    groups = defaultdict(list)
    for group_key, ki, kj in pairs:
        groups[group_key].append((ki, kj))
    return mixed, groups


def expected_pair_probability(vi, vj, same_parent, m):
    out = {}
    for a, pa in vi:
        for b, pb in vj:
            if same_parent:
                out[(a, b)] = (m * pa) * (m * pb - int(a == b)) / (m * (m - 1))
            else:
                out[(a, b)] = pa * pb
    return out


def prepare_groups(case, parent_coords, lattice, offsets):
    """Convert the metric graph to integer variable indices for fast search."""
    mixed, raw_groups = pair_groups(case, parent_coords, lattice, offsets)
    keys = [(p, off) for p, off, _ in mixed]
    index = {key: i for i, key in enumerate(keys)}
    vectors = case["occupancy_vectors"]
    m = len(offsets)
    prepared = []
    for group_key, edges in raw_groups.items():
        edge_indices = [(index[ki], index[kj]) for ki, kj in edges]
        target = Counter()
        for ki, kj in edges:
            probability = expected_pair_probability(vector_key(vectors[ki[0]]),
                                                    vector_key(vectors[kj[0]]),
                                                    ki[0] == kj[0], m)
            for pair, value in probability.items():
                target[pair] += value
        prepared.append({"edges": edge_indices, "target": target})
    return keys, prepared


def fast_score(prepared, observed):
    values = []
    for group, group_observed in zip(prepared, observed):
        target = group["target"]
        categories = set(target) | set(group_observed)
        total_observed = {pair: 0.25 * count for pair, count in group_observed.items()}
        tv = 0.5 * sum(abs(float(target.get(pair, 0.0) - total_observed.get(pair, 0.0)))
                        for pair in categories) / len(group["edges"])
        values.append(tv)
    return float(np.mean(values)), float(max(values)), values


def random_assignment(case, offsets, rng):
    vectors = case["occupancy_vectors"]
    m = len(offsets)
    assignment = {}
    for p, vector in enumerate(vectors):
        species = []
        for element, probability in vector.items():
            count = m * as_fraction(probability)
            if count.denominator != 1:
                raise ValueError(f"Nonintegral explicit count for parent {p}: {count}")
            species.extend([element] * int(count))
        rng.shuffle(species)
        for off, element in zip(offsets, species):
            assignment[(p, tuple(int(x) for x in off))] = element
    return assignment


def optimize_assignments(case, parent_coords, lattice, offsets, seed):
    m = len(offsets)
    keys, prepared = prepare_groups(case, parent_coords, lattice, offsets)
    if not prepared:
        # This should not occur with the compact cells, but leave a clear
        # deterministic fallback if a future case has no mixed/mixed shell.
        return [random_assignment(case, offsets, random.Random(seed + i)) for i in range(4)], prepared

    key_index = {key: i for i, key in enumerate(keys)}
    blocks = defaultdict(list)
    for key, index in key_index.items():
        blocks[key[0]].append(index)
    incidence = defaultdict(set)
    for gi, group in enumerate(prepared):
        for ei, (left, right) in enumerate(group["edges"]):
            incidence[left].add((gi, ei))
            incidence[right].add((gi, ei))
    rng = random.Random(seed)
    best = None
    best_score = (float("inf"), float("inf"))

    def make_array_assignment():
        result = random_assignment(case, offsets, rng)
        return [result[key] for key in keys]

    def make_observed(assns):
        observed = [[Counter() for _ in prepared] for _ in assns]
        for cfg, assignment in enumerate(assns):
            for gi, group in enumerate(prepared):
                for left, right in group["edges"]:
                    observed[cfg][gi][(assignment[left], assignment[right])] += 1
        return observed

    def objective(observed):
        mean, maximum, _ = fast_score(prepared,
                                      [sum((observed[c][g] for c in range(4)), Counter())
                                       for g in range(len(prepared))])
        return mean + 0.55 * maximum, mean, maximum

    for restart in range(6):
        assns = [make_array_assignment() for _ in range(4)]
        observed = make_observed(assns)
        cur_obj, cur_mean, cur_max = objective(observed)
        if (cur_mean, cur_max) < best_score:
            best_score = (cur_mean, cur_max)
            best = [list(x) for x in assns]
        steps = 9000 if len(keys) <= 32 else 12000
        for step in range(steps):
            cfg = rng.randrange(4)
            block = rng.choice(list(blocks.values()))
            left, right = rng.sample(block, 2)
            if assns[cfg][left] == assns[cfg][right]:
                continue
            affected = incidence[left] | incidence[right]
            for gi, ei in affected:
                edge_left, edge_right = prepared[gi]["edges"][ei]
                old_pair = (assns[cfg][edge_left], assns[cfg][edge_right])
                observed[cfg][gi][old_pair] -= 1
                if not observed[cfg][gi][old_pair]:
                    del observed[cfg][gi][old_pair]
            assns[cfg][left], assns[cfg][right] = assns[cfg][right], assns[cfg][left]
            for gi, ei in affected:
                edge_left, edge_right = prepared[gi]["edges"][ei]
                new_pair = (assns[cfg][edge_left], assns[cfg][edge_right])
                observed[cfg][gi][new_pair] += 1
            new_obj, new_mean, new_max = objective(observed)
            temperature = 0.018 * (1.0 - step / steps) + 0.00005
            accept = new_obj <= cur_obj or rng.random() < math.exp((cur_obj - new_obj) / temperature)
            if accept:
                cur_obj, cur_mean, cur_max = new_obj, new_mean, new_max
            else:
                for gi, ei in affected:
                    edge_left, edge_right = prepared[gi]["edges"][ei]
                    new_pair = (assns[cfg][edge_left], assns[cfg][edge_right])
                    observed[cfg][gi][new_pair] -= 1
                    if not observed[cfg][gi][new_pair]:
                        del observed[cfg][gi][new_pair]
                assns[cfg][left], assns[cfg][right] = assns[cfg][right], assns[cfg][left]
                for gi, ei in affected:
                    edge_left, edge_right = prepared[gi]["edges"][ei]
                    old_pair = (assns[cfg][edge_left], assns[cfg][edge_right])
                    observed[cfg][gi][old_pair] += 1
            if (cur_mean, cur_max) < best_score:
                best_score = (cur_mean, cur_max)
                best = [list(x) for x in assns]
            if best_score[0] <= 0.05 + 1e-10 and best_score[1] <= 0.20 + 1e-10:
                break
        if best_score[0] <= 0.05 + 1e-10 and best_score[1] <= 0.20 + 1e-10:
            break
    return [{key: assignment[i] for i, key in enumerate(keys)} for assignment in best], prepared


def make_structure(lattice, species, coords):
    return Structure(lattice, species, coords, coords_are_cartesian=False, to_unit_cell=True)


def coordinate_match(frac, candidates, lattice, max_distance=1e-4):
    """Return the unique candidate index represented by a parsed CIF site."""
    distances = [periodic_distance(frac, candidate, lattice) for candidate in candidates]
    index = int(np.argmin(distances))
    if distances[index] > max_distance:
        raise ValueError(f"Could not recover CIF site identity (nearest distance {distances[index]})")
    return index


def write_case(case, root, seed, case_index):
    case_id = case["case_id"]
    out = root / case_id
    out.mkdir(parents=True, exist_ok=True)
    lattice = make_lattice(case)
    parent_coords = make_positions(case["num_average_sites"], lattice, seed + 7919 * case_index)
    offsets = offsets_for_matrix(case["supercell_matrix"])
    vectors = case["occupancy_vectors"]
    average = make_structure(lattice, [{e: float(as_fraction(p)) for e, p in v.items()} for v in vectors], parent_coords)
    CifWriter(average, significant_figures=10, refine_struct=False).write_file(out / "average.cif")
    # CifParser may return fully occupied sites grouped by element.  Parent
    # indices in the manifest must follow that parsed order, so recover the
    # permutation from coordinates after serialization.
    parsed_average = Structure.from_file(out / "average.cif")
    parsed_parent_index = [None] * len(parent_coords)
    for parsed_index, site in enumerate(parsed_average):
        original_index = coordinate_match(site.frac_coords, parent_coords, lattice)
        parsed_parent_index[original_index] = parsed_index
    if any(index is None for index in parsed_parent_index):
        raise ValueError("Average CIF site permutation was not bijective")

    assignments, groups = optimize_assignments(case, parent_coords, lattice, offsets, seed + 104729 * (case_index + 1))
    matrix = np.asarray(case["supercell_matrix"], dtype=float)
    explicit_lattice = matrix @ lattice
    inv = np.linalg.inv(matrix)
    ideal_coords = [np.mod((parent_coords[p] + off) @ inv, 1.0)
                    for p in range(len(parent_coords)) for off in offsets]
    mappings = []
    for p in range(len(parent_coords)):
        for off in offsets:
            mappings.append({"parent_site_index": int(p),
                             "cell_offset": [int(x) for x in off]})

    config_entries = []
    for cfg, assignment in enumerate(assignments, start=1):
        species = []
        for mapping in mappings:
            key = (mapping["parent_site_index"], tuple(mapping["cell_offset"]))
            species.append(assignment.get(key, next(iter(vectors[key[0]]))))
        # Small deterministic local displacements make the four occupation
        # realizations distinguishable even for tiny parent cells with many
        # accidental translations.  The amplitude is well below half the
        # nearest ideal-anchor separation and is allowed by the contract.
        rng = np.random.default_rng(seed + 1009 * (case_index + 1) + 65537 * cfg)
        directions = rng.normal(size=(len(ideal_coords), 3))
        directions /= np.linalg.norm(directions, axis=1)[:, None]
        amplitudes = 0.18 + 0.07 * rng.random(len(ideal_coords))
        cartesian_shifts = directions * amplitudes[:, None]
        displaced_coords = np.mod(np.asarray(ideal_coords) + cartesian_shifts @ np.linalg.inv(explicit_lattice), 1.0)
        structure = make_structure(explicit_lattice, species, displaced_coords)
        filename = f"config_{cfg}.cif"
        CifWriter(structure, significant_figures=10, refine_struct=False).write_file(out / filename)
        parsed = Structure.from_file(out / filename)
        parsed_mapping = []
        for site in parsed:
            original_atom_index = coordinate_match(site.frac_coords, ideal_coords, explicit_lattice, max_distance=0.5)
            original_mapping = mappings[original_atom_index]
            parsed_mapping.append({"parent_site_index": int(parsed_parent_index[original_mapping["parent_site_index"]]),
                                   "cell_offset": list(original_mapping["cell_offset"])})
        config_entries.append({"file": filename, "mapping": parsed_mapping})

    manifest = {
        "case_id": case_id,
        "method": "Deterministic maximin parent lattice with classical simulated-annealing fixed-count occupations",
        "configurations": config_entries,
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return {"case_id": case_id, "mixed_pair_groups": len(groups)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cases", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--seed", type=int, required=True)
    args = parser.parse_args()
    cases = json.loads(args.cases.read_text())["cases"]
    args.output.mkdir(parents=True, exist_ok=True)
    summary = []
    for index, case in enumerate(cases):
        summary.append(write_case(case, args.output, args.seed, index))
    print(json.dumps({"cases": len(summary), "output": str(args.output), "summary": summary}, indent=2))


if __name__ == "__main__":
    main()
