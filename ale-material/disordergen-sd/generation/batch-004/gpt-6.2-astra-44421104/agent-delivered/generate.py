"""Construct the 25 crystal parents and search for four fixed-count decorations."""
import argparse
import itertools
import json
import math
from collections import Counter
from fractions import Fraction
from pathlib import Path

import numpy as np
import spglib
from pymatgen.analysis.structure_matcher import StructureMatcher
from pymatgen.core import Lattice, Structure
from scipy.optimize import minimize

FCC = (np.ones((3, 3)) - np.eye(3)) / 2
ORIGIN = [0, 0, 0]
HALF = [.5, .5, .5]


def wrap(f):
    v = np.round(np.asarray(f) % 1, 12)
    return v % 1


def hexcell(a, c):
    return np.array([[a, 0, 0], [-a / 2, a * math.sqrt(3) / 2, 0], [0, 0, c]])


def orbit(hall, position, transform):
    ops = spglib.get_symmetry_from_database(hall)
    conv = ops['rotations'] @ position + ops['translations']
    return np.unique(wrap(conv @ np.linalg.inv(transform)), axis=0)


def f_orbit(pos):
    return orbit(526, pos, FCC)  # Fd-3m, origin choice 2


def spinel(key):
    # The coordinate groups below are placed in the case's vector order.
    a, u, order = {
        '1463': (8.55, .2605, 'BAO'),
        '132b': (8.37, .2555, 'ABO'),
        '1aee': (8.30, .258, 'BAO'),
        '1da8': (8.43, .259, 'ABO')
    }[key]
    sites = {'A': f_orbit([.125]*3), 'B': f_orbit(HALF), 'O': f_orbit([u]*3)}
    if key == '132b':
        # Give Li its octahedral environment and put half the Fe/Zn
        # parents on the tetrahedral sublattice.
        return FCC*a, np.vstack([sites['B'][:2], sites['A'], sites['B'][2:], sites['O']]), 'spinel'
    return FCC*a, np.vstack([sites[g] for g in order]), 'spinel'


def pyrochlore(key):
    a, x = (10.46, .320) if key == '10a4' else (10.40, .319)
    return (FCC*a, np.vstack([f_orbit([.375]*3), f_orbit([x, .125, .125]),
                               f_orbit(ORIGIN)]), 'beta-pyrochlore')


def ilmenite():
    p = np.array([[2, 1, 1], [-1, 1, 1], [-1, -2, 1]]) / 3
    x, y, z = .315, .025, .246
    o = np.array([[x,y,z], [-y,x-y,z], [y-x,-x,z]])
    sites = [[0,0,.147], [0,0,-.147], [0,0,.355], [0,0,-.355], *o, *-o]
    return p @ hexcell(5.14, 13.94), sites @ np.linalg.inv(p), 'ilmenite'


def ribbon():
    # Five parallel zigzag As-X chains. Each As has a third ligand, either
    # a cross-link between adjacent chains or a terminal halogen/chalcogen.
    cell = np.diag([4.03, 21.85, 5.80])
    y = [0., 3.88, 8.35, 12.23, 17.20]
    sign = np.array([1,1,-1,-1,1])
    x = np.array([0.,0.,2.015,2.015,2.015])
    centers = np.column_stack([x, y, np.zeros(5)])
    zigzag = centers + np.column_stack([np.full(5,2.015), np.zeros(5), 1.78*sign])
    link1 = [0.,1.94,-1.79]
    link2 = [2.015,10.29,1.79]
    terminal = centers[4] + [0.,2.21,-1.34]
    mixed = [terminal, zigzag[0], zigzag[2], zigzag[4]]
    pure = [link1, link2, zigzag[1], zigzag[3]]
    return cell, np.vstack([centers, mixed, pure]) @ np.linalg.inv(cell), 'cross-linked arsenic telluride chains'


def fluorite():
    # Index-seven trigonal repeat of the fcc cation net. Remove opposite
    # tetrahedral anions about one Zr to obtain a vacancy-ordered derivative.
    p = np.array([[2,-1,0],[0,2,-1],[-1,0,2]])
    inv = np.linalg.inv(p)
    sites = np.unique(wrap(np.array(list(itertools.product(range(7), repeat=3))) @ inv), axis=0)
    shifts = np.array([.25]*3) @ inv
    oxygen = np.vstack([sites[1:] + shifts, sites[1:] - shifts])
    return p @ (5.18*FCC), np.vstack([oxygen, sites[1:], sites[:1]]), 'ordered-vacancy fluorite'


def sulfate():
    cell = hexcell(5.67, 7.39)
    s = np.array([1/3, 2/3, .285])
    bond = 1.48
    # Basal ligands point toward the three adjacent columns of axial cations.
    basal_xy = -np.array([0., 1.])
    theta = [2*np.pi*k/3 for k in range(3)]
    basal = [[-np.sin(t)*basal_xy[1]*np.sqrt(8)/3,
              np.cos(t)*basal_xy[1]*np.sqrt(8)/3, -1/3] for t in theta]
    o = s + (bond*np.array([[0, 0, 1], *basal])) @ np.linalg.inv(cell)
    m = np.array([-1/3,-2/3,.153])
    return cell, np.vstack([[0,0,.5], m, -m, ORIGIN, o, -o, s, -s]), 'trigonal double sulfate'


def prototype(case):
    key = case['case_id'][3:7]
    if key in ('1463','132b','1aee','1da8'):
        return spinel(key)
    if key in ('10a4','1a9d'):
        return pyrochlore(key)
    if key == '7a0d':
        return ilmenite()
    if key in ('a21b','c679','7512'):
        a = {'a21b':6.46, 'c679':6.48, '7512':6.16}[key]
        return a*FCC, [ORIGIN,[.25]*3], 'tetrahedral zinc-blende net'
    if key in ('110a','6e90'):
        # A at the body center, B at the corner, X on edges.
        x = np.eye(3)/2
        if key == '110a':
            return np.diag([3.975,3.975,4.16]), [ORIGIN,*x,HALF], 'fluoroperovskite'
        return 4.055*np.eye(3), [*x,ORIGIN,HALF], 'oxynitride perovskite'
    if key == '1dae':
        return ribbon()
    if key in ('2488','26e4'):
        cell = hexcell(4.04 if key=='2488' else 4.055, 4.50 if key=='2488' else 9.02)
        if key == '2488':
            return cell, [ORIGIN,[1/3,2/3,.56],[2/3,1/3,.44]], 'buckled AlB2 net'
        return cell, [[1/3,2/3,.283],[2/3,1/3,.217],[2/3,1/3,.783],
                      [1/3,2/3,.717],ORIGIN,[0,0,.5]], 'alternating buckled honeycomb slabs'
    if key == '7f91':
        p = 2*FCC
        conv = [[.5,.5,.5],[1.5,.5,.5], *(.5*np.eye(3)), *(-.5*np.eye(3)), ORIGIN,[1,0,0]]
        return 4.065*p, conv @ np.linalg.inv(p), 'doubled fluoride perovskite'
    if key in ('b3db','278c'):
        a,c = (2.785,4.475) if key=='b3db' else (2.76,4.48)
        return hexcell(a,c), [ORIGIN,[2/3,1/3,.5]], 'hexagonal close-packed alloy'
    if key == '12a6':
        stacking = [(0,0),(1/3,2/3),(2/3,1/3),(0,0),(2/3,1/3),(1/3,2/3)]
        cat = np.array([[*xy,k/6] for k,xy in enumerate(stacking)])
        return hexcell(3.13,15.30), np.vstack([cat,cat+[0,0,.75/6]]), '6H tetrahedral nitride'
    if key == '1c33':
        p = np.array([[1,0,0],[0,1,0],[.5,.5,.5]])
        sites = np.vstack([orbit(365, v, p) for v in [[0,.25,.625], [0,.25,.125], [.243,.102,.040]]])
        return p @ np.diag([5.33,5.33,11.78]), sites, 'A-site ordered scheelite'
    if key == '259f':
        return 6.65*FCC, [HALF,[.25]*3,[.75]*3,ORIGIN], 'full-Heusler net'
    if key == '2658':
        return fluorite()
    if key == '8ceb':
        # Adjacent CuO2 layers have a half-diagonal registry shift. Halide
        # sits between barium sheets, with four nearer in-plane Ba neighbors.
        a,c = 4.01, 10.34
        cell = np.array([[a,0,0],[0,a,0],[a/2,a/2,c]])
        cart = np.array([[.5,.5,.205],[.5,.5,-.205],[.5,0,.5],ORIGIN,[.5,0,0],[0,.5,0]]) @ np.diag([a,a,c])
        return cell, cart @ np.linalg.inv(cell), 'layered copper oxyhalide'
    if key == '1571':
        return sulfate()
    if key == '168a':
        x = .231
        return 10.28*FCC, np.vstack([x*np.eye(3),-x*np.eye(3),[.25]*3,[.75]*3,ORIGIN]) @ np.linalg.inv(FCC), 'isolated Mo octahedra in K2PtCl6 net'
    raise ValueError(f'Unknown prototype for {case["case_id"]}')


def write_cif(path, lattice, frac, vectors):
    totals = Counter()
    for v in vectors:
        totals.update({e:Fraction(n) for e,n in v.items()})
    formula = ' '.join(f'{e}{float(n):.12g}' for e,n in sorted(totals.items()))
    lines = [f'data_{path.stem}', "_symmetry_space_group_name_H-M 'P 1'",
             f"_chemical_formula_sum '{formula}'",
             '_symmetry_Int_Tables_number 1']
    for name, value in zip(('length_a','length_b','length_c','angle_alpha','angle_beta','angle_gamma'),
                           lattice.parameters, strict=True):
        lines.append(f'_cell_{name} {value:.12f}')
    lines += ['loop_', '_symmetry_equiv_pos_as_xyz', "'x,y,z'", 'loop_',
              '_atom_site_label','_atom_site_type_symbol','_atom_site_fract_x',
              '_atom_site_fract_y','_atom_site_fract_z','_atom_site_occupancy']
    for i, (f, v) in enumerate(zip(wrap(frac), vectors, strict=True)):
        coords = ' '.join(f'{k:.12f}' for k in f)
        for el, amount in v.items():
            lines.append(f'{el}{i+1} {el} {coords} {float(Fraction(amount)):.12f}')
    path.write_text('\n'.join(lines)+'\n')


def match_positions(lattice, source, target):
    distances = lattice.get_all_distances(source, target)
    idx = distances.argmin(axis=1)
    if len(set(idx)) != len(target) or np.max(distances[np.arange(len(idx)), idx]) > .01:
        raise ValueError('CIF coordinate correspondence failed')
    return idx


def pair_graph(struct, parent, counts, m):
    """Return directed edge indices, a group index and the exact-count target."""
    a, b, _, dist = struct.get_neighbor_list(6.0+1e-8)
    mixed = np.count_nonzero(counts, axis=1) > 1
    keep = (a!=b) & mixed[parent[a]] & mixed[parent[b]] & (np.round(dist,8)<=6.)
    a,b,d = a[keep],b[keep],np.round(np.round(dist[keep],8),3)
    shells = np.unique(d)[:3]
    if not len(shells):
        raise ValueError('No informative occupation pairs')
    keep = np.isin(d,shells)
    a,b,d = a[keep],b[keep],d[keep]
    groups, g = np.unique(np.column_stack([d,counts[parent[a]],counts[parent[b]]]), axis=0, return_inverse=True)
    ne = counts.shape[1]
    expected = np.zeros((len(groups), ne, ne))
    size = np.bincount(g)
    for i,j,k in zip(parent[a],parent[b],g):
        pairs = np.outer(counts[i], counts[j])
        expected[k] += (pairs-np.diag(counts[i]))/(m*(m-1)) if i==j else pairs/m**2
    return a, b, g, expected.reshape(len(groups), -1)/size[:,None], size


def sym_permutations(struct, parent, counts, mixed):
    # Only need permutations of the mixed sites. Ordered environment is present
    # during symmetry detection so rotations respect the whole parent motif.
    _, types = np.unique(counts[parent], axis=0, return_inverse=True)
    f = struct.frac_coords
    ops = spglib.get_symmetry((struct.lattice.matrix, f, types+1), symprec=1e-5)
    lookup = {tuple(wrap(x).round(6)%1): k for k,x in enumerate(f[mixed])}
    perms = []
    for r,t in zip(ops['rotations'], ops['translations']):
        transformed = np.round(wrap(f[mixed] @ r.T + t),6)%1
        perms.append([lookup[tuple(x)] for x in transformed])
    return np.unique(perms,axis=0)


def charge_preference(case, struct, species, counts, parent):
    # Rank occupations by variance of nearest-shell formal charge sums about
    # counterions. Centers of different single-parent environments are independent.
    nominal = {'O':-2,'F':-1,'N':-3,'Cl':-1,'Br':-1,'I':-1,'Li':1,'K':1,'Na':1,'Cs':1,
               'Ba':2,'Sr':2,'Fe':3,'Mn':2,'V':3,'Mg':2,'Zn':2,'Cu':2,'Nb':5,
               'Mo':6,'Zr':4,'Al':3,'Si':4,'Ti':4,'Ga':3,'Y':3,'S':6}
    if case['case_id'].startswith('dg-10a4'):
        nominal['Fe'] = 2
    if case['case_id'].startswith('dg-1463'):
        nominal['V'] = 4
    if not (set(species)<=nominal.keys() and any(nominal[e]<0 for e in species)):
        return lambda _: 0.
    q = np.array([nominal[e] for e in species])
    mean = counts @ q / counts.sum(axis=1)
    a,b,_,d = struct.get_neighbor_list(4.1)
    mask = mean[parent[a]]*mean[parent[b]] < 0
    a,b,d = a[mask],b[mask],d[mask]
    nearest = np.full(len(struct),np.inf)
    np.minimum.at(nearest,a,d)
    keep = (d<1.24*nearest[a]) & (np.count_nonzero(counts[parent[b]],axis=1)>1)
    a,b = a[keep],b[keep]
    predicted = np.bincount(a,weights=mean[parent[b]], minlength=len(struct))
    def cost(labels):
        error = np.bincount(a,weights=q[labels[b]],minlength=len(struct))-predicted
        return float(np.mean(error**2))
    return cost


def occupation_pool(case, struct, parent, counts, m, rng, species):
    a,b,g,target,size = pair_graph(struct, parent, counts, m)
    ng, ncat = target.shape
    ne = counts.shape[1]
    mixed = np.flatnonzero(np.count_nonzero(counts[parent],axis=1)>1)
    perms = sym_permutations(struct,parent,counts,mixed)
    base = np.vstack([np.repeat(np.arange(ne),row) for row in counts])
    score_charge = charge_preference(case,struct,species,counts,parent)
    patterns, histograms, penalties = [], [], []
    seen = set()
    possibilities = math.prod(math.factorial(m)//math.prod(math.factorial(int(x)) for x in row) for row in counts)
    attempts = min(3600, max(400, possibilities*5))
    for _ in range(attempts):
        labels = rng.permuted(base,axis=1).ravel()
        # At <=96 atoms a row of byte labels is a compact orbit representative.
        orbit_labels = np.ascontiguousarray(labels[mixed][perms], dtype=np.uint8)
        key = min(row.tobytes() for row in orbit_labels)
        if key in seen:
            continue
        seen.add(key)
        n = np.bincount(g*ncat + labels[a]*ne + labels[b], minlength=ng*ncat)
        histograms.append(n.reshape(ng,ncat)/size[:,None])
        patterns.append(labels)
        penalties.append(score_charge(labels))
        if len(patterns)>=1100:
            break
    if len(patterns)<4:
        raise ValueError(f'Only {len(patterns)} distinct decorations')
    return np.array(patterns), np.array(histograms), target, np.array(penalties)


def quartet(hist, target, penalty, rng, exclude):
    # Discrete coordinate descent with random restarts. The chemistry tie
    # breaker is bounded so a low charge variance cannot override either gate.
    penalty = penalty / max(1.,np.max(penalty))
    best = None
    best_cost = np.inf
    for _ in range(36):
        idx = rng.choice(len(hist),4,replace=False)
        for sweep in range(6):
            old = idx.copy()
            for k in rng.permutation(4):
                other = np.delete(idx,k)
                residual = (hist + hist[other].sum(axis=0))/4 - target
                tv = .5*np.abs(residual).sum(axis=2)
                mean, peak = tv.mean(axis=1), tv.max(axis=1)
                scores = (mean+.10*peak+.006*(penalty+penalty[other].sum())/4
                          + 15*np.maximum(0,mean-.05) + 10*np.maximum(0,peak-.2))
                scores[other] = np.inf
                for j in other:
                    if int(j) in exclude:
                        scores[list(exclude[int(j)])] = np.inf
                idx[k] = np.argmin(scores)
                cost = scores[idx[k]]
            if np.array_equal(idx,old):
                break
        if cost<best_cost:
            best_cost,best = cost,idx.copy()
        if best_cost<1e-8:
            break
    return best


# Relative local sizes in Angstroms used for spring rest-length shifts.
# These are geometry priors, with separate scale choices for different nets.
SIZE = {
    '7a0d': {'Fe':.65,'Nb':.64,'Li':.76,'Mn':.83},
    'a21b': {'Hg':1.47,'Te':1.35}, 'c679': {'In':1.45,'Sb':1.37},
    '10a4': {'Fe':.76,'V':.66}, '1a9d': {'Zn':.74,'Mo':.60,'O':1.38,'F':1.31},
    '110a': {'Mg':.72,'Cu':.73}, '1463': {'Mn':.80,'V':.65},
    '1dae': {'I':1.38,'Te':1.35}, '2488': {'Zn':1.31,'Si':1.17},
    '6e90': {'N':1.46,'O':1.38}, '7f91': {'Ba':1.61,'K':1.64,'Li':.76,'Zn':.74},
    'b3db': {'Pt':1.388,'Re':1.374}, '12a6': {'Al':.39,'Si':.26,'Li':.59},
    '132b': {'Fe':.65,'Li':.76,'Zn':.74}, '1aee': {'Cu':.73,'Ga':.62},
    '1c33': {'Mg':.89,'Zr':.84}, '259f': {'Li':1.52,'Mg':1.59},
    '2658': {'Y':1.00,'Zr':.81}, '7512': {'Cu':.60,'Zn':.60,'In':.80},
    '8ceb': {'Br':1.96,'I':2.20}, '1571': {'Na':1.18,'K':1.51},
    '168a': {'Cl':1.81,'N':1.25}, '1da8': {'Ti':.605,'Mg':.72},
    '26e4': {'Al':1.26,'Si':1.17}, '278c': {'Mo':1.37,'Rh':1.345,'Pd':1.375}
}


def shuffles(case, struct, parent, counts, species, labels):
    """Minimize a short-range central-force spring objective in a fixed cell."""
    key = case['case_id'][3:7]
    r = np.array([SIZE[key].get(e, 0.) for e in species])
    dr = r[labels] - (counts @ r / counts.sum(axis=1))[parent]
    a,b,image,d = struct.get_neighbor_list(5.2)
    keep = a<b  # one orientation, including multiple periodic bonds
    a,b,image,d = a[keep],b[keep],image[keep],d[keep]
    v = (struct.frac_coords[b]+image-struct.frac_coords[a]) @ struct.lattice.matrix
    near = np.full(len(struct), np.inf)
    np.minimum.at(near, a, d)
    np.minimum.at(near, b, d)
    scale = d/np.maximum(near[a],near[b])
    k = np.exp(-5*np.maximum(0.,scale-1.08)) * (2.4/d)**2
    # A softer second shell gives transverse restoring forces and prevents
    # unphysical sliding. Springs relax the first-shell size mismatch most.
    target = d + (dr[a]+dr[b])*np.exp(-3*np.maximum(0.,scale-1.12))
    symbols = np.array(species)[labels]
    if key == '2658':
        # The vacancy pair creates a six-coordinate Zr and six
        # seven-coordinate mixed parents with different preferred distances.
        cx = np.where(symbols[a]=='O',b,a)
        bond = (d<2.5) & ((symbols[a]=='O') ^ (symbols[b]=='O'))
        coordinated = np.bincount(cx[bond],minlength=len(struct))
        target[bond] = np.where(symbols[cx[bond]]=='Y',2.31,
                                np.where(coordinated[cx[bond]]==6,2.09,2.15))
    if key == '168a':
        is_mo = (symbols[a]=='Mo') | (symbols[b]=='Mo')
        if np.any(is_mo):
            nitrido = (symbols[a]=='N') | (symbols[b]=='N')
            target[is_mo & (d<2.7)] = np.where(nitrido,1.72,2.40)[is_mo & (d<2.7)]
            k[is_mo & (d<2.7)] *= 4.0
    if key == '110a':
        # Axisymmetric CuF6 elongation in the available one-column periodicity.
        active = (d<2.4) & ((symbols[a]=='Cu') | (symbols[b]=='Cu'))
        axial = np.abs(v @ struct.lattice.matrix[2])/struct.lattice.c > 1.5
        target[active] = np.where(axial,2.18,1.96)[active]
        mg = (d<2.4) & ((symbols[a]=='Mg') | (symbols[b]=='Mg'))
        target[mg] = 1.99
    if key == '1c33':
        for el, preferred, strength in [('K',2.84,.55),('Mg',2.23,.8),('Zr',2.21,.8),('Mo',1.78,4.0)]:
            bond = (((symbols[a]==el) & (symbols[b]=='O')) |
                    ((symbols[b]==el) & (symbols[a]=='O'))) & (scale<1.19)
            target[bond] = preferred
            k[bond] *= strength
    def objective(x):
        u = x.reshape(-1,3)
        bonds = v + u[b]-u[a]
        length = np.linalg.norm(bonds,axis=1)
        residual = length-target
        deriv = (k*residual/length)[:,None]*bonds
        grad = .18*u
        np.add.at(grad,a,-deriv)
        np.add.at(grad,b,deriv)
        return (.5*np.dot(k,residual**2)+.09*np.sum(u*u),grad.ravel())
    res = minimize(objective,np.zeros(3*len(struct)),method='L-BFGS-B',jac=True,
                   bounds=[(-.42,.42)]*(3*len(struct)),options={'ftol':1e-13,'gtol':1e-7})
    if not res.success:
        raise ValueError(res.message)
    return wrap(struct.frac_coords+res.x.reshape(-1,3) @ np.linalg.inv(struct.lattice.matrix))


def generate_case(case, output, seed):
    directory = output/case['case_id']
    directory.mkdir(parents=True,exist_ok=True)
    cell,f,method = prototype(case)
    f = wrap(f)
    vectors = case['occupancy_vectors']
    pfile = directory/'average.cif'
    write_cif(pfile,Lattice(cell),f,vectors)
    avg = Structure.from_file(pfile)
    order = match_positions(avg.lattice,avg.frac_coords,f)
    vectors = [vectors[i] for i in order]
    species = sorted(set().union(*vectors))
    S = np.array(case['supercell_matrix'])
    if not np.array_equal(S,np.diag(np.diag(S))) or np.min(np.diag(S))<1:
        raise ValueError('These prototypes use the positive diagonal matrices in cases.json')
    offsets = np.array(list(itertools.product(*(range(int(s)) for s in np.diag(S)))))
    m = len(offsets)
    counts = [[Fraction(p.get(e,'0'))*m for e in species] for p in vectors]
    assert all(n.denominator==1 for row in counts for n in row)
    counts = np.array(counts,dtype=int)
    parent = np.repeat(np.arange(len(avg)),m)
    offs = np.tile(offsets,(len(avg),1))
    anchor = wrap((avg.frac_coords[parent]+offs) @ np.linalg.inv(S))
    struct = Structure(S@avg.lattice.matrix,['H']*len(parent),anchor)
    rng = np.random.default_rng([seed,int(case['case_id'][3:],16)])
    patterns,hist,target,penalty = occupation_pool(case,struct,parent,counts,m,rng,species)
    matcher = StructureMatcher(ltol=.01,stol=.1,angle_tol=1,primitive_cell=False,
                               scale=False,attempt_supercell=False)
    exclude = {}
    for attempt in range(30):
        chosen = quartet(hist,target,penalty,rng,exclude)
        entries, crystals = [], []
        for j,i in enumerate(chosen,1):
            labels = patterns[i]
            frac = shuffles(case,struct,parent,counts,species,labels)
            path = directory/f'config_{j}.cif'
            write_cif(path,struct.lattice,frac,[{species[n]:'1'} for n in labels])
            crystal = Structure.from_file(path)
            row_index = match_positions(crystal.lattice,crystal.frac_coords,frac)
            entries.append({'file':path.name, 'mapping':[
                {'parent_site_index':int(parent[n]),'cell_offset':offs[n].tolist()} for n in row_index]})
            crystals.append(crystal)
        duplicates = [(int(chosen[i]),int(chosen[j])) for i,j in itertools.combinations(range(4),2)
                      if matcher.fit(crystals[i],crystals[j])]
        for i,j in duplicates:
            exclude.setdefault(i,set()).add(j)
            exclude.setdefault(j,set()).add(i)
        if not duplicates:
            break
    else:
        raise ValueError('Could not obtain four inequivalent configurations')
    tv = np.abs(hist[chosen].mean(axis=0)-target).sum(axis=1)/2
    manifest = {'case_id':case['case_id'],'method':method+'; finite-count pair search and local spring relaxation',
                'configurations':entries}
    (directory/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print(f'{case["case_id"]}  {method:<38}  TV mean {tv.mean():.5f} max {tv.max():.5f}',flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cases',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--seed',type=int,default=20261220)
    args = parser.parse_args()
    for case in json.loads(args.cases.read_text())['cases']:
        generate_case(case,args.output,args.seed)


if __name__ == '__main__':
    main()
