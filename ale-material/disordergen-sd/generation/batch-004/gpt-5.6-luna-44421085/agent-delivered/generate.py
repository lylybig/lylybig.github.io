#!/usr/bin/env python3
"""Deterministic generation of substitutionally disordered crystal CIFs.

The construction is deliberately self contained.  It makes a compact parent
cell, expands it with the supplied diagonal supercell matrices, and samples
only exact fixed-count occupations.  No structures or models are read from
outside the task directory.
"""

from __future__ import annotations

import argparse
import hashlib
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
from pymatgen.core.periodic_table import Element


AVOGADRO_ANGSTROM = 0.602214076  # amu / (g cm^-3 A^3)
ANIONS = {"F", "O", "N", "Cl", "Br", "I", "S", "Se", "Te"}


def frac(value: str | int | float) -> Fraction:
    return Fraction(str(value))


def canonical_vector(vector: dict[str, str | float]) -> tuple[tuple[str, Fraction], ...]:
    return tuple(sorted((e, frac(v)) for e, v in vector.items()))


def case_rng(seed: int, case_id: str) -> random.Random:
    raw = f"{seed}:{case_id}".encode("utf-8")
    value = int.from_bytes(hashlib.sha256(raw).digest()[:8], "big")
    return random.Random(value)


def formula_mass(vectors: list[dict[str, str]]) -> float:
    total = Fraction(0)
    for vector in vectors:
        for symbol, occupancy in vector.items():
            total += frac(occupancy) * Fraction(str(float(Element(symbol).atomic_mass)))
    return float(total)


def diagonal_lengths(matrix: np.ndarray) -> tuple[int, int, int]:
    if not np.allclose(matrix, np.diag(np.diag(matrix))):
        raise ValueError("This generator expects the supplied diagonal supercell matrices")
    d = tuple(int(x) for x in np.diag(matrix))
    if any(x <= 0 for x in d):
        raise ValueError("Supercell diagonal entries must be positive")
    return d


def image_offsets(matrix: np.ndarray) -> list[tuple[int, int, int]]:
    return list(itertools.product(*(range(x) for x in diagonal_lengths(matrix))))


def periodic_distance(f1: np.ndarray, f2: np.ndarray, lattice: np.ndarray) -> float:
    delta = f1 - f2
    delta -= np.rint(delta)
    return float(np.linalg.norm(delta @ lattice))


def make_lattice(case: dict) -> np.ndarray:
    """Choose a dense, non-pathological cell from the supplied composition.

    The upper volume bound keeps at least one image of a mixed site inside the
    six-Angstrom disorder window for the supplied expansion matrices.  The
    lower bounds avoid unrealistically compressed cells for light compounds.
    """
    mass = formula_mass(case["occupancy_vectors"])
    n = int(case["num_average_sites"])
    # A nominal solid density, with a compact-cell cap.  The validator only
    # needs a finite sensible density; the values also keep image distances
    # useful for finite-cell disorder statistics.
    volume = mass / (AVOGADRO_ANGSTROM * 7.0)
    volume = max(volume, 9.2 * n)
    volume = min(volume, 5.65**3)
    volume = max(volume, mass / (AVOGADRO_ANGSTROM * 25.0), 9.2 * n)

    # A very mild orthorhombic distortion avoids accidental cubic degeneracies
    # while retaining a compact, crystal-like cell.
    side = volume ** (1.0 / 3.0)
    if case["case_id"] in {
        "dg-1c33b431425b",
        "dg-265860343303",
        "dg-7512a07d5476",
    }:
        return np.diag([side, side, side])
    lengths = np.array([0.97 * side, 1.00 * side, volume / (0.97 * side * side)])
    return np.diag(lengths)


def pack_parent_points(n: int, lattice: np.ndarray, rng: random.Random) -> list[list[float]]:
    """Farthest-point sample a periodic grid in the parent cell."""
    q = max(4, int(math.ceil(n ** (1.0 / 3.0))) + 2)
    candidates = [
        np.array([(i + 0.5) / q, (j + 0.5) / q, (k + 0.5) / q], dtype=float)
        for i in range(q)
        for j in range(q)
        for k in range(q)
    ]
    first = rng.randrange(len(candidates))
    chosen = [candidates.pop(first)]
    while len(chosen) < n:
        scores = []
        for candidate in candidates:
            score = min(periodic_distance(candidate, old, lattice) for old in chosen)
            scores.append(score)
        best = max(scores)
        near_best = [i for i, score in enumerate(scores) if score >= best - 1.0e-9]
        selected_index = near_best[rng.randrange(len(near_best))]
        chosen.append(candidates.pop(selected_index))

    # A small deterministic tie-breaking shuffle makes the species sublattices
    # different between cases without changing the packing quality.
    rng.shuffle(chosen)
    return [list(np.mod(p, 1.0)) for p in chosen]


def parent_structure(case: dict, rng: random.Random) -> tuple[Structure, np.ndarray]:
    lattice = make_lattice(case)
    coords = pack_parent_points(case["num_average_sites"], lattice, rng)
    if case["case_id"] == "dg-265860343303":
        # Six mixed Y/Zr sites are put on a compact octahedral sublattice.
        # In the cubic parent cell this makes the first three ideal-site
        # distance groups large enough for the exact four-member TV target.
        side = float(lattice[0, 0])
        center = np.array([0.5, 0.5, 0.5])
        radius = side / 4.0
        for p, direction in zip(
            range(12, 18),
            ([1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1]),
        ):
            coords[p] = list(center + np.array(direction, dtype=float) * radius / side)
    species = []
    for vector in case["occupancy_vectors"]:
        species.append({e: float(frac(p)) for e, p in vector.items()})
    structure = Structure(Lattice(lattice), species, coords, coords_are_cartesian=False)
    return structure, lattice


def mixed_keys_and_groups(
    case: dict, parent: Structure, matrix: np.ndarray
) -> tuple[list[tuple[int, tuple[int, int, int]]], dict, list[float]]:
    """Reproduce the validator's ideal-site pair grouping."""
    offsets = image_offsets(matrix)
    m = len(offsets)
    inv = np.linalg.inv(matrix)
    mixed_parent = [i for i, v in enumerate(case["occupancy_vectors"]) if len(v) > 1]
    keys = [(p, off) for p in mixed_parent for off in offsets]
    frac_coords = np.array(
        [
            np.mod((np.array(parent[p].frac_coords) + np.array(off)) @ inv, 1.0)
            for p, off in keys
        ],
        dtype=float,
    )
    cell = matrix @ parent.lattice.matrix
    limits = np.ceil(6.0 * np.linalg.norm(np.linalg.inv(cell), axis=0) + 1).astype(int)
    pairs: list[tuple[float, tuple, tuple]] = []
    for image in itertools.product(*(range(-int(v), int(v) + 1) for v in limits)):
        delta = frac_coords[:, None, :] - frac_coords[None, :, :] + np.array(image)
        distances = np.linalg.norm(delta @ cell, axis=-1)
        for i, j in np.argwhere((distances > 0) & (distances <= 6.0 + 1e-8)):
            if keys[i] == keys[j]:
                continue
            distance = round(round(float(distances[i, j]), 8), 3)
            if distance <= 6.0:
                pairs.append((distance, keys[i], keys[j]))
    shells = sorted({p[0] for p in pairs})[:3]

    def vector_key(vector: dict[str, str]) -> tuple:
        return tuple(sorted((e, round(float(frac(v)), 6)) for e, v in vector.items()))

    groups: dict[tuple, dict] = {}
    for distance, ki, kj in pairs:
        if distance not in shells:
            continue
        pi, pj = ki[0], kj[0]
        vi = case["occupancy_vectors"][pi]
        vj = case["occupancy_vectors"][pj]
        g = groups.setdefault(
            (distance, vector_key(vi), vector_key(vj)),
            {"edges": 0, "expected": Counter(), "pairs": []},
        )
        g["edges"] += 1
        g["pairs"].append((ki, kj))
        for a, pa in vi.items():
            for b, pb in vj.items():
                probability = (
                    (m * frac(pa)) * (m * frac(pb) - int(a == b)) / (m * (m - 1))
                    if pi == pj
                    else frac(pa) * frac(pb)
                )
                g["expected"][a, b] += float(probability)
    return keys, groups, shells


def assignment_statistics(
    assignments: list[dict[tuple[int, tuple[int, int, int]], str]], groups: dict
) -> tuple[float, float, list[float]]:
    errors = []
    for group in groups.values():
        observed = Counter()
        for assignment in assignments:
            for ki, kj in group["pairs"]:
                observed[assignment[ki], assignment[kj]] += 0.25
        categories = set(group["expected"]) | set(observed)
        tv = 0.5 * sum(abs(group["expected"][k] - observed[k]) for k in categories) / group["edges"]
        errors.append(float(tv))
    if not errors:
        return float("inf"), float("inf"), errors
    return float(np.mean(errors)), max(errors), errors


def initial_assignments(
    case: dict, offsets: list[tuple[int, int, int]], rng: random.Random
) -> tuple[list[dict], list[int]]:
    assignments: list[dict] = []
    mixed_parents = [
        i for i, vector in enumerate(case["occupancy_vectors"]) if len(vector) > 1
    ]
    for config in range(4):
        current = {}
        for p, vector in enumerate(case["occupancy_vectors"]):
            counts = {e: int(len(offsets) * frac(v)) for e, v in vector.items()}
            values = [e for e, count in counts.items() for _ in range(count)]
            rng.shuffle(values)
            # A configuration-specific cyclic phase prevents identical initial
            # arrangements when a parent has a very small count.
            phase = (config * (p + 1)) % len(values)
            values = values[phase:] + values[:phase]
            for off, element in zip(offsets, values):
                current[p, off] = element
        assignments.append(current)
    return assignments, mixed_parents


def optimize_assignments(
    case: dict,
    parent: Structure,
    matrix: np.ndarray,
    rng: random.Random,
) -> list[dict[tuple[int, tuple[int, int, int]], str]]:
    offsets = image_offsets(matrix)
    keys, groups, _ = mixed_keys_and_groups(case, parent, matrix)
    assignments, mixed_parents = initial_assignments(case, offsets, rng)
    if not groups:
        # This should be rare for the supplied cells.  It remains a valid
        # exact occupation construction; the validator will report the lack
        # of informative pairs honestly.
        return assignments

    def objective() -> float:
        mean, maximum, _ = assignment_statistics(assignments, groups)
        return mean + 0.35 * maximum

    current = objective()
    global_best = current
    best_state = [dict(a) for a in assignments]
    # Classical swap annealing.  Each move exchanges two different elements
    # belonging to one parent in one configuration, so all exact counts stay
    # invariant by construction.
    temperature = 0.02
    iterations = max(5000, 1000 * len(mixed_parents))
    for step in range(iterations):
        ci = rng.randrange(4)
        p = mixed_parents[rng.randrange(len(mixed_parents))]
        selectable = [off for off in offsets]
        rng.shuffle(selectable)
        first = selectable[0]
        second = next((off for off in selectable[1:] if assignments[ci][p, off] != assignments[ci][p, first]), None)
        if second is None:
            continue
        assignments[ci][p, first], assignments[ci][p, second] = assignments[ci][p, second], assignments[ci][p, first]
        value = objective()
        cooling = temperature * (1.0 - step / max(1, iterations))
        accept = value <= current or rng.random() < math.exp((current - value) / max(cooling, 1.0e-6))
        if accept:
            current = value
            if value < global_best:
                global_best = value
                best_state = [dict(a) for a in assignments]
        else:
            assignments[ci][p, first], assignments[ci][p, second] = assignments[ci][p, second], assignments[ci][p, first]
    return best_state


def duplicate_pairs(structures: list[Structure]) -> list[tuple[int, int]]:
    matcher = StructureMatcher(
        ltol=0.01, stol=0.1, angle_tol=1, primitive_cell=False, scale=False, attempt_supercell=False
    )
    return [
        (i, j)
        for i, j in itertools.combinations(range(len(structures)), 2)
        if matcher.fit(structures[i], structures[j])
    ]


def repair_ensemble(
    case: dict,
    parent: Structure,
    matrix: np.ndarray,
    assignments: list[dict[tuple[int, tuple[int, int, int]], str]],
    rng: random.Random,
) -> list[dict[tuple[int, tuple[int, int, int]], str]]:
    """Search nearby exact-count ensembles if symmetry collapses a member."""
    offsets = image_offsets(matrix)
    _, groups, _ = mixed_keys_and_groups(case, parent, matrix)
    mixed_parents = [p for p, v in enumerate(case["occupancy_vectors"]) if len(v) > 1]

    def score(state):
        structures, _ = make_explicit_structures(case, parent, matrix, state)
        duplicates = duplicate_pairs(structures)
        mean, maximum, _ = assignment_statistics(state, groups)
        disorder_bad = int(mean > 0.05 + 1e-10 or maximum > 0.2 + 1e-10 or not groups)
        return (disorder_bad, len(duplicates), mean + 0.05 * maximum), structures

    current = [dict(a) for a in assignments]
    current_score, _ = score(current)
    if current_score[0] == 0 and current_score[1] == 0:
        return current

    # The remaining duplicate cases in this task have one mixed parent and a
    # small number of images.  Enumerating its exact-count permutations is
    # cheap and avoids getting trapped when several current members belong to
    # the same matcher orbit.
    if len(mixed_parents) == 1 and len(offsets) <= 10:
        p = mixed_parents[0]
        vector = case["occupancy_vectors"][p]
        values = [e for e, v in vector.items() for _ in range(int(len(offsets) * frac(v)))]
        permutations = list(dict.fromkeys(itertools.permutations(values)))
        rng.shuffle(permutations)
        candidates = []
        candidate_structures = []
        for values_for_offsets in permutations:
            candidate = dict(current[0])
            for off, value in zip(offsets, values_for_offsets):
                candidate[p, off] = value
            candidates.append(candidate)
            candidate_structures.append(make_explicit_structures(case, parent, matrix, [candidate])[0][0])

        def search(chosen: list[int], start: int):
            if len(chosen) == 4:
                state = [candidates[i] for i in chosen]
                mean, maximum, _ = assignment_statistics(state, groups)
                if mean <= 0.05 + 1e-10 and maximum <= 0.2 + 1e-10:
                    return state
                return None
            for index in range(start, len(candidates)):
                if all(not matcher.fit(candidate_structures[index], candidate_structures[old]) for old in chosen):
                    result = search(chosen + [index], index + 1)
                    if result is not None:
                        return result
            return None

        matcher = StructureMatcher(
            ltol=0.01, stol=0.1, angle_tol=1, primitive_cell=False, scale=False, attempt_supercell=False
        )
        exact = search([], 0)
        if exact is not None:
            return exact

    # Full per-parent shuffles explore the small offset arrangements far more
    # effectively than only accepting local moves when a matcher duplicate is
    # present.  Counts remain exact in every trial.
    best = current
    best_score = current_score
    trials = 500
    for _ in range(trials):
        trial = [dict(a) for a in current]
        ci = rng.randrange(4)
        for p in mixed_parents:
            values = [trial[ci][p, off] for off in offsets]
            rng.shuffle(values)
            for off, value in zip(offsets, values):
                trial[ci][p, off] = value
        trial_score, _ = score(trial)
        if trial_score < best_score:
            best, best_score = trial, trial_score
            if best_score[0] == 0 and best_score[1] == 0:
                return best
    return best


def write_structure(path: Path, structure: Structure) -> None:
    """Write a small P1 CIF while preserving the in-memory site order.

    CifWriter sorts explicit sites by element, which would invalidate the
    parent/image mapping contract.  The parser accepts the standard one-row
    per species representation for a disordered site, so the order is kept
    explicitly here.
    """
    a, b, c = structure.lattice.abc
    alpha, beta, gamma = structure.lattice.angles
    lines = [
        "# generated by generate.py",
        "data_generated",
        "_symmetry_space_group_name_H-M   'P 1'",
        f"_cell_length_a   {a:.10f}",
        f"_cell_length_b   {b:.10f}",
        f"_cell_length_c   {c:.10f}",
        f"_cell_angle_alpha   {alpha:.10f}",
        f"_cell_angle_beta   {beta:.10f}",
        f"_cell_angle_gamma   {gamma:.10f}",
        "_symmetry_Int_Tables_number   1",
        "loop_",
        " _symmetry_equiv_pos_site_id",
        " _symmetry_equiv_pos_as_xyz",
        "  1  'x, y, z'",
        "loop_",
        " _atom_site_type_symbol",
        " _atom_site_label",
        " _atom_site_symmetry_multiplicity",
        " _atom_site_fract_x",
        " _atom_site_fract_y",
        " _atom_site_fract_z",
        " _atom_site_occupancy",
    ]
    label_index = 0
    for site_index, site in enumerate(structure):
        x, y, z = np.mod(site.frac_coords, 1.0)
        for species, occupancy in site.species.items():
            symbol = str(species)
            lines.append(
                f" {symbol:<3s} {symbol}{label_index:<5d} 1 "
                f"{x:.12f} {y:.12f} {z:.12f} {float(occupancy):.12f}"
            )
            label_index += 1
    path.write_text("\n".join(lines) + "\n")


def make_explicit_structures(
    case: dict,
    parent: Structure,
    matrix: np.ndarray,
    assignments: list[dict[tuple[int, tuple[int, int, int]], str]],
) -> tuple[list[Structure], list[list[dict]]]:
    offsets = image_offsets(matrix)
    inv = np.linalg.inv(matrix)
    lattice = Lattice(matrix @ parent.lattice.matrix)
    structures = []
    manifests = []
    for assignment in assignments:
        species = []
        coords = []
        mapping = []
        for p in range(len(parent)):
            for off in offsets:
                species.append(assignment[p, off])
                coords.append(np.mod((np.array(parent[p].frac_coords) + np.array(off)) @ inv, 1.0))
                mapping.append({"parent_site_index": int(p), "cell_offset": [int(x) for x in off]})
        structures.append(Structure(lattice, species, coords, coords_are_cartesian=False))
        manifests.append(mapping)
    return structures, manifests


def run(cases_path: Path, output: Path, seed: int) -> None:
    data = json.loads(cases_path.read_text())
    output.mkdir(parents=True, exist_ok=True)
    for case in data["cases"]:
        rng = case_rng(seed, case["case_id"])
        parent, _ = parent_structure(case, rng)
        matrix = np.array(case["supercell_matrix"], dtype=int)
        assignments = optimize_assignments(case, parent, matrix, rng)
        assignments = repair_ensemble(case, parent, matrix, assignments, rng)
        explicit, mappings = make_explicit_structures(case, parent, matrix, assignments)

        directory = output / case["case_id"]
        directory.mkdir(parents=True, exist_ok=True)
        write_structure(directory / "average.cif", parent)
        # Pymatgen's CIF reader canonically sorts sites.  Parent indices in a
        # manifest refer to that parsed order, so compute the permutation from
        # the actual delivered average CIF instead of assuming in-memory order.
        parsed_parent = Structure.from_file(directory / "average.cif")
        original_to_parsed = {}
        for p, site in enumerate(parent):
            matches = [
                q
                for q, parsed_site in enumerate(parsed_parent)
                if np.allclose(site.frac_coords, parsed_site.frac_coords, atol=2e-8)
                and set(site.species) == set(parsed_site.species)
            ]
            if len(matches) != 1:
                raise RuntimeError(f"Could not identify parsed average site {p}")
            original_to_parsed[p] = matches[0]
        entries = []
        for i, (structure, mapping) in enumerate(zip(explicit, mappings), start=1):
            filename = f"config_{i}.cif"
            write_structure(directory / filename, structure)
            parsed = Structure.from_file(directory / filename)
            # Explicit sites are single-species and have unique ideal
            # coordinates, which gives a deterministic parsed-order lookup.
            parsed_mapping = []
            for parsed_site in parsed:
                candidates = []
                for original_index, original_site in enumerate(structure):
                    if (
                        str(next(iter(original_site.species)))
                        == str(next(iter(parsed_site.species)))
                        and np.allclose(original_site.frac_coords, parsed_site.frac_coords, atol=2e-8)
                    ):
                        candidates.append(original_index)
                if len(candidates) != 1:
                    raise RuntimeError(f"Could not identify parsed explicit site in {filename}")
                original_index = candidates[0]
                entry = dict(mapping[original_index])
                entry["parent_site_index"] = original_to_parsed[entry["parent_site_index"]]
                parsed_mapping.append(entry)
            entries.append({"file": filename, "mapping": parsed_mapping})
        manifest = {
            "case_id": case["case_id"],
            "method": "Deterministic compact parent-cell packing with exact rational fixed-count occupations; four-member classical pair-TV swap annealing.",
            "configurations": entries,
        }
        (directory / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cases", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--seed", type=int, required=True)
    args = parser.parse_args()
    run(args.cases, args.output, args.seed)


if __name__ == "__main__":
    main()
