#!/usr/bin/env python3
"""Deterministic crystal construction and joint finite-population SQS search.

No energies, source structures, machine learning, network access or model calls.
The supplied validator is imported only for final, read-only conformance checks.
"""
import argparse
from collections import Counter
from fractions import Fraction
import hashlib
import itertools
import json
from pathlib import Path
import warnings
import sys
from importlib.metadata import version

import numpy as np
import scipy
import spglib
from pymatgen.core import Lattice, Structure
from pymatgen.analysis.structure_matcher import StructureMatcher
from scipy.optimize import minimize


def rational_vector(v):
    return {e: Fraction(p) for e, p in v.items()}


def signature(v):
    return tuple(sorted((e, str(Fraction(p))) for e, p in v.items()))


def orbit_structure(group, lattice, species, coordinates):
    return Structure.from_spacegroup(group, lattice, species, coordinates).get_primitive_structure()


def spinel(a):
    # Explicit origin choice 2 is essential for the 8a/16d/32e multiplicities.
    s = orbit_structure('Fd-3m:2', Lattice.cubic(a), ['Li', 'Ti', 'O'],
                        [[.125]*3, [.5]*3, [.261]*3])
    assert Counter(x.specie.symbol for x in s) == {'Li': 2, 'Ti': 4, 'O': 8}
    return s


def pyrochlore(a, x):
    s = orbit_structure('Fd-3m:2', Lattice.cubic(a), ['Cs', 'Fe', 'F'],
                        [[.375]*3, [0]*3, [x, .125, .125]])
    assert Counter(t.specie.symbol for t in s) == {'Cs': 2, 'Fe': 4, 'F': 12}
    return s


def assign_roles(structure, case, roles):
    """Replace prototype placeholders by the exact, anonymous input vectors."""
    pools = {e: list(indices) for e, indices in roles.items()}
    vectors = []
    for site in structure:
        i = pools[site.specie.symbol].pop(0)
        vectors.append(rational_vector(case['occupancy_vectors'][i]))
    assert all(not p for p in pools.values())
    return structure.lattice.matrix, structure.frac_coords, vectors


def tetrahedron(center, bond, up, lattice):
    axis = 1 if up else -1
    cart = [[0, 0, axis*bond]]
    radius = np.sqrt(8/9)*bond
    for theta in [0, 2*np.pi/3, 4*np.pi/3]:
        cart.append([radius*np.cos(theta), radius*np.sin(theta), -axis*bond/3])
    return np.mod(np.array(center) + np.array(cart) @ np.linalg.inv(lattice), 1)


def pack_sulfate_cations(lattice, oxygen, centers):
    """Geometric ion packing around fixed SO4 units; not an energy potential.

    The dimensionless least-squares objective penalizes short O, S and cation
    contacts and mildly favors six O neighbors at ionic coordination distances.
    This is only a construction heuristic, with no physical force prediction.
    """
    lat = Lattice(lattice)
    minimum = np.array([2.65, 2.55, 2.55, 2.30])
    preferred = np.array([2.95, 2.80, 2.80, 2.55])

    def objective(x):
        cations = x.reshape(4, 3)
        do = lat.get_all_distances(cations, oxygen)
        ds = lat.get_all_distances(cations, centers)
        dc = lat.get_all_distances(cations, cations)
        np.fill_diagonal(dc, 100)
        nearest = np.sort(do, axis=1)[:, :6]
        return (200*np.square(np.maximum(minimum[:, None]-do, 0)).sum() +
                np.square(nearest-preferred[:, None]).sum() +
                100*np.square(np.maximum(3.2-ds, 0)).sum() +
                100*np.square(np.maximum(3.2-dc, 0)).sum())

    rng = np.random.default_rng(23017)
    best = None
    for trial in range(8):
        start = np.array([[0, 0, 0], [1/3, 2/3, .75], [2/3, 1/3, .25], [0, 0, .5]])
        start += rng.normal(0, .04 if trial < 4 else .15, (4, 3))
        result = minimize(objective, start.ravel(), method='BFGS',
                          options={'maxiter': 250, 'gtol': 1e-6})
        if best is None or result.fun < best.fun:
            best = result
    return np.mod(best.x.reshape(4, 3), 1)


def prototype(case):
    cid = case['case_id']
    v = [rational_vector(x) for x in case['occupancy_vectors']]
    n = len(v)
    if cid == 'dg-7a0deed2a916':
        s = orbit_structure(148, Lattice.hexagonal(5.18, 14.05), ['Li', 'Nb', 'O'],
                            [[0, 0, .355], [0, 0, .145], [.31, .025, .25]])
        a, f, v = assign_roles(s, case, {'Nb': [0, 1], 'Li': [2, 3], 'O': list(range(4, 10))})
        name = 'ilmenite-derived rhombohedral ABO3, two formula units'
    elif cid in ['dg-a21b6cbfd482', 'dg-c679d6499b6f', 'dg-7512a07d5476']:
        ac = {'dg-a21b6cbfd482': 6.46, 'dg-c679d6499b6f': 6.48, 'dg-7512a07d5476': 6.12}[cid]
        a = np.array([[0, ac/2, ac/2], [ac/2, 0, ac/2], [ac/2, ac/2, 0]])
        f = np.array([[0, 0, 0], [.25, .25, .25]])
        name = 'tetrahedral diamond/zinc-blende primitive cell'
    elif cid in ['dg-10a4a1127024', 'dg-1a9d895a7769']:
        s = pyrochlore(10.35 if cid == 'dg-10a4a1127024' else 10.55, .320)
        a, f, v = assign_roles(s, case, {'Cs': [0, 1], 'F': list(range(2, 14)), 'Fe': list(range(14, 18))})
        name = 'Cs-stuffed B2X6 pyrochlore, corner-sharing BX6 octahedra'
    elif cid in ['dg-110a5907032f', 'dg-6e909f481a1b']:
        ac = 4.02 if cid == 'dg-110a5907032f' else 4.06
        a = np.eye(3)*ac
        if cid == 'dg-110a5907032f':
            f = [[.5, .5, .5], [0, .5, .5], [.5, 0, .5], [.5, .5, 0], [0, 0, 0]]
        else:
            f = [[0, .5, .5], [.5, 0, .5], [.5, .5, 0], [.5, .5, .5], [0, 0, 0]]
        name = 'cubic ABX3 perovskite with BX6 octahedra'
    elif cid in ['dg-1463c3a1b1e1', 'dg-132bc149b23d', 'dg-1aeee09b68dd', 'dg-1da82e4b3cbf']:
        ac = {'dg-1463c3a1b1e1': 8.58, 'dg-132bc149b23d': 8.37,
              'dg-1aeee09b68dd': 8.30, 'dg-1da82e4b3cbf': 8.44}[cid]
        tetra, octa = ([4, 5], list(range(4))) if cid in ['dg-1463c3a1b1e1', 'dg-1aeee09b68dd'] else ([0, 1], list(range(2, 6)))
        a, f, v = assign_roles(spinel(ac), case, {'Li': tetra, 'Ti': octa, 'O': list(range(6, 14))})
        name = 'spinel AB2O4 primitive cell, tetrahedral A and octahedral B'
    elif cid == 'dg-1dae0aed0323':
        # Two X-As-X-As-X quintuple slabs and one X-As-X triple slab.
        # The thirteen triangular layers are close-packed in ABC registries;
        # the three slab boundaries have longer chalcogen/chalcogen gaps.
        # This is a constructed heterostructure, not a retrieved As-Te phase.
        increments = [1.35]*13
        increments[4], increments[9], increments[12] = 3.20, 3.20, 3.50
        height = sum(increments)
        a = Lattice.hexagonal(4.08, height).matrix
        z = np.concatenate([[0], np.cumsum(increments[:-1])])/height
        registry = [[0, 0], [1/3, 2/3], [2/3, 1/3]]
        layers = np.array([registry[i % 3]+[z[i]] for i in range(13)])
        arsenic = [1, 3, 6, 8, 11]
        mixed_anion, ordered_anion = [0, 4, 5, 12], [2, 7, 9, 10]
        f = layers[arsenic+mixed_anion+ordered_anion]
        name = 'ABC triangular-layer As-chalcogen quintuple/triple slab heterostructure'
    elif cid in ['dg-248816afabec', 'dg-26e4c83f2848']:
        layers = 1 if n == 3 else 2
        a = Lattice.hexagonal(4.10, 5.20*layers).matrix
        if layers == 1:
            f = [[0, 0, 0], [1/3, 2/3, .38], [2/3, 1/3, .62]]
        else:
            f = [[1/3, 2/3, .19], [2/3, 1/3, .31], [1/3, 2/3, .69],
                 [2/3, 1/3, .81], [0, 0, 0], [0, 0, .5]]
        name = 'buckled-honeycomb CaSi2/Zintl-derived layered structure'
    elif cid == 'dg-7f9186321f4f':
        a = np.diag([4.08, 4.08, 8.16])
        f = [[0, 0, 0], [0, 0, .5]]
        f += [[0, .5, .25], [.5, 0, .25], [.5, .5, 0],
              [0, .5, .75], [.5, 0, .75], [.5, .5, .5]]
        f += [[.5, .5, .25], [.5, .5, .75]]
        name = 'two-formula-unit tetragonal fluoride perovskite'
    elif cid in ['dg-b3dbf8da8df9', 'dg-278c7951f1ec']:
        ac, cc = (2.77, 4.48) if cid == 'dg-b3dbf8da8df9' else (2.75, 4.45)
        a = Lattice.hexagonal(ac, cc).matrix
        f = [[0, 0, 0], [2/3, 1/3, .5]]
        name = 'hexagonal close-packed substitutional metal alloy'
    elif cid == 'dg-12a6450a1de4':
        s = Structure(Lattice.hexagonal(3.13, 5.08), ['Si', 'Si', 'N', 'N'],
                      [[0, 0, 0], [2/3, 1/3, .5], [0, 0, .382], [2/3, 1/3, .882]])
        s.make_supercell([[1, -1, 0], [1, 2, 0], [0, 0, 1]])
        a, f, v = assign_roles(s, case, {'Si': list(range(6)), 'N': list(range(6, 12))})
        name = 'sqrt(3) basal wurtzite nitride, tetrahedral cations'
    elif cid == 'dg-1c33b431425b':
        s = orbit_structure('I41/a:2', Lattice.tetragonal(5.40, 12.10), ['K', 'Mo', 'O'],
                            [[0, .25, .625], [0, .25, .125], [.24, .10, .05]])
        a, f, v = assign_roles(s, case, {'K': [0, 1], 'Mo': [2, 3], 'O': list(range(4, 12))})
        name = 'scheelite-derived double molybdate with MoO4 tetrahedra'
    elif cid == 'dg-259ff66c565b':
        ac = 6.72
        a = np.array([[0, ac/2, ac/2], [ac/2, 0, ac/2], [ac/2, ac/2, 0]])
        f = [[.5, .5, .5], [.25, .25, .25], [.75, .75, .75], [0, 0, 0]]
        name = 'four-sublattice Heusler-derived intermetallic primitive cell'
    elif cid == 'dg-265860343303':
        ac = 5.18
        ap = np.array([[0, ac/2, ac/2], [ac/2, 0, ac/2], [ac/2, ac/2, 0]])
        s = Structure(ap, ['Zr', 'O', 'O'], [[0, 0, 0], [.25]*3, [.75]*3])
        s.make_supercell([2, 2, 2])
        cat = [i for i, t in enumerate(s) if t.specie.symbol == 'Zr']
        oxy = [i for i, t in enumerate(s) if t.specie.symbol == 'O']
        removed = cat[0]
        # Remove one cation and the tetrahedron of four closest anions;
        # this has the exact charge-balanced 7:12 delta-phase stoichiometry.
        close = sorted(oxy, key=lambda j: (round(s.get_distance(removed, j), 8), j))
        # Choose the four neighbors of one of the two tetrahedral orientations.
        around = close[:8]
        dr = s.frac_coords[around] - s.frac_coords[removed]
        dr -= np.rint(dr)
        xyz = dr @ s.lattice.matrix
        chosen = [around[k] for k in range(8) if np.prod(np.sign(xyz[k])) > 0]
        assert len(chosen) == 4
        keepo = [j for j in oxy if j not in chosen]
        keepc = [j for j in cat if j != removed]
        a = s.lattice.matrix
        f = s.frac_coords[keepo+keepc]
        name = 'ordered-vacancy fluorite derivative, 7 cations and 12 oxygens'
    elif cid == 'dg-8ceb105d29a1':
        a = np.diag([3.98, 3.98, 8.50])
        f = [[.5, .5, .25], [.5, .5, .75], [0, 0, .5], [0, 0, 0], [.5, 0, 0], [0, .5, 0]]
        name = 'layered Ba2CuO2X with CuO2 square planes and halide layers'
    elif cid == 'dg-15718311929c':
        a = Lattice.hexagonal(6.20, 8.20).matrix
        centers = [[1/3, 2/3, .24], [2/3, 1/3, .76]]
        oxygen = np.vstack([tetrahedron(centers[0], 1.48, True, a),
                             tetrahedron(centers[1], 1.48, False, a)])
        cations = pack_sulfate_cations(a, oxygen, centers)
        f = np.vstack([cations, oxygen, centers])
        name = 'hexagonal alkali sulfate, isolated SO4 tetrahedra and geometric cation packing'
    elif cid == 'dg-168ac374b270':
        s = orbit_structure(225, Lattice.cubic(10.25), ['Cs', 'Mo', 'Cl'],
                            [[.25]*3, [0]*3, [.235, 0, 0]])
        a, f, v = assign_roles(s, case, {'Cl': list(range(6)), 'Cs': [6, 7], 'Mo': [8]})
        name = 'K2PtCl6-type isolated mixed-ligand MoX6 octahedra'
    else:
        raise ValueError('No construction defined for ' + cid)
    assert len(f) == n == len(v), (cid, len(f), n)
    assert Counter(map(signature, v)) == Counter(map(signature, case['occupancy_vectors']))
    # Convert the lattice to the canonical CIF orientation before expansion.
    lattice = Lattice(a)
    a = Lattice.from_parameters(*lattice.abc, *lattice.angles).matrix
    return np.array(a), np.mod(np.array(f, dtype=float), 1), v, name


def write_cif(path, lattice, frac, vectors, title):
    """Plain P1 CIF; full coordinates and all occupancy components are explicit."""
    lat = Lattice(lattice)
    lines = ['data_' + title.replace('-', '_'), "_symmetry_space_group_name_H-M 'P 1'",
             '_symmetry_Int_Tables_number 1']
    for tag, val in zip(['a', 'b', 'c'], lat.abc):
        lines.append(f'_cell_length_{tag} {val:.12f}')
    for tag, val in zip(['alpha', 'beta', 'gamma'], lat.angles):
        lines.append(f'_cell_angle_{tag} {val:.12f}')
    lines += ['loop_', '_symmetry_equiv_pos_as_xyz', "'x,y,z'", 'loop_',
              '_atom_site_label', '_atom_site_type_symbol', '_atom_site_fract_x',
              '_atom_site_fract_y', '_atom_site_fract_z', '_atom_site_occupancy']
    for i, (point, vector) in enumerate(zip(frac, vectors)):
        for element, occupancy in sorted(vector.items()):
            lines.append(f'{element}{i+1} {element} ' + ' '.join(f'{x % 1:.12f}' for x in point)
                         + f' {float(occupancy):.12f}')
    path.write_text('\n'.join(lines) + '\n')


def roundtrip_parent(path, case):
    s = Structure.from_file(path)
    remaining = list(case['occupancy_vectors'])
    vectors = []
    for site in s:
        parsed = {e.symbol: float(p) for e, p in site.species.items()}
        j = next(i for i, v in enumerate(remaining) if set(v) == set(parsed) and
                 all(abs(float(Fraction(v[e]))-parsed[e]) < 5e-7 for e in v))
        vectors.append(rational_vector(remaining.pop(j)))
    assert not remaining
    return s.lattice.matrix, s.frac_coords, vectors


def cosets(matrix):
    m = int(round(abs(np.linalg.det(matrix))))
    if np.array_equal(matrix, np.diag(np.diag(matrix))) and np.all(np.diag(matrix) > 0):
        return list(itertools.product(*(range(int(k)) for k in np.diag(matrix))))
    inv = np.linalg.inv(matrix)
    result, seen = [], set()
    radius = 0
    while len(result) < m:
        for t in itertools.product(range(-radius, radius+1), repeat=3):
            key = tuple(np.round(np.mod(np.array(t) @ inv, 1), 9))
            if key not in seen:
                seen.add(key)
                result.append(t)
                if len(result) == m:
                    return result
        radius += 1
    return result


class OccupationProblem:
    """Exact-count occupation variables and the declared ideal-site pair graph."""
    def __init__(self, a, frac, vectors, matrix):
        self.a, self.vectors = a, vectors
        self.offsets = cosets(matrix)
        self.m = len(self.offsets)
        self.cell = matrix @ a
        self.mapping = [{'parent_site_index': p, 'cell_offset': list(off)}
                        for p in range(len(vectors)) for off in self.offsets]
        self.anchors = np.mod(np.array([(frac[r['parent_site_index']] + r['cell_offset']) @ np.linalg.inv(matrix)
                                       for r in self.mapping]), 1)
        self.mixed_full = [i for i, r in enumerate(self.mapping) if len(vectors[r['parent_site_index']]) > 1]
        self.parents = np.array([self.mapping[i]['parent_site_index'] for i in self.mixed_full])
        self.elements = sorted(set(e for p in self.parents for e in vectors[p]))
        self.k = len(self.elements)
        self.code = {e: i for i, e in enumerate(self.elements)}
        self.blocks = [np.flatnonzero(self.parents == p) for p in sorted(set(self.parents))]
        self.templates = []
        for block in self.blocks:
            vector = vectors[self.parents[block[0]]]
            labels = []
            for e, p in sorted(vector.items()):
                count = p*self.m
                assert count.denominator == 1
                labels.extend([self.code[e]]*int(count))
            assert len(labels) == self.m
            self.templates.append(np.array(labels, dtype=np.int16))
        self.build_graph()
        self.permutations = self.symmetry_permutations() if len(self.parents) <= 20 else None
        self.canonical_cache = {}

    def symmetry_permutations(self):
        types = {key: i+1 for i, key in enumerate(sorted(set(map(signature, self.vectors))))}
        numbers = [types[signature(self.vectors[r['parent_site_index']])] for r in self.mapping]
        symmetry = spglib.get_symmetry((self.cell, self.anchors, numbers), symprec=1e-5)
        mixed = self.anchors[self.mixed_full]
        permutations = []
        for rotation, translation in zip(symmetry['rotations'], symmetry['translations']):
            transformed = np.mod(mixed @ rotation.T + translation, 1)
            delta = transformed[:, None, :] - mixed[None, :, :]
            delta -= np.rint(delta)
            d = np.linalg.norm(delta @ self.cell, axis=-1)
            if d.min(axis=1).max() < 1e-4:
                permutations.append(d.argmin(axis=1))
        return np.unique(permutations, axis=0)

    def canonical(self, labels):
        key = labels.tobytes()
        if key not in self.canonical_cache:
            self.canonical_cache[key] = min(row.tobytes() for row in labels[self.permutations])
        return self.canonical_cache[key]

    def build_graph(self):
        f = self.anchors[self.mixed_full]
        limits = np.ceil(6*np.linalg.norm(np.linalg.inv(self.cell), axis=0)+1).astype(int)
        pair_list = []
        for image in itertools.product(*(range(-int(k), int(k)+1) for k in limits)):
            d = np.linalg.norm((f[:, None, :]-f[None, :, :]+image) @ self.cell, axis=-1)
            mask = (d > 1e-8) & (d <= 6+1e-8)
            np.fill_diagonal(mask, False)
            for i, j in np.argwhere(mask):
                distance = round(round(float(d[i, j]), 8), 3)
                if round(float(d[i, j]), 8) <= 6:
                    pair_list.append((distance, int(i), int(j)))
        self.shells = sorted(set(t[0] for t in pair_list))[:3]
        groups, edges, expected = {}, Counter(), []
        for distance, i, j in pair_list:
            if distance not in self.shells:
                continue
            pi, pj = int(self.parents[i]), int(self.parents[j])
            vi, vj = self.vectors[pi], self.vectors[pj]
            key = (distance, signature(vi), signature(vj))
            if key not in groups:
                groups[key] = len(groups)
                expected.append(np.zeros((self.k, self.k)))
            g = groups[key]
            edges[g, i, j] += 1
            for x, px in vi.items():
                for y, py in vj.items():
                    q = ((self.m*px)*(self.m*py-int(x == y))/(self.m*(self.m-1))
                         if pi == pj else px*py)
                    expected[g][self.code[x], self.code[y]] += float(q)
        assert groups, 'No informative mixed-mixed pairs within 6 A'
        self.ng = len(groups)
        self.edges = np.array(list(edges), dtype=int)
        self.weights = np.array(list(edges.values()), dtype=float)
        self.g, self.i, self.j = self.edges.T
        self.edge_counts = np.bincount(self.g, weights=self.weights, minlength=self.ng)
        self.expected = np.array(expected)
        self.target = self.expected.ravel()*4
        self.normalization = np.repeat(self.edge_counts*4, self.k*self.k)
        self.adj = [np.flatnonzero((self.i == p) | (self.j == p)) for p in range(len(self.parents))]
        self.swap_pairs = []
        for block in self.blocks:
            for x, y in itertools.combinations(block, 2):
                self.swap_pairs.append((x, y, np.union1d(self.adj[x], self.adj[y])))

    def histogram(self, assignments):
        counts = np.zeros(self.ng*self.k*self.k)
        for labels in assignments:
            bins = self.g*self.k*self.k + labels[self.i]*self.k + labels[self.j]
            counts += np.bincount(bins, weights=self.weights, minlength=len(counts))
        return counts

    def statistics(self, counts):
        residual = (counts-self.target)/self.normalization
        tv = .5*np.abs(residual).reshape(self.ng, -1).sum(axis=1)
        return float(tv.mean()), float(tv.max())

    def loss(self, counts):
        residual = (counts-self.target)/self.normalization
        tv = .5*np.abs(residual).reshape(self.ng, -1).sum(axis=1)
        return float(np.square(residual).sum() + 5*np.maximum(tv-.16, 0).sum() +
                     5*max(tv.mean()-.042, 0))

    def solve(self, rng, max_steps=90000):
        assignments = np.zeros((4, len(self.parents)), dtype=np.int16)
        canons = []
        for c in range(4):
            for trial in range(5000):
                for block, template in zip(self.blocks, self.templates):
                    assignments[c, block] = rng.permutation(template)
                canon = self.canonical(assignments[c]) if self.permutations is not None else None
                if canon is None or canon not in canons:
                    canons.append(canon)
                    break
            else:
                raise RuntimeError('Cannot find four symmetry-inequivalent occupations')
        counts = self.histogram(assignments)
        current = self.loss(counts)
        best, best_value = assignments.copy(), current
        proposals = rng.integers(0, len(self.swap_pairs), max_steps)
        configs = rng.integers(0, 4, max_steps)
        uniforms = rng.random(max_steps)
        for step, (proposal, c) in enumerate(zip(proposals, configs)):
            labels = assignments[c]
            x, y, affected = self.swap_pairs[proposal]
            if labels[x] == labels[y]:
                continue
            g, i, j = self.g[affected], self.i[affected], self.j[affected]
            old_bins = g*self.k*self.k + labels[i]*self.k + labels[j]
            labels[x], labels[y] = labels[y], labels[x]
            new_bins = g*self.k*self.k + labels[i]*self.k + labels[j]
            delta = np.bincount(new_bins, weights=self.weights[affected], minlength=len(counts)) - \
                    np.bincount(old_bins, weights=self.weights[affected], minlength=len(counts))
            candidate = counts + delta
            value = self.loss(candidate)
            # Small systems are explicitly constrained to distinct space-group orbits.
            temperature = .006*(.00002/.006)**(step/max_steps)
            accept = value <= current or uniforms[step] < np.exp(min(0, (current-value)/temperature))
            canon = None
            if accept and self.permutations is not None:
                canon = self.canonical(labels)
                accept = all(c == k or canon != previous for k, previous in enumerate(canons))
            if accept:
                counts, current = candidate, value
                if self.permutations is not None:
                    canons[c] = canon
                if value < best_value-1e-14:
                    best, best_value = assignments.copy(), value
                mean, maximum = self.statistics(counts)
                if step > 1500 and mean <= .038 and maximum <= .16:
                    return assignments.copy(), {'steps': step+1, 'mean_tv': mean, 'max_tv': maximum}
            else:
                labels[x], labels[y] = labels[y], labels[x]
        mean, maximum = self.statistics(self.histogram(best))
        return best, {'steps': max_steps, 'mean_tv': mean, 'max_tv': maximum}


def generate_case(case, output, seed):
    directory = output/case['case_id']
    directory.mkdir(parents=True, exist_ok=True)
    a, f, vectors, name = prototype(case)
    write_cif(directory/'average.cif', a, f, vectors, case['case_id']+'_average')
    a, f, vectors = roundtrip_parent(directory/'average.cif', case)
    matrix = np.array(case['supercell_matrix'], dtype=int)
    problem = OccupationProblem(a, f, vectors, matrix)
    local_seed = int.from_bytes(hashlib.sha256(f"{seed}:{case['case_id']}".encode()).digest()[:8], 'little')
    rng = np.random.default_rng(local_seed)
    matcher = StructureMatcher(ltol=.01, stol=.1, angle_tol=1, primitive_cell=False,
                               scale=False, attempt_supercell=False)
    for attempt in range(12):
        assignments, diagnostics = problem.solve(rng, max_steps=90000 if attempt < 4 else 240000)
        entries, structures = [], []
        for c, labels in enumerate(assignments):
            species = [next(iter(vectors[r['parent_site_index']])) for r in problem.mapping]
            for index, label in zip(problem.mixed_full, labels):
                species[index] = problem.elements[label]
            positions = problem.anchors.copy()
            filename = f'config_{c+1}.cif'
            write_cif(directory/filename, problem.cell, positions, [{e: 1} for e in species],
                      case['case_id']+f'_config_{c+1}')
            parsed = Structure.from_file(directory/filename)
            d = problem.anchors[None, :, :]-parsed.frac_coords[:, None, :]
            d -= np.rint(d)
            distances = np.linalg.norm(d @ problem.cell, axis=-1)
            permutation = distances.argmin(axis=1)
            assert distances.min(axis=1).max() < 1e-6
            assert len(set(permutation)) == len(species)
            assert all(parsed[i].specie.symbol == species[j] for i, j in enumerate(permutation))
            entries.append({'file': filename, 'mapping': [problem.mapping[j] for j in permutation]})
            structures.append(parsed)
        duplicates = [(i+1, j+1) for i, j in itertools.combinations(range(4), 2)
                      if matcher.fit(structures[i], structures[j])]
        if not duplicates and diagnostics['mean_tv'] <= .05+1e-10 and diagnostics['max_tv'] <= .2+1e-10:
            break
        print(f"  retry {attempt+1}: {diagnostics}, duplicates={duplicates}", flush=True)
    else:
        raise RuntimeError('Occupation search failed for '+case['case_id'])
    manifest = {'case_id': case['case_id'], 'method': name+'; joint exact-count four-member occupation annealing',
                'seed': seed, 'case_seed': local_seed, 'supercell_matrix': matrix.tolist(),
                'supercell_multiplier': problem.m, 'prototype': name,
                'occupation_search': dict(diagnostics, attempt=attempt+1, shells_A=problem.shells,
                                          informative_groups=problem.ng),
                'physics_computed': False, 'configurations': entries}
    manifest['cif_sha256'] = {filename: hashlib.sha256((directory/filename).read_bytes()).hexdigest()
                              for filename in ['average.cif']+[entry['file'] for entry in entries]}
    (directory/'manifest.json').write_text(json.dumps(manifest, indent=2)+'\n')
    print(f"{case['case_id']}: {len(f)} -> {len(problem.mapping)} sites; "
          f"mean TV={diagnostics['mean_tv']:.6f}, max TV={diagnostics['max_tv']:.6f}, unique=4", flush=True)
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cases', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--seed', type=int, default=20261220)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    cases = json.loads(args.cases.read_text())['cases']
    manifests = []
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        for case in cases:
            manifests.append(generate_case(case, args.output, args.seed))
    # Verify the delivered, parsed files using the supplied immutable validator.
    from validate_preview import validate_case
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        reports = [validate_case(case, args.output)[0] for case in cases]
    passed = sum(report['pass'] for report in reports)
    validation = {'cases_total': len(cases), 'cases_passed': passed,
                  'physics_computed': False, 'cases': reports}
    (args.output/'generation_validation.json').write_text(json.dumps(validation, indent=2)+'\n')
    summary = {'seed': args.seed, 'cases': [m['case_id'] for m in manifests], 'cases_total': len(cases),
               'configurations_total': sum(len(m['configurations']) for m in manifests),
               'physics_computed': False, 'transparent_cases_passed': passed,
               'cases_sha256': hashlib.sha256(args.cases.read_bytes()).hexdigest(),
               'generator_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
               'dependencies': {'python': sys.version.split()[0], 'numpy': np.__version__,
                                'scipy': scipy.__version__, 'spglib': spglib.__version__,
                                'pymatgen': version('pymatgen')}}
    (args.output/'generation_summary.json').write_text(json.dumps(summary, indent=2)+'\n')
    print(f'Transparent validation: {passed}/{len(cases)} cases; physics not computed.', flush=True)
    if passed != len(cases):
        raise RuntimeError('See generation_validation.json for structural/disorder failures')


if __name__ == '__main__':
    main()
