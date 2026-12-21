#!/usr/bin/env python3
"""Construct and decorate periodic prototypes for the supplied crystal cases."""
import argparse
from collections import defaultdict
from fractions import Fraction
from itertools import combinations, product
import json
import os
from pathlib import Path
import warnings

os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"
import numpy as np
import spglib
from pymatgen.core import Lattice, Structure
from pymatgen.io.cif import CifWriter
from pymatgen.symmetry.groups import SpaceGroup
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation


FCC = np.array([[0, .5, .5], [.5, 0, .5], [.5, .5, 0]])
BODY = np.ones((3, 3)) * .5 - np.eye(3)
BASE = np.array([[.5, -.5, 0], [.5, .5, 0], [0, 0, 1]])
RHOMB = np.array([[2, 1, 1], [-1, 1, 1], [-1, -2, 1]]) / 3
IDENTITY = np.eye(3)


def motif(cell, blocks, basis=IDENTITY, group=None):
    """Return the lattice and, for each site class in order, its primitive orbit."""
    cell = np.asarray(cell)
    sg = SpaceGroup(group) if group else None
    coords = []
    for block in blocks:
        points = set()
        for point in block:
            orbit = sg.get_orbit(point) if sg else [point]
            reduced = np.round(np.asarray(orbit) @ np.linalg.inv(basis), 10) % 1
            points.update(map(tuple, np.round(reduced, 10) % 1))
        coords.extend(sorted(points))
    return basis @ cell, np.array(coords)


def hexcell(a, c):
    return [[a, 0, 0], [-a/2, np.sqrt(3)*a/2, 0], [0, 0, c]]


def diag(a, b, c):
    return np.diag([a, b, c])


def spinel(a, u, classes):
    sites = [[(.125,)*3], [(.5,)*3], [(u,)*3]]
    return motif(np.eye(3)*a, [sites[k] for k in classes], FCC, "Fd-3m:2")


def double_perovskite(a, u):
    # B at origin, B' at body center. Eight K and four of each B cation per cubic F cell.
    return motif(a*np.eye(3), [[(u,0,0)],[(.25,)*3],[(.5,)*3],[(0,)*3]],
                 FCC, "Fm-3m")


def marcasite(cell, x, y, anions_first):
    anion = [(x,y,0),(-x,-y,0),(.5-x,.5+y,.5),(.5+x,.5-y,.5)]
    metal = [(0,0,0),(.5,.5,.5)]
    return motif(np.diag(cell), [anion,metal] if anions_first else [metal,anion])


def layered(a, c, z, metal_first):
    layer_a, layer_b, oxygen = [[(0,0,0)],[(0,0,.5)],[(0,0,z),(0,0,-z)]]
    return motif(hexcell(a,c),
                 [layer_b,layer_a,oxygen] if metal_first else [layer_a,layer_b,oxygen],
                 RHOMB)


def complex_salt():
    # Rotate three internally rigid tetrahedra to pack ligand shells.
    cell = hexcell(6.95, 5.98)
    centers = np.array([[0,0,0],[1/3,2/3,.5],[2/3,1/3,.5]])
    directions = np.array([[1,1,1],[1,-1,-1],[-1,1,-1],[-1,-1,1]]) / np.sqrt(3)
    lengths = [2.04,1.74,1.74]
    shifts = np.array(list(product(range(-1,2), repeat=3))) @ cell
    neighbors = []
    for i,j in product(range(3),repeat=2):
        for shift in shifts:
            delta = (centers[j]-centers[i]) @ cell + shift
            if .01 < np.linalg.norm(delta) < 7:
                neighbors.append((i,j,delta))
    i,j,delta = zip(*neighbors)
    i,j,delta = np.array(i),np.array(j),np.array(delta)
    def offsets(angles):
        return np.array([r.apply(directions)*d for r,d in
                         zip(Rotation.from_rotvec(angles.reshape(3,3)),lengths)])
    def penalty(angles):
        v = offsets(angles)
        distances = np.linalg.norm(delta[:,None,None,:]+v[j,None,:,:]-v[i,:,None,:],axis=-1)
        return np.minimum(distances-2.95,0).ravel()
    best = None
    rng = np.random.default_rng(235)
    for k in range(5):
        fit = least_squares(penalty,rng.normal(size=9),max_nfev=70)
        if best is None or fit.cost < best.cost:
            best = fit
    ligands = centers[:,None,:]+offsets(best.x) @ np.linalg.inv(cell)
    return motif(cell, [ligands[0],ligands[1:].reshape(-1,3),centers[1:],centers[:1]])


def prototype(case_id):
    k = case_id[3:]
    if k in ("03fd455ff105", "094cec20386d"):
        a,c = (2.70,4.79) if k.startswith("03") else (2.735,4.35)
        return "hexagonal close-packed alloy", motif(hexcell(a,c), [[(0,0,0),(2/3,1/3,.5)]])
    if k == "28cfa33e0d97":
        return "A15 alloy", motif(5.02*np.eye(3), [[(.25,0,.5)],[(0,0,0)]],group="Pm-3n")
    if k == "0211486019cd":
        return "marcasite", marcasite((4.57,5.53,3.43),.201,.378,True)
    if k == "020da2cab825":
        return "loellingite-type diarsenide", marcasite((5.28,5.97,2.90),.184,.362,True)
    if k == "00ece1c131d2":
        return "inverse stannate spinel", spinel(8.65,.260,[2,1,0])
    if k == "44cd4f274bce":
        return "delafossite", layered(3.075,17.55,.105,False)
    if k == "00ca2ae08406":
        return "ThCr2Si2-type layered sulfide", motif(diag(3.87,3.87,13.58),
            [[(0,.5,.25),(.5,0,.25)],[(0,0,0)],[(0,0,.351),(0,0,-.351)]],BODY)
    if k == "031f3a3dec8c":
        return "normal ferrite spinel", spinel(8.47,.2605,[1,0,2])
    if k in ("06191c16f18e","198014c481d6"):
        a,u = (8.29,.235) if k.startswith("06") else (8.21,.231)
        return "rock-salt-ordered double perovskite", double_perovskite(a,u)
    if k == "0525b76a78e9":
        cell = Lattice.from_parameters(9.79,8.99,5.27,90,106,90).matrix
        return "clinopyroxene", motif(cell, [[(0,.302,.25)],[(0,.904,.25)],
            [(.116,.086,.14),(.362,.249,.317),(.351,.017,.993)],[(.289,.09,.23)]],
            BASE,"C12/c1")
    if k == "049a5a64bd26":
        return "buckled AlB2-type germanosilicide", motif(hexcell(4.20,4.99),
            [[(1/3,2/3,.433),(2/3,1/3,.567)],[(0,0,0)]])
    if k == "034a13a10f30":
        z,x = .348,.313
        m = [(0,0,t) for t in [z,-z,.5+z,.5-z]]
        o = np.array([(x,0,.25),(0,x,.25),(-x,-x,.25)])
        return "corundum", motif(hexcell(5.00,13.91),[m,np.vstack([o,-o])],RHOMB)
    if k == "03bcc8878489":
        return "thiospinel", spinel(9.43,.2575,[1,0,2])
    if k == "519a6f429253":
        return "O3 layered rock salt", layered(2.995,14.39,.242,True)
    if k == "04bac39df641":
        return "cubic perovskite", motif(3.975*np.eye(3),
             [[(.5,)*3],[(.5,.5,0),(.5,0,.5),(0,.5,.5)],[(0,)*3]])
    if k == "03f8e60e29b5":
        u = .305
        m1,m2,o = [],[],[]
        for layer in range(3):
            for dz,xy,uv in [(0,(0,0),(u,u)),(.5,(.5,.5),(u,-u))]:
                z = (layer+dz)/3
                (m1 if (2*layer+int(2*dz))%3==0 else m2).append((*xy,z))
                for sign in (-1,1):
                    o.append((xy[0]+sign*uv[0],xy[1]+sign*uv[1],z))
        return "trirutile", motif(diag(4.82,4.82,9.48),[m2,o,m1])
    if k == "08974520b3ab":
        return "beta-pyrochlore", motif(np.eye(3)*10.37,
                [[(0,)*3],[(.375,)*3],[(.323,.125,.125)]],FCC,"Fd-3m:2")
    if k == "187c60967449":
        return "white tin", motif(diag(5.86,5.86,3.20),[[(0,0,0),(.5,0,.25)]],BODY)
    if k == "12aacf5adea1":
        return "L21 Heusler", motif(6.03*np.eye(3),
            [[(0,)*3],[(.25,)*3],[(.5,)*3],[(-.25,)*3]],FCC)
    if k == "079c597dd7cf":
        return "MnP-type pnictide", motif(diag(5.73,3.57,6.36),
                 [[(.198,.25,.584)],[(.008,.25,.202)]],group="Pnma")
    if k == "0667f3a19264":
        return "pseudobrookite", motif(diag(3.89,10.09,10.21),
            [[(0,.766,.25),(0,.048,.117),(0,.312,.072)],[(0,.134,.565)],[(0,.194,.25)]],
            BASE,"Cmcm")
    if k == "57db87ae88b3":
        return "tetragonal zinc-blende derivative", motif(diag(5.67,5.67,5.55),[[(0,)*3],[(.25,)*3]],FCC)
    if k == "0648cd6e16a5":
        return "packed ZnN4 and Os(N,O)4 tetrahedra", complex_salt()
    raise ValueError(case_id)


def select_setting(cell, f, matrix):
    """Choose a primitive basis to improve the shortest repeating box dimension."""
    transforms = [np.eye(3, dtype=int)]
    for i in range(3):
        others = [j for j in range(3) if j != i]
        for a,b in product(range(-1,2),repeat=2):
            t = transforms[0].copy()
            t[others,i] = [a,b]
            transforms.append(t)
    best, quality = None, -np.inf
    for t in transforms:
        primitive = t @ cell
        expanded = matrix @ primitive
        reduced = Lattice(expanded).get_lll_reduced_lattice()
        lengths = np.linalg.norm(reduced.matrix,axis=1)
        # Discourage needlessly skew settings when the resulting lattices tie.
        score = lengths.min() - .10*lengths.max() - .008*np.linalg.norm(expanded)
        if score > quality + 1e-7:
            best,quality = t,score
    return best @ cell, np.round(f @ np.linalg.inv(best),10) % 1


def match_rows(lattice, parsed, original):
    distances = lattice.get_all_distances(parsed, original)
    indices = np.argmin(distances, axis=1)
    if len(set(indices)) != len(original) or np.max(distances.min(axis=1)) > .004:
        raise ValueError("CIF coordinate correspondence failed")
    return indices


def symmetry_maps(structure, parent, vectors):
    labels = [tuple(sorted(v.items())) for v in vectors]
    types = [labels.index(labels[i])+1 for i in parent]
    cell, f = structure.lattice.matrix, structure.frac_coords % 1
    symmetry = spglib.get_symmetry((cell,f,types),symprec=1e-5)
    # Use types for symmetry determination and coordinates for image identification.
    look = {tuple(row):i for i,row in enumerate(np.round(f,6)%1)}
    maps = []
    for r,t in zip(symmetry["rotations"],symmetry["translations"]):
        shifted = np.round(f @ r.T + t,6)%1
        try:
            maps.append([look[tuple(row)] for row in shifted])
        except KeyError:
            maps.append(match_rows(structure.lattice,shifted,f))
    return np.array(maps)


def occupation_pool(rng, vectors, m, symmetry):
    symbols = sorted({e for v in vectors for e in v})
    assignments = np.empty((1600,len(vectors)*m),np.uint8)
    for i,v in enumerate(vectors):
        counts = [m*v.get(e,0) for e in symbols]
        if sum(counts) != m or any(int(n)!=n for n in counts):
            raise ValueError("Noninteger image population")
        sample = np.repeat(np.arange(len(symbols)), np.array(counts,int))
        order = np.argsort(rng.random((len(assignments),m)),axis=1)
        assignments[:,i*m:(i+1)*m] = sample[order]
    # A canonical orbit key retains a single representative per occupation orbit.
    unique = {}
    for row in np.unique(assignments,axis=0):
        key = min(r.tobytes() for r in row[symmetry])
        unique.setdefault(key,row)
    return symbols,np.array(list(unique.values()))


def pair_features(ideal, vectors, parents, symbols, pool, m):
    center,near,_,dist = ideal.get_neighbor_list(6.00000001)
    mixed = np.array([len(vectors[i])>1 for i in parents])
    keep = mixed[center] & mixed[near] & (center!=near) & (np.round(dist,8)<=6)
    i,j,d = center[keep],near[keep],np.round(np.round(dist[keep],8),3)
    shells = sorted(set(d))[:3]
    keys = [tuple(sorted(v.items())) for v in vectors]
    edges = defaultdict(list)
    for a,b,length in zip(i,j,d):
        if length in shells:
            edges[length,keys[parents[a]],keys[parents[b]]].append((a,b))
    residuals, group_sizes = [], []
    for (_,v,w),pairs in sorted(edges.items()):
        a,b = np.array(pairs).T
        same = np.mean(parents[a]==parents[b])
        group_sizes.append(len(v)*len(w))
        for s,p in v:
            for t,q in w:
                fixed = p*(m*q-int(s==t))/(m-1)
                expected = float((1-same)*p*q+same*fixed)
                observed = np.mean((pool[:,a]==symbols.index(s)) &
                                   (pool[:,b]==symbols.index(t)),axis=1)
                residuals.append(observed-expected)
    if not group_sizes:
        raise ValueError("No mixed pair shell")
    return np.array(residuals).T,np.cumsum([0]+group_sizes[:-1])


def select_four(rng, features, groups):
    def loss(total):
        tv = np.add.reduceat(np.abs(total),groups,axis=-1)/8
        return tv.mean(axis=-1)+.18*tv.max(axis=-1)
    n = len(features)
    if n < 4:
        raise ValueError(f"Only {n} distinct occupation orbits")
    if n <= 30:
        trials = np.array(list(combinations(range(n),4)))
    else:
        trials = rng.integers(n,size=(20000,4))
        trials = trials[np.all(np.diff(np.sort(trials,axis=1),axis=1)>0,axis=1)]
    scores = loss(features[trials].sum(axis=1))
    best = trials[np.argmin(scores)].copy()
    best_loss = loss(features[best].sum(axis=0))
    for start in np.argsort(scores,kind='stable')[:24]:
        pick = trials[start].copy()
        for _ in range(5):
            before = pick.copy()
            for pos in range(4):
                keep = np.delete(pick,pos)
                scores_one = loss(features+features[keep].sum(axis=0))
                scores_one[keep] = np.inf
                pick[pos] = np.argmin(scores_one)
            if np.array_equal(before,pick):
                break
        score = loss(features[pick].sum(axis=0))
        if score < best_loss:
            best,best_loss = pick,score
        if best_loss < 1e-10:
            break
    return best


# Approximate differences in effective bond radii (Angstrom) within each
# mixed class. Absolute offsets cancel upon centering each parent.
SIZE = {
    "03fd455ff105":{"Mn":-.025,"Zn":0}, "28cfa33e0d97":{"Mo":0,"Pt":.006},
    "0211486019cd":{"As":.155,"S":0}, "020da2cab825":{"Fe":0,"Ni":-.015},
    "00ece1c131d2":{"Sn":-.045,"Zn":0}, "44cd4f274bce":{"Ni":0,"Sn":.012},
    "00ca2ae08406":{"Cu":.055,"Fe":0}, "031f3a3dec8c":{"Mn":.06,"Zn":0},
    "06191c16f18e":{"F":0,"O":-.035}, "0525b76a78e9":{"Ca":0,"Na":.045},
    "094cec20386d":{"Nb":.115,"Ru":0}, "049a5a64bd26":{"Ge":.08,"Si":0},
    "034a13a10f30":{"Ni":.05,"V":0}, "03bcc8878489":{"Co":-.025,"Ni":0},
    "519a6f429253":{"Fe":.015,"Ir":0,"Li":.12}, "04bac39df641":{"Fe":0,"Sn":.09},
    "03f8e60e29b5":{"Nb":.035,"Ti":0}, "198014c481d6":{"F":0,"O":-.10},
    "08974520b3ab":{"Co":.12,"W":0,"F":.025,"O":0}, "187c60967449":{"Sb":-.035,"Sn":0},
    "12aacf5adea1":{"Ni":0,"Sb":.105}, "079c597dd7cf":{"As":0,"Sb":.14},
    "0667f3a19264":{"Sc":.14,"Ti":0}, "57db87ae88b3":{"Co":0,"Cu":.025,"Ge":-.09},
    "0648cd6e16a5":{"N":-.045,"O":0}}


def local_response(ideal, parents, vectors, names, case_id):
    radii = SIZE[case_id[3:]]
    mean = [sum(float(p)*radii.get(e,0.) for e,p in v.items()) for v in vectors]
    delta = np.array([radii.get(e,0.)-mean[p] for e,p in zip(names,parents)])
    a,b,images,d = ideal.get_neighbor_list(4.15)
    shortest = np.full(len(ideal),np.inf)
    np.minimum.at(shortest,a,d)
    keep = (a<b) & (d<1.30*np.maximum(shortest[a],shortest[b]))
    a,b,images,d = a[keep],b[keep],images[keep],d[keep]
    unit = (ideal.cart_coords[b]+images@ideal.lattice.matrix-ideal.cart_coords[a])/d[:,None]
    weights = (np.maximum(shortest[a],shortest[b])/d)**3
    jac = np.zeros((len(a),len(ideal),3))
    edges = np.arange(len(a))
    jac[edges,a] = -unit*weights[:,None]
    jac[edges,b] = unit*weights[:,None]
    jac = jac.reshape(len(a),3*len(ideal))
    elastic = jac.T@jac
    elastic.flat[::len(elastic)+1] += .55
    shift = np.linalg.solve(elastic,jac.T@(weights*(delta[a]+delta[b]))).reshape(-1,3)
    return (ideal.frac_coords+shift@ideal.lattice.inv_matrix)%1


def write_cif(structure,path):
    CifWriter(structure,significant_figures=10).write_file(path)
    return Structure.from_file(path)


def generate_case(case, root, seed):
    case_id = case['case_id']
    rng = np.random.default_rng([seed,int(case_id[3:],16)])
    directory = root/case_id
    directory.mkdir(exist_ok=True,parents=True)
    matrix = np.array(case['supercell_matrix'])
    repeat = np.diag(matrix)
    if not np.array_equal(matrix,np.diag(repeat)) or min(repeat)<1:
        raise ValueError("This set of constructions expects a positive diagonal supercell")
    name,(cell,coords) = prototype(case_id)
    if case_id == "dg-187c60967449":
        # This oblique stacking plane in beta-Sn supports five distinct
        # relative placements of the two minority atoms in the 5x1x1 cell.
        basis = np.array([[1,0,0],[2,1,0],[1,0,1]])
        cell,coords = basis@cell,(coords@np.linalg.inv(basis))%1
    else:
        cell,coords = select_setting(cell,coords,matrix)
    vectors = [{e:Fraction(p) for e,p in v.items()} for v in case['occupancy_vectors']]
    average = Structure(cell,[{s:float(p) for s,p in v.items()} for v in vectors],coords)
    parsed = write_cif(average,directory/'average.cif')
    vectors = [vectors[i] for i in match_rows(parsed.lattice,parsed.frac_coords,coords)]
    offsets = np.array(list(product(*(range(n) for n in repeat))))
    m = len(offsets)
    parents = np.repeat(np.arange(len(parsed)),m)
    images = np.tile(offsets,(len(parsed),1))
    anchors = ((parsed.frac_coords[parents]+images)/repeat)%1
    ideal = Structure(matrix@parsed.lattice.matrix,['H']*len(anchors),anchors)
    symmetry = symmetry_maps(ideal,parents,vectors)
    symbols,pool = occupation_pool(rng,vectors,m,symmetry)
    features,groups = pair_features(ideal,vectors,parents,symbols,pool,m)
    choice = select_four(rng,features,groups)
    manifest = {"case_id":case_id,"method":name+" with fixed-count occupation ensemble",
                "configurations":[]}
    for number,row in enumerate(pool[choice],1):
        names = [symbols[k] for k in row]
        relaxed = local_response(ideal,parents,vectors,names,case_id)
        explicit = Structure(ideal.lattice,names,relaxed)
        filename = f"config_{number}.cif"
        reread = write_cif(explicit,directory/filename)
        order = match_rows(reread.lattice,reread.frac_coords,relaxed)
        mapping = [{"parent_site_index":int(parents[i]),"cell_offset":images[i].tolist()}
                   for i in order]
        manifest['configurations'].append({"file":filename,"mapping":mapping})
    (directory/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    tv = np.add.reduceat(abs(features[choice].sum(axis=0)),groups)/8
    print(f"{case_id}  {name}  mean TV {tv.mean():.5f}  max TV {tv.max():.5f}",flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cases',required=True,type=Path)
    parser.add_argument('--output',required=True,type=Path)
    parser.add_argument('--seed',required=True,type=int)
    args = parser.parse_args()
    for case in json.loads(args.cases.read_text())['cases']:
        with warnings.catch_warnings():
            warnings.filterwarnings("ignore",category=FutureWarning,message="gcd is deprecated.*")
            warnings.filterwarnings("ignore", message="Issues encountered while parsing CIF")
            generate_case(case,args.output,args.seed)


if __name__ == '__main__':
    main()
