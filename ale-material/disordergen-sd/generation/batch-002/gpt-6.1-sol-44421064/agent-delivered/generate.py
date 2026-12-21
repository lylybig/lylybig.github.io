#!/usr/bin/env python3
"""Construct crystal prototypes and finite-count occupation ensembles, offline.

All structure coordinates originate in the constructions below.  No potential,
network, structure database, or external service is used.  See METHOD.md.
"""
import argparse
import hashlib
import itertools
import json
import math
import warnings
from collections import Counter, defaultdict
from fractions import Fraction
from pathlib import Path

import numpy as np
from pymatgen.analysis.structure_matcher import StructureMatcher
from pymatgen.core import Lattice, Structure
from pymatgen.io.cif import CifWriter

warnings.filterwarnings('ignore', category=FutureWarning, module='pymatgen')


def vector_key(v):
    return tuple(sorted((str(e), round(float(p), 6)) for e, p in v.items()))


def fractions(case, structure):
    remaining = list(case['occupancy_vectors'])
    exact = []
    for site in structure:
        key = vector_key({e.symbol: p for e, p in site.species.items()})
        i = next(i for i, v in enumerate(remaining) if vector_key(
            {e: Fraction(p) for e, p in v.items()}) == key)
        exact.append({e: Fraction(p) for e, p in remaining.pop(i).items()})
    assert not remaining
    return exact


def occupied(cell, vectors, coords):
    return Structure(cell, [{e: float(Fraction(p)) for e, p in v.items()}
                            for v in vectors], coords)


def sg(name, cell, vectors, coords, primitive=True):
    s = Structure.from_spacegroup(name, cell, vectors, coords)
    return s.get_primitive_structure(tolerance=1e-6) if primitive else s


def fcc(a):
    return np.array([[0, a/2, a/2], [a/2, 0, a/2], [a/2, a/2, 0]])


def layered_112(vectors):
    # Oxygen-deficient, A-site-layered double perovskite: two BO5 pyramids.
    coords = [[.5,.5,.5], [0,0,.235], [0,0,.765],
              [.5,0,.235], [0,.5,.235], [.5,0,.765], [0,.5,.765],
              [0,0,.5], [.5,.5,0]]
    return occupied(Lattice.tetragonal(3.90, 7.62), vectors, coords)


def infinite_layer(vectors, last_case=False):
    # Two formula units of square-planar infinite-layer ABO2.
    s = Structure(Lattice.tetragonal(3.88, 6.80),
                  ['Cu','Cu','O','O','O','O','Sr','Sr'],
                  [[0,0,0],[0,0,.5],[.5,0,0],[0,.5,0],
                   [.5,0,.5],[0,.5,.5],[.5,.5,.25],[.5,.5,.75]])
    if last_case:
        # Input order: two mixed B, Ca, four O, Sr.
        return occupied(s.lattice, vectors,
                        [s[i].frac_coords for i in [0,1,6,2,3,4,5,7]])
    return occupied(s.lattice, vectors, s.frac_coords)


def phosphate(vectors):
    # Ordered Al/P decoration of a tetragonal diamond net. Insert all eight
    # Al-O-P bridges at unequal bond fractions, with alternating bridge bends.
    cell = np.diag([5.05, 5.05, 7.14])
    al = np.array([[0,0,0],[.5,.5,.5]])
    phosphorus = np.array([[0,.5,.25],[.5,0,.75]])
    oxygen = []
    for i, a in enumerate(al):
        for j, p in enumerate(phosphorus):
            for off in itertools.product(range(-1,2), repeat=3):
                d = (p + off - a) @ cell
                if 2.9 < np.linalg.norm(d) < 3.3:
                    # 1.74 A Al-O, 1.54 A P-O, bridging angle about 145 deg.
                    unit = d / np.linalg.norm(d)
                    perp = np.cross(unit, [0,0,1.])
                    perp /= np.linalg.norm(perp)
                    sign = 1 if d[2] > 0 else -1
                    xyz = a @ cell + .535*d + sign*.40*perp
                    oxygen.append((xyz @ np.linalg.inv(cell)) % 1)
    assert len(oxygen) == 8
    return occupied(cell, vectors, list(al) + oxygen + list(phosphorus))


def nitride_framework(vectors):
    # A beta-Si3N4-like ring framework, expanded along the channels to admit
    # an interstitial Ba/O pair. This is a constructed topology candidate.
    framework = sg('P6_3/m', Lattice.hexagonal(7.8, 3.85),
                   ['Si','N','N'],
                   [[.173,.768,.25],[.329,.031,.25],[1/3,2/3,.25]])
    si = [x.frac_coords for x in framework if x.specie.symbol == 'Si']
    anions = [x.frac_coords for x in framework if x.specie.symbol == 'N']
    # Pick an oxygen channel position by a deterministic hard-core search.
    # Retain the framework and require clearance from Ba and framework atoms.
    cell = framework.lattice
    ba = np.array([0.,0.,0.])
    best = None
    for radius in np.linspace(.08,.24,25):
        for angle in np.linspace(0,2*np.pi,72,endpoint=False):
            cart = np.array([radius*7.8*math.cos(angle),
                             radius*7.8*math.sin(angle),3.85*.5])
            f = cell.get_fractional_coords(cart) % 1
            ds = cell.get_all_distances([f], framework.frac_coords)[0]
            dba = cell.get_all_distances([f], [ba])[0,0]
            # Clearance, plus proximity to two or more tetrahedral cations.
            dsi = cell.get_all_distances([f], si)[0]
            merit = min(float(ds.min())/1.45, float(dba)/2.45)
            merit -= .05*abs(float(np.sort(dsi)[:2].mean())-1.8)
            if best is None or merit > best[0]:
                best = (merit, f)
    # Four mixed Al/Si, Ba, six N, two mixed N/O, O, two ordered Si.
    return occupied(cell, vectors,
                    si[:4] + [ba] + anions[:6] + anions[6:] +
                    [best[1]] + si[4:])


def prototype(case):
    formula = case['formula']
    vectors = case['occupancy_vectors']
    half = lambda a,b: {a:.5,b:.5}
    if formula == 'Fe1Zn13':
        s = Structure(Lattice.hexagonal(2.69,4.95), ['Zn','Zn'],
                      [[1/3,2/3,.25],[2/3,1/3,.75]])
        s.make_supercell([[2,1,0],[-1,3,0],[0,0,1]])
        s = occupied(s.lattice, vectors, s.frac_coords)
        name = 'dilute substitutional hcp Zn, index-seven basal supercell'
    elif formula == 'Rh7.2Ta4.8':
        s = Structure(Lattice.cubic(3.19), ['Rh',{'Rh':.2,'Ta':.8}],
                      [[0,0,0],[.5,.5,.5]])
        s.make_supercell([[2,0,0],[0,1,1],[0,-1,2]])
        name = 'partially substituted B2 Rh-Ta, index-six parent cell'
    elif formula == 'Ag4.5Zn4.5':
        a = 3.13
        cell = a/2*np.array([[-1,1,1],[1,-1,1],[1,1,-1]])
        s = Structure(cell, ['Ag'], [[0,0,0]])
        s.make_supercell([3,3,1])
        s = occupied(s.lattice, vectors, s.frac_coords)
        name = 'bcc Ag-Zn substitutional alloy, index-nine parent cell'
    elif formula == 'Al2Ca1Mg2N4':
        coords = [[.5,0,.2],[0,.5,.2],[.5,0,.8],[0,.5,.8],
                  [.5,0,.5], [0,0,.3],[.5,.5,.1],
                  [0,0,.9],[.5,.5,.7]]
        s = occupied(Lattice.tetragonal(3.40,10.0), vectors, coords)
        name = 'Ca-intercalated tetrahedral (Al,Mg)-N double sheets'
    elif formula == 'Bi2Co2O12Ru2Sr2':
        s = Structure(Lattice.cubic(3.94),
                      [half('Bi','Sr'),half('Co','Ru'),'O','O','O'],
                      [[.5,.5,.5],[0,0,0],[.5,0,0],[0,.5,0],[0,0,.5]])
        s.make_supercell([2,2,1])
        name = 'four-formula-unit cubic ABO3 perovskite'
    elif formula == 'Al1Ba1N7O2Si5':
        s = nitride_framework(vectors)
        name = 'channel-stuffed beta-silicon-nitride-derived framework candidate'
    elif formula == 'N4O4':
        cell = np.eye(3)*5.45
        centers = np.array([[0,0,0],[0,.5,.5],[.5,0,.5],[.5,.5,0]])
        axes = np.array([[1,1,1],[1,-1,-1],[-1,1,-1],[-1,-1,1]])/np.sqrt(3)
        coords = [(c + sign*.58*axis/5.45) % 1
                  for c,axis in zip(centers,axes) for sign in [-1,1]]
        s = occupied(cell, vectors, coords)
        name = 'fcc packing of four diatomic centers; species-dependent bond lengths'
    elif formula == 'Cu1.5Ni0.5O4Sr2':
        s = infinite_layer(vectors)
        name = 'square-planar infinite-layer Sr(Cu,Ni)O2, two layers'
    elif formula == 'Fe4O10Ti2':
        s = sg('Cmcm', Lattice.orthorhombic(3.73,9.79,9.98),
               [{'Fe':2/3,'Ti':1/3}]*2+['O']*3,
               [[0,.192,.25],[0,.135,.563],[0,.765,.25],
                [0,.046,.112],[0,.314,.073]])
        name = 'pseudobrookite-type octahedral M3O5 framework'
    elif formula == 'Al1Ga1O8P2':
        s = phosphate(vectors)
        name = 'bent-bridge Al/Ga-O-P tetragonal diamond framework'
    elif formula == 'Co3Ni3P3':
        s = sg('P-62m', Lattice.hexagonal(5.84,3.43),
               [{'Co':.2,'Ni':.8},{'Co':.8,'Ni':.2},'P','P'],
               [[.26,0,0],[.60,0,.5],[1/3,2/3,0],[0,0,.5]])
        name = 'Fe2P-type hexagonal phosphide'
    elif formula == 'Al2Ca2Mg1O12Si3':
        s = sg('C2/c', Lattice.monoclinic(9.75,8.92,5.25,105.8),
               [half('Al','Mg'),'Ca',{'Al':.25,'Si':.75},'O','O','O'],
               [[0,.90,.25],[0,.30,.25],[.287,.093,.23],
                [.116,.087,.14],[.361,.25,.32],[.350,.016,.995]])
        name = 'clinopyroxene with octahedral Al/Mg and tetrahedral Al/Si'
    elif formula == 'Na1Ni0.5Sn0.5':
        s = occupied(Lattice.cubic(3.66), vectors, [[0,0,0],[.5,.5,.5]])
        name = 'B2 Na-(Ni,Sn) intermetallic candidate'
    elif formula == 'Ge1Si1':
        s = occupied(fcc(5.55), vectors, [[0,0,0],[.25,.25,.25]])
        name = 'tetrahedral diamond Si-Ge solid solution'
    elif formula in ['Ba1Co1.2Cu0.8O5Y1','Ba1Cu1Fe1O5Y1']:
        s = layered_112(vectors)
        name = 'A-site-layered oxygen-deficient 112 double perovskite'
    elif formula == 'Cu0.4In0.4S1Zn0.2':
        s = occupied(fcc(5.55), vectors, [[0,0,0],[.25,.25,.25]])
        name = 'zincblende (Cu,In,Zn)S tetrahedral framework'
    elif formula == 'Mg4O8Pt2':
        s = sg('Fd-3m', Lattice.cubic(8.40),
               ['Mg',half('Mg','Pt'),'O'],
               [[.5,.5,.5],[.125,.125,.125],[.365,.365,.365]])
        name = 'spinel Mg[Mg,Pt]2O4 with tetrahedral Mg and mixed octahedra'
    elif formula == 'Mg1Ni1O6Ti2':
        s = sg('R-3', Lattice.hexagonal(5.10,13.90),
               [half('Mg','Ni'),'Ti','O'],
               [[0,0,.355],[0,0,.145],[.320,.020,.245]])
        name = 'ilmenite-type layered octahedral (Mg,Ni)TiO3'
    elif formula == 'Cs1Ga1Se6Sn2':
        cell = np.diag([7.0,6.8,9.0])
        metals = [[.25,.25,k/3] for k in range(3)]
        se = []
        for k in range(3):
            angle = 2*np.pi*k/3
            for sign in [-1,1]:
                se.append([.25+sign*1.9*np.cos(angle)/7,
                           .25+sign*1.9*np.sin(angle)/6.8,(k+.5)/3])
        s = occupied(cell, vectors, [[.75,.75,.5]]+metals+se)
        name = 'Cs-separated edge-sharing (Ga,Sn)Se4 tetrahedral chain candidate'
    elif formula == 'Co2Sb2V2':
        s = Structure(fcc(6.02), [half('Co','V'),half('Co','V'),'Sb'],
                      [[.25,.25,.25],[.5,.5,.5],[0,0,0]])
        s.make_supercell([2,1,1])
        name = 'half-Heusler Co/V-Sb network, doubled primitive cell'
    elif formula == 'As1.6Pb0.4Pd2':
        s = sg('P6_3/mmc', Lattice.hexagonal(3.95,5.46),
               [{'As':.8,'Pb':.2},'Pd'], [[1/3,2/3,.25],[0,0,0]])
        name = 'NiAs-type Pd-(As,Pb) intermetallic candidate'
    elif formula == 'As1Sb1':
        s = occupied(Lattice.rhombohedral(4.36,56.5), vectors,
                     [[.233,.233,.233],[.767,.767,.767]])
        name = 'A7 rhombohedral As-Sb solid solution'
    elif formula == 'Co0.5Li1Ni0.5O2':
        ah, ch = 2.85, 14.1
        ar = np.sqrt(ah*ah/3 + ch*ch/9)
        alpha = np.degrees(np.arccos((ch*ch/9-ah*ah/6)/(ar*ar)))
        s = occupied(Lattice.rhombohedral(ar,alpha), vectors,
                     [[0,0,0],[.5,.5,.5],[.24,.24,.24],[.76,.76,.76]])
        name = 'O3 layered rhombohedral Li(Co,Ni)O2'
    elif formula == 'Bi0.5Ca1Cu1.5O4Sr1':
        s = infinite_layer(vectors, last_case=True)
        name = 'Ca/Sr-layered square-planar (Bi,Cu)O2 candidate'
    else:
        raise ValueError('No constructed prototype for '+formula)
    assert len(s) == case['num_average_sites'], (formula, len(s))
    fractions(case,s)  # Assert the exact multiset before any output.
    return s, name


def offsets_for(matrix):
    """Represent Z^3 / rows(S), including non-diagonal integer matrices."""
    matrix = np.asarray(matrix, dtype=int)
    m = int(round(abs(np.linalg.det(matrix))))
    if np.array_equal(matrix, np.diag(np.diag(matrix))) and np.all(np.diag(matrix)>0):
        return np.array(list(itertools.product(*(range(int(x)) for x in np.diag(matrix)))))
    inverse = np.linalg.inv(matrix)
    result, keys = [], set()
    for radius in range(m+1):
        for offset in itertools.product(range(-radius,radius+1), repeat=3):
            key = tuple(np.round((np.array(offset) @ inverse) % 1, 8) % 1)
            if key not in keys:
                keys.add(key)
                result.append(offset)
                if len(result) == m:
                    return np.array(result)
    raise ValueError('Could not enumerate integer cosets')


def make_graph(parent, exact, matrix, offsets):
    """Finite-count random target on the supplied three-shell periodic graph."""
    cell = matrix @ parent.lattice.matrix
    inverse = np.linalg.inv(matrix)
    m = len(offsets)
    coords = np.array([(f+o) @ inverse for f in parent.frac_coords for o in offsets]) % 1
    parents = np.repeat(np.arange(len(parent)),m)
    mixed = np.array([i for i,p in enumerate(parents) if len(exact[p])>1])
    f = coords[mixed]
    keys = [vector_key(v) for v in exact]
    elements = sorted({e for v in exact for e in v})
    eindex = {e:i for i,e in enumerate(elements)}
    bounds = np.ceil(6*np.linalg.norm(np.linalg.inv(cell),axis=0)+1).astype(int)
    distances, edges = [], []
    for image in itertools.product(*(range(-int(n),int(n)+1) for n in bounds)):
        d = np.linalg.norm((f[:,None,:]-f[None,:,:]+image) @ cell,axis=-1)
        ii,jj = np.where((d>1e-8)&(d<=6+1e-8))
        for i,j in zip(ii,jj):
            if i == j:
                continue
            dist8 = round(float(d[i,j]),8)
            if dist8 <= 6:
                dist = round(dist8,3)
                distances.append(dist)
                edges.append((dist,int(mixed[i]),int(mixed[j])))
    shells = sorted(set(distances))[:3]
    groups = {}
    for distance, i, j in edges:
        if distance not in shells:
            continue
        pi,pj = parents[i],parents[j]
        key = (distance,keys[pi],keys[pj])
        group = groups.setdefault(key, {'i':[], 'j':[],
                                       'target':np.zeros((len(elements),len(elements)))})
        group['i'].append(i)
        group['j'].append(j)
        for a,pa in exact[pi].items():
            for b,pb in exact[pj].items():
                q = (m*pa)*(m*pb-int(a==b))/(m*(m-1)) if pi==pj else pa*pb
                group['target'][eindex[a],eindex[b]] += float(q)
    packed = []
    for key,g in groups.items():
        packed.append((np.array(g['i']),np.array(g['j']),g['target'].ravel()*4))
    if not packed:
        raise ValueError('No informative mixed-site neighbors within 6 A')
    return cell, coords, parents, elements, packed, shells


def initial_occupations(exact,m,elements,rng):
    eindex = {e:i for i,e in enumerate(elements)}
    occupations = []
    for v in exact:
        occupations += [eindex[e] for e,p in v.items() for _ in range(int(m*p))]
    occupations = np.tile(occupations,(4,1))
    for row in occupations:
        for p in range(len(exact)):
            rng.shuffle(row[p*m:(p+1)*m])
    return occupations


def group_counts(occ,groups,k):
    return np.array([np.bincount((occ[:,i]*k+occ[:,j]).ravel(),minlength=k*k)
                     for i,j,t in groups], dtype=float)


def tv_errors(counts,groups):
    return np.array([np.abs(c-t).sum()/(8*len(i))
                     for c,(i,j,t) in zip(counts,groups)])


def objective(tv):
    return float(tv.mean()+.3*max(0,float(tv.max())-.17))


def optimize_occupations(exact,m,elements,groups,rng,attempt,steps=50000):
    """Swap occupations within a single parent and configuration only.

    Sparse incident-edge updates avoid recomputing the periodic graph.  The
    four configurations enter each frequency with weight 1/4.
    """
    k = len(elements)
    n = len(exact)*m
    occ = initial_occupations(exact,m,elements,rng)
    movable = [p for p,v in enumerate(exact) if len(v)>1]
    counts = group_counts(occ,groups,k)
    tv = tv_errors(counts,groups)
    score = objective(tv)
    best = (score,occ.copy(),tv.copy())
    # Incident lists for each possible swap. Include each directed edge once.
    incident = {}
    for p in movable:
        for a,b in itertools.combinations(range(p*m,(p+1)*m),2):
            entries=[]
            for g,(i,j,t) in enumerate(groups):
                mask=(i==a)|(i==b)|(j==a)|(j==b)
                if mask.any():
                    entries.append((g,i[mask],j[mask]))
            incident[a,b]=entries
    threshold = .022 if attempt == 0 else .035
    for step in range(steps):
        c = int(rng.integers(4))
        p = movable[int(rng.integers(len(movable)))]
        a,b = sorted(rng.choice(m,2,replace=False)+p*m)
        if occ[c,a] == occ[c,b]:
            continue
        updates=[]
        for g,i,j in incident[a,b]:
            old = np.bincount(occ[c,i]*k+occ[c,j],minlength=k*k)
            updates.append((g,i,j,old))
        occ[c,a],occ[c,b] = occ[c,b],occ[c,a]
        for g,i,j,old in updates:
            counts[g] += np.bincount(occ[c,i]*k+occ[c,j],minlength=k*k)-old
        newtv = tv_errors(counts,groups)
        newscore = objective(newtv)
        # Cooling and periodic reheating; no physical energy is evaluated.
        phase = (step % 10000)/10000
        temperature = .018*(1-phase)**3+.00015
        if newscore < score or rng.random() < math.exp(min(0,(score-newscore)/temperature)):
            score,tv = newscore,newtv
            if score < best[0]-1e-14:
                best = (score,occ.copy(),tv.copy())
            if best[2].mean() <= threshold and best[2].max() <= .17 and step>500:
                break
        else:
            for g,i,j,old in updates:
                counts[g] -= np.bincount(occ[c,i]*k+occ[c,j],minlength=k*k)-old
            occ[c,a],occ[c,b] = occ[c,b],occ[c,a]
    return best[1],best[2]


def explicit_structure(case,cell,coords,occ,elements,m):
    xyz = coords.copy()
    if case['formula'] == 'N4O4':
        # Only diatomic internal coordinates move; ideal midpoint/axis fixed.
        # A molecule crossing a parent-cell boundary connects DIFFERENT image
        # offsets. Find bonds in the expanded periodic cell, not by image index.
        lattice = Lattice(cell)
        distance = lattice.get_all_distances(coords,coords)
        aa,bb = np.where(np.triu((distance>.7)&(distance<1.3),1))
        assert len(aa)*2 == len(coords)
        assert len(set(aa)|set(bb)) == len(coords)
        for a,b in zip(aa,bb):
            old_length,image = lattice.get_distance_and_image(coords[a],coords[b])
            delta = coords[b]+image-coords[a]
            length = {'NN':1.10,'NO':1.15,'ON':1.15,'OO':1.21}[
                elements[occ[a]]+elements[occ[b]]]
            shift = .5*(length/old_length-1)*delta
            xyz[a] -= shift
            xyz[b] += shift
    return Structure(cell,[elements[x] for x in occ],xyz % 1)


def matching_pairs(structures):
    matcher = StructureMatcher(ltol=.01,stol=.1,angle_tol=1,
                               primitive_cell=False,scale=False,attempt_supercell=False)
    return [(i,j) for i,j in itertools.combinations(range(4),2)
            if matcher.fit(structures[i],structures[j])]


def unique_small_ensemble(case,exact,m,elements,groups,cell,coords):
    """Enumerate small occupation spaces and choose four symmetry classes.

    A TV-only minimum can repeat a symmetry class even when a slightly higher
    TV ensemble satisfies every gate. Exhaustion resolves this for small cells.
    """
    k = len(elements)
    eindex = {e:i for i,e in enumerate(elements)}
    count = 1
    multisets=[]
    for v in exact:
        numbers={eindex[e]:int(m*p) for e,p in v.items()}
        count *= math.factorial(m)//math.prod(math.factorial(n) for n in numbers.values())
        multisets.append(numbers)
    if count > 250:
        return None

    def permutations(counts,prefix=()):
        if not any(counts.values()):
            yield prefix
        for e in sorted(counts):
            if counts[e]:
                counts[e]-=1
                yield from permutations(counts,prefix+(e,))
                counts[e]+=1

    possibilities=[list(permutations(numbers.copy())) for numbers in multisets]
    matcher=StructureMatcher(ltol=.01,stol=.1,angle_tol=1,
                             primitive_cell=False,scale=False,attempt_supercell=False)
    structures,occupations,counts=[],[],[]
    for state in itertools.product(*possibilities):
        occ=np.array(state,dtype=int).ravel()
        structure=explicit_structure(case,cell,coords,occ,elements,m)
        if any(matcher.fit(structure,other) for other in structures):
            continue
        structures.append(structure)
        occupations.append(occ)
        counts.append(group_counts(occ[None,:],groups,k))
    print(f'  exhaustive search: {count} assignments, {len(structures)} symmetry classes',flush=True)
    best=None
    for inds in itertools.combinations(range(len(structures)),4):
        tv=tv_errors(sum(counts[i] for i in inds),groups)
        score=objective(tv)
        if best is None or score<best[0]:
            best=(score,inds,tv)
    if best is None or best[2].mean()>.05+1e-10 or best[2].max()>.2+1e-10:
        return None
    _,inds,tv=best
    return np.array([occupations[i] for i in inds]),tv,[structures[i] for i in inds]


def write_cif(s,path):
    CifWriter(s, symprec=None, significant_figures=12).write_file(path)
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        return Structure.from_file(path)


def generate_case(case,root,seed):
    out = root/case['case_id']
    out.mkdir(parents=True,exist_ok=True)
    raw,name = prototype(case)
    parent = write_cif(raw,out/'average.cif')
    exact = fractions(case,parent)
    matrix = np.array(case['supercell_matrix'],dtype=int)
    offsets = offsets_for(matrix)
    m = len(offsets)
    cell,coords,parents,elements,groups,shells = make_graph(parent,exact,matrix,offsets)
    assert len(coords) == case['explicit_atoms']
    case_seed = seed ^ int(hashlib.sha256(case['case_id'].encode()).hexdigest()[:16],16)
    rng = np.random.default_rng(case_seed)
    chosen = None
    strategy='within-parent swap annealing'
    for attempt in range(12):
        occ,tv = optimize_occupations(exact,m,elements,groups,rng,attempt)
        structures = [explicit_structure(case,cell,coords,row,elements,m) for row in occ]
        duplicate = matching_pairs(structures)
        print(f"  attempt {attempt+1}: TV mean={tv.mean():.6f} max={tv.max():.6f}; duplicate pairs={duplicate}",flush=True)
        if not duplicate and tv.mean() <= .05+1e-10 and tv.max() <= .2+1e-10:
            chosen = (occ,tv,structures,attempt+1)
            break
    if chosen is None:
        enumerated=unique_small_ensemble(case,exact,m,elements,groups,cell,coords)
        if enumerated is not None:
            occ,tv,structures=enumerated
            chosen=(occ,tv,structures,12)
            strategy='exhaustive small-cell symmetry-class selection after swap annealing'
        else:
            raise RuntimeError('No unique passing occupation ensemble for '+case['case_id'])
    occ,tv,structures,attempts = chosen
    entries=[]
    for c,structure in enumerate(structures,1):
        filename=f'config_{c}.cif'
        parsed = write_cif(structure,out/filename)
        # Derive the manifest from parsed order, never assume CIF writer order.
        distances = parsed.lattice.get_all_distances(parsed.frac_coords, coords)
        nearest = distances.argmin(axis=1)
        assert len(set(nearest)) == len(coords)
        assert distances[np.arange(len(coords)),nearest].max() < .1
        mapping=[{'parent_site_index':int(parents[j]),
                  'cell_offset':[int(x) for x in offsets[j % m]]} for j in nearest]
        entries.append({'file':filename,'mapping':mapping})
    manifest={'case_id':case['case_id'],
              'method':{'prototype':name,'algorithm':strategy,
                        'seed':int(seed),'case_seed':int(case_seed),
                        'annealing_attempts':attempts,'pair_distance_shells_A':shells,
                        'search_mean_pair_TV':float(tv.mean()),'search_max_pair_TV':float(tv.max()),
                        'physics_evaluated':False},
              'configurations':entries}
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    return {'case_id':case['case_id'],'formula':case['formula'],'prototype':name,
            'average_sites':len(parent),'explicit_atoms':len(coords),
            'mean_pair_TV':float(tv.mean()),'max_pair_TV':float(tv.max())}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cases',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--seed',type=int,default=20261220)
    args=parser.parse_args()
    cases=json.loads(args.cases.read_text())['cases']
    args.output.mkdir(parents=True,exist_ok=True)
    results=[]
    for i,case in enumerate(cases,1):
        print(f"[{i}/{len(cases)}] {case['case_id']} {case['formula']}",flush=True)
        results.append(generate_case(case,args.output,args.seed))
    (args.output/'generation_summary.json').write_text(json.dumps({
        'seed':args.seed,'cases':results,'physics_computed':False},indent=2)+'\n')


if __name__=='__main__':
    main()
