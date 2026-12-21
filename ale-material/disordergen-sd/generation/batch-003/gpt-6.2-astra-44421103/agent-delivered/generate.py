#!/usr/bin/env python3
"""Construct prototype lattices, sample finite-count occupations and fit local bond lengths."""
import argparse
import itertools
import json
import math
import os
from collections import Counter, defaultdict
from fractions import Fraction
from pathlib import Path

# Tiny dense problems. Keep the numerical reduction order stable.
for variable in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[variable] = '1'
import numpy as np
import spglib
from scipy.optimize import minimize
from pymatgen.core import Lattice, Structure
from pymatgen.io.cif import CifWriter
from pymatgen.symmetry.groups import SpaceGroup

FCC = np.array([[0,.5,.5],[.5,0,.5],[.5,.5,0]])
RH = np.array([[1,0,0],[0,1,0],[2/3,1/3,1/3]])
TRI = np.array([[0.,0.],[1/3,2/3],[2/3,1/3]])

def hexcell(a,c):
    return np.array([[a,0,0],[-a/2,np.sqrt(3)*a/2,0],[0,0,c]])

def prototypes(case):
    """Coordinates are fractional unless a layer height in Angstrom is specified."""
    formula = case['formula']
    sites = []
    def put(kind, *positions):
        sites.extend((kind, p) for p in positions)
    def layer(kind, xy, height):
        for x,y in np.atleast_2d(xy):
            put(kind, (x,y,height/cell[2,2]))
    def stack(shift):
        # Shift adjacent slabs laterally, retaining the within-slab geometry.
        nonlocal cell,sites
        shear=np.eye(3)
        shear[2,:2]=shift
        sites=[(k,np.array(p)@np.linalg.inv(shear)) for k,p in sites]
        cell=shear@cell
    def orbit(kind, position):
        all_points = SpaceGroup('Fd-3m:2').get_orbit(position)
        unique = np.unique(np.round((np.array(all_points) @ np.linalg.inv(FCC))%1,8)%1,axis=0)
        put(kind,*unique)
    def rutile(n,a,c,u,metal):
        for i in range(n):
            put(metal,(0,0,i/n),(.5,.5,(i+.5)/n))
            for sign in (-1,1):
                put('O',(sign*u,sign*u,i/n),(.5+sign*u,.5-sign*u,(i+.5)/n))
        return np.diag([a,a,n*c])

    if formula in ('Fe3O12Sb3','Co0.666666666667Nb1.33333333333O4'):
        if formula.startswith('Fe'):
            cell=rutile(3,4.64,3.073,.305,'Fe/Sb')
        else:
            cell=rutile(1,4.69,3.061,.305,'Co/Nb')
        name='rutile octahedral chains'
    elif formula in ('Cr4Cu1.2Fe0.8S8','Ag2Cl2In4S6','Mg4O8V2'):
        a,u,A,B,X={
            'Cr4Cu1.2Fe0.8S8':(9.99,.258,'Cu/Fe','Cr','S'),
            'Ag2Cl2In4S6':(10.84,.259,'Ag','In','Cl/S'),
            'Mg4O8V2':(8.40,.261,'Mg','Mg/V','O')}[formula]
        cell=a*FCC
        orbit(A,(.125,)*3)
        orbit(B,(.5,)*3)
        orbit(X,(u,)*3)
        name='spinel'
    elif formula.startswith('Si1.25'):
        cell=np.eye(3)*4.807
        put('Si/Sn',(0,0,0),(.5,.5,.5))
        for axis in range(3):
            for t in (.25,.75):
                put('V',np.roll((t,0,.5),axis))
        name='A15 vanadium chains'
    elif formula.startswith('Al1Cs'):
        cell=hexcell(5.34,10.44)
        shift=np.array([1/3,0])
        layer('Fe',TRI+shift,0)
        for sign,base in [(1,np.zeros(2)),(-1,2*shift)]:
            layer('O',TRI+base,sign*1.08)
            layer('Al/Si',TRI[1:]+base,sign*2.72)
            # Bond centers of the honeycomb, one for each bond direction.
            layer('O',np.array([[.5,.5],[0,.5],[.5,0]])+base,sign*3.26)
        layer('Cs',TRI[0],cell[2,2]/2)
        stack(-2*shift)
        name='mica-like tetrahedral–octahedral–tetrahedral sheet'
    elif formula.startswith('Ca0.5'):
        cell=hexcell(3.87,5.03)
        layer('Ca/Sr',TRI[0],0)
        layer('Si',TRI[1],cell[2,2]/2-.43)
        layer('Si',TRI[2],cell[2,2]/2+.43)
        name='puckered honeycomb silicide layers'
    elif formula.startswith('Ge3Li'):
        # Four bonds per framework atom give the valence-electron count
        # of a group-14 network after donation of two Li electrons.
        cell=hexcell(4.10,6.69)
        for xy,z in [(TRI[1],0.),(TRI[2],.5)]:
            put('Ge/Zn',(*xy,z),(*xy,z+.375))
            put('Li',(0,0,z+.1875))
        name='lithium-stuffed wurtzite framework'
    elif formula.startswith('Cu1Fe0.5') or formula.startswith('Cr0.5Li'):
        copper=formula.startswith('Cu')
        cell=RH@hexcell(3.023 if copper else 2.884,17.16 if copper else 14.33)
        put('Cu' if copper else 'Li',(0,0,0))
        put('Fe/V' if copper else 'Cr/Li/Mn',np.array((0,0,.5))@np.linalg.inv(RH))
        z=.110 if copper else .242
        for t in [z,-z]:
            put('O',np.array((0,0,t))@np.linalg.inv(RH))
        name='delafossite' if copper else 'O3 layered rocksalt'
    elif formula.startswith('Al1N'):
        cell=hexcell(5.05,8.83)
        for j,xy in enumerate(TRI):
            layer('O' if j==0 else 'N/O',xy,0)
            for sign in [-1,1]:
                layer('Si' if j==0 else 'Al/Si',xy,sign*1.69)
                layer('N',xy+np.array([sign/3,0]),sign*2.28)
        layer('Sr',[-1/3,0],cell[2,2]/2)
        stack([1/3,0])
        name='double tetrahedral oxynitride layer'
    elif formula.startswith('Os') or formula.startswith('Li0.4'):
        zinc=formula.startswith('Li')
        cell=hexcell(2.705 if zinc else 2.736,4.67 if zinc else 4.36)
        # A slanted primitive basis samples a less axial index-five superlattice.
        basis=np.array([[1,0,0],[0,1,0],[0,-2,1]]) if zinc else np.eye(3)
        cell=basis@cell
        put('Li/Zn' if zinc else 'Os/V',*(np.array([[0,0,0],[2/3,1/3,.5]])@np.linalg.inv(basis)))
        name='hexagonal close packing'
    elif formula.startswith('Mn2O6'):
        cell=RH@hexcell(5.237,14.06)
        for kind,z in [('Mn',.147),('Mn/Sc:Mn',.353),('Mn/Sc:Sc',.647),('Sb',.853)]:
            put(kind,np.array((0,0,z))@np.linalg.inv(RH))
        x=.309
        for p in [(x,0,.25),(0,x,.25),(-x,-x,.25)]:
            for sign in [-1,1]:
                put('O',sign*np.array(p)@np.linalg.inv(RH))
        name='cation-ordered corundum derivative'
    elif formula.startswith('Cr0.5Mn'):
        cell=np.eye(3)*3.833
        put('Sr',(0,0,0))
        put('Cr/Mn',(.5,.5,.5))
        for k in range(3):
            put('O',np.roll([0,.5,.5],k))
        name='cubic perovskite'
    elif formula.startswith('As1.'):
        cell=hexcell(5.02,7.94)
        layer('Ni',TRI[1:],0)
        for sign in [-1,1]:
            layer('O',TRI+np.array([sign/3,0]),sign*1.18)
            layer('As/V',TRI[0],sign*1.77)
            layer('O',TRI[0],sign*3.46)
        layer('Ba',-TRI[1],cell[2,2]/2)
        stack(TRI[1])
        name='tetrahedron-capped honeycomb nickelate sheet'
    elif formula.startswith('Bi0.5'):
        cell=5.92*FCC
        put('Bi/Tl',(0,0,0))
        put('F',(.25,)*3,(.75,)*3)
        name='fluorite'
    elif formula.startswith('Cl1N'):
        cell=hexcell(3.68,9.01)
        for sign in [-1,1]:
            layer('Zr',sign*TRI[1],sign*.95)
            layer('N',-sign*TRI[1],sign*1.23)
            layer('Cl/S',TRI[0],sign*2.65)
        layer('Na',-TRI[1],cell[2,2]/2)
        stack(TRI[1])
        name='intercalated zirconium nitride double layer'
    elif formula.startswith('Cs2'):
        fluoride=formula.startswith('Cs2Cu')
        cell=(10.28 if fluoride else 10.39)*FCC
        orbit('Cs',(.375,)*3)
        orbit('Cu/Ga' if fluoride else 'Ni/W',(0,0,0))
        orbit('F' if fluoride else 'F/O',(.319,.125,.125))
        name='beta-pyrochlore'
    elif formula.startswith('Cu1P'):
        cell=np.eye(3)*5.25
        centers=np.vstack([np.zeros(3),FCC])
        put('S',*(centers-.024*np.sign(((centers-.25+.5)%1)-.5)))
        put('P',centers[0]+.25)
        put('Cu/Zn',*(centers[1:3]+.25))
        name='defect tetrahedral zincblende network'
    elif formula.startswith('Fe7'):
        # Ten rocksalt primitive cells. Occupied holes avoid tetrahedron–
        # octahedron face sharing. Integer vectors span the oxygen lattice.
        basis=np.array([[-1,0,0],[0,-2,2],[-2,3,2]])
        inv=np.linalg.inv(basis)
        cell=basis@FCC*4.19
        for j in range(10):
            off=np.array([0,0,j])
            put('O',off@inv)
            if j in (1,2,3,5,6,7):
                put('Fe',(off+.5)@inv)
        put('Fe/Si',np.full(3,.25)@inv,(np.array([0,0,5])-.25)@inv)
        name='close-packed oxide with octahedral and tetrahedral holes'
    elif formula.startswith('Mn1Pd'):
        cell=6.21*FCC
        put('Pd',(.25,)*3)
        put('Mn/Te',(0,)*3,(.5,)*3)
        name='half-Heusler'
    elif formula.startswith('Ag0.333'):
        cell=6.025*FCC
        put('Ag/Pb/Sb',(0,0,0))
        put('Se',(.5,)*3)
        name='rocksalt'
    else:
        raise ValueError(formula)

    vectors=case['occupancy_vectors']
    def key(v):
        parts='/'.join(sorted(v))
        if parts=='Mn/Sc':
            return parts+':'+max(v,key=lambda e:Fraction(v[e]))
        return parts
    by_key=defaultdict(list)
    for kind,p in sites:
        by_key[kind].append(p)
    assert Counter(map(key,vectors))=={k:len(v) for k,v in by_key.items()},formula
    positions=np.array([by_key[key(v)].pop(0) for v in vectors])%1
    return name, Structure(cell,[{e:float(Fraction(t)) for e,t in v.items()} for v in vectors],positions)

def exact_vectors(structure,case):
    """Recover exact fractions in the order that the CIF parser exposes."""
    pool=case['occupancy_vectors'].copy()
    vectors=[]
    for site in structure:
        parsed=site.species.get_el_amt_dict()
        for j,v in enumerate(pool):
            if parsed.keys()==v.keys() and all(abs(parsed[e]-float(Fraction(n)))<5e-7 for e,n in v.items()):
                vectors.append({e:Fraction(n) for e,n in pool.pop(j).items()})
                break
        else:
            raise ValueError('Unmatched occupancy')
    assert not pool
    return vectors

def pair_groups(lattice, coords, parents, vectors, codes, m):
    mixed=np.array([i for i,p in enumerate(parents) if len(vectors[p])>1])
    graph=Structure(lattice,['H']*len(mixed),coords[mixed])
    i,j,_,d=graph.get_neighbor_list(6.00000001)
    d=np.array([round(round(float(x),8),3) for x in d])
    relevant=i!=j
    shells=sorted(set(d[relevant]))[:3]
    groups=defaultdict(list)
    for a,b,dist in zip(mixed[i],mixed[j],d):
        if a!=b and dist in shells:
            va,vb=vectors[parents[a]],vectors[parents[b]]
            group=(dist,tuple(sorted(va.items())),tuple(sorted(vb.items())))
            groups[group].append((a,b))
    if not groups:
        raise ValueError('No mixed pairs inside envelope')
    result=[]
    for (_,va,vb),edges in sorted(groups.items()):
        edges,mult=np.unique(edges,axis=0,return_counts=True)
        i,j=edges.T
        w=mult/mult.sum()
        same=w[parents[i]==parents[j]].sum()
        cats=[]
        for a,pa in va:
            for b,pb in vb:
                fixed=float(pa*(m*pb-(a==b))/(m-1))
                target=(1-same)*float(pa*pb)+same*fixed
                cats.append((codes[a],codes[b],target))
        result.append((i,j,w,cats))
    return result

def sample_pool(vectors,m,codes,rng):
    rows=[[codes[e] for e,p in v.items() for _ in range(int(m*p))] for v in vectors]
    assert all(len(r)==m for r in rows)
    n=math.prod(math.factorial(m)//math.prod(math.factorial(c) for c in Counter(r).values()) for r in rows)
    if n<=5000:
        choices=[sorted(set(itertools.permutations(r))) if len(set(r))>1 else [r] for r in rows]
        return np.array(list(itertools.product(*choices)),np.uint8).reshape(n,-1)
    pool=np.tile(np.array(rows,dtype=np.uint8),(1024,1,1))
    for j,r in enumerate(rows):
        if len(set(r))>1:
            pool[:,j,:]=np.take(r,np.argsort(rng.random((len(pool),m)),axis=1))
    return np.unique(pool.reshape(len(pool),-1),axis=0)

def symmetry_classes(pool,lattice,coords,parents,vectors):
    """Canonicalize decorations under the exact ideal parent symmetry."""
    labels=[tuple(sorted(vectors[p])) for p in parents]
    colors=sorted(set(labels))
    sym=spglib.get_symmetry((lattice.matrix,coords,[1+colors.index(k) for k in labels]),symprec=1e-4)
    permutations=[]
    for rot,tr in zip(sym['rotations'],sym['translations']):
        targets=coords@rot.T+tr
        delta=targets[:,None]-coords[None,:]
        perms=np.argmin(np.sum((delta-np.rint(delta))**2,axis=2),axis=1)
        assert len(set(perms))==len(coords)
        permutations.append(perms)
    permutations=np.unique(permutations,axis=0)
    keys={}
    classes=[]
    for arr in pool:
        orbit=arr[permutations]
        canonical=min(r.tobytes() for r in orbit)
        classes.append(keys.setdefault(canonical,len(keys)))
    return np.array(classes)

def select_four(pool,classes,groups,rng):
    # Each candidate contributes directed pair-frequency residuals. These add
    # linearly across configurations; TV is evaluated after the addition.
    if len(set(classes))<4:
        raise ValueError(f'Only {len(set(classes))} symmetry classes')
    cols=[]
    starts=[]
    for i,j,w,cats in groups:
        starts.append(len(cols))
        for a,b,target in cats:
            frequency=((pool[:,i]==a)&(pool[:,j]==b))@w
            cols.append((frequency-target)/8)
    features=np.stack(cols,axis=1)
    # Remove repeated representatives with identical symmetry and descriptors.
    unique=np.unique(np.column_stack((classes,np.round(features,10))),axis=0,return_index=True)[1]
    classes,features=classes[unique],features[unique]
    best=float('inf')
    for trial in range(160):
        if trial==0 or trial%4==0:
            ids=[rng.integers(len(features))]
            for _ in range(3):
                ids.append(rng.choice(np.flatnonzero(~np.isin(classes,classes[ids]))))
        else:
            ids=best_ids.copy()
            k=int(rng.integers(4))
            ids[k]=rng.choice(np.flatnonzero(~np.isin(classes,np.delete(classes[ids],k))))
        for sweep in range(10):
            changed=False
            for k in rng.permutation(4):
                others=[ids[t] for t in range(4) if t!=k]
                residuals=features+features[others].sum(axis=0)
                tv=np.add.reduceat(abs(residuals),starts,axis=1)
                cost=tv.mean(axis=1)+2*np.maximum(tv.max(axis=1)-.18,0)
                cost[np.isin(classes,classes[others])]=np.inf
                idx=int(np.argmin(cost))
                if cost[idx]+1e-12<cost[ids[k]]:
                    ids[k],changed=idx,True
            if not changed:
                break
        tv=np.add.reduceat(abs(features[ids].sum(axis=0)),starts)
        score=tv.mean()+2*max(tv.max()-.18,0)
        if score<best:
            best,best_ids=score,list(ids)
        if best<1e-9 or (trial>=12 and best<.018) or (trial>=50 and best<.045):
            break
    return pool[unique[best_ids]]

# Approximate nearest-neighbor preferences for anion-coordinated sites in A.
# Indexed by anion; these are bond-geometry parameters, not pair potentials.
BONDS={
    'O':{'Fe':2.032,'Sb':1.978,'Si':1.628,'Al':1.752,'Cs':3.34,'Mg':2.079,
         'V':1.974,'Mn':2.171,'Sc':2.106,'Cr':1.92,'Nb':1.985,'Co':2.105,
         'As':1.694,'Sr':2.72,'Ni':2.054,'Ba':2.89,'W':1.913,'Li':2.094},
    'F':{'Tl':2.685,'Bi':2.387,'Cu':2.02,'Ga':1.901,'Ni':2.043,'W':1.927,'Cs':3.204},
    'S':{'Ag':2.60,'In':2.645,'Cu':2.314,'Zn':2.353,'P':2.054,'Fe':2.324,
         'Cr':2.414,'Zr':2.688,'Na':2.86},
    'Cl':{'Ag':2.64,'In':2.602,'Zr':2.644,'Na':2.811},
    'N':{'Si':1.748,'Al':1.856,'Zr':2.18,'Sr':2.77},
    'Se':{'Ag':2.926,'Sb':2.904,'Pb':3.067},
}
RADII={'Li':1.515,'Zn':1.345,'Os':1.354,'V':1.322,'Si':1.17,'Sn':1.403,
       'Ge':1.223,'Mn':1.345,'Te':1.375,'Pd':1.365,'Sr':1.95,'Ca':1.79}
def fit_bonds(lattice,coords,atoms,parents,vectors,formula):
    """Fixed-cell periodic spring network, with softer second-shell braces."""
    base=Structure(lattice,atoms,coords)
    i,j,images,dist=base.get_neighbor_list(4.5)
    keep=(i<j)&(dist>1e-6)
    i,j,images,dist=i[keep],j[keep],images[keep],dist[keep]
    bonds=(coords[j]+images-coords[i])@lattice.matrix
    weights=np.zeros(len(i))
    change=np.zeros(len(i))
    for k,(left,right,d) in enumerate(zip(i,j,dist)):
        a,b=atoms[left],atoms[right]
        # Start from the prototype; fit the mismatch between the chosen atom
        # and its parent-site average. Preserve anisotropy of polyhedra.
        def estimate(x,y):
            an,cat=(x,y) if x in BONDS else (y,x)
            value=BONDS.get(an,{}).get(cat)
            if an=='O':
                if formula.startswith('As1.') and cat=='V':
                    value=1.728
                if formula.startswith('Cu1Fe'):
                    value={'Cu':1.879,'Fe':2.024,'V':1.993}.get(cat,value)
                if formula.startswith('Cr0.5Mn'):
                    value={'Cr':1.91,'Mn':1.90}.get(cat,value)
                if formula.startswith('Cr0.5Li'):
                    value={'Li':2.076,'Cr':1.979,'Mn':1.91}.get(cat,value)
                if formula.startswith('Mg4') and cat=='Mg' and (len(vectors[parents[left]])==1 and len(vectors[parents[right]])==1):
                    value=1.978
                if formula.startswith('Fe7') and cat=='Fe' and max(len(vectors[parents[left]]),len(vectors[parents[right]]))>1:
                    value=1.934
            return value
        dab=estimate(a,b)
        if dab is not None and d<1.18*dab+.06:
            mean=0.
            for x,px in vectors[parents[left]].items():
                for y,py in vectors[parents[right]].items():
                    mean+=float(px*py)*(estimate(x,y) or d)
            # Partial correction of mean bond error keeps distorted polyhedra.
            change[k]=dab-mean+.55*(mean-d)
            weights[k]=1.0 if dab<2.85 else .45
        elif a in RADII and b in RADII and d<1.15*(RADII[a]+RADII[b]):
            change[k]=.85*sum(RADII[el]-sum(float(p)*RADII.get(x,RADII[el]) for x,p in vectors[parents[n]].items()) for el,n in [(a,left),(b,right)])
            weights[k]=.56
        elif d<3.25 and a in BONDS and b in BONDS:
            weights[k]=.19
        elif d<3.85:
            weights[k]=.075
    active=weights>0
    i,j,bonds,weights,goal=[v[active] for v in (i,j,bonds,weights,dist+change)]
    def energy(flat):
        u=flat.reshape(-1,3)
        diff=bonds+u[j]-u[i]
        leng=np.linalg.norm(diff,axis=1)
        err=leng-goal
        grad=((weights*err/leng)[:,None])*diff
        g=.06*u
        np.add.at(g,j,grad)
        np.add.at(g,i,-grad)
        return .5*sum(weights*err**2)+.03*np.sum(u*u),g.ravel()
    opt=minimize(energy,np.zeros(coords.size),method='L-BFGS-B',jac=True,
                 bounds=[(-.34,.34)]*coords.size,options={'ftol':1e-14,'gtol':1e-8,'maxiter':220})
    return coords+opt.x.reshape(-1,3)@np.linalg.inv(lattice.matrix)

def write_case(case,directory,seed):
    rng=np.random.default_rng([seed,int(case['case_id'][3:],16)])
    name,model=prototypes(case)
    directory.mkdir(parents=True,exist_ok=True)
    path=directory/'average.cif'
    CifWriter(model,significant_figures=12).write_file(path)
    parent=Structure.from_file(path)
    vectors=exact_vectors(parent,case)
    mat=np.array(case['supercell_matrix'])
    assert np.array_equal(mat,np.diag(np.diag(mat)))
    offsets=np.array(list(itertools.product(*(range(n) for n in mat.diagonal()))))
    m=len(offsets)
    lattice=Lattice(mat@parent.lattice.matrix)
    parents=np.repeat(np.arange(len(parent)),m)
    image_ids=np.tile(offsets,(len(parent),1))
    coords=((parent.frac_coords[parents]+image_ids)@np.linalg.inv(mat))%1
    elems=sorted({e for v in vectors for e in v})
    codes={e:i for i,e in enumerate(elems)}
    groups=pair_groups(lattice,coords,parents,vectors,codes,m)
    pool=sample_pool(vectors,m,codes,rng)
    classes=symmetry_classes(pool,lattice,coords,parents,vectors)
    chosen=select_four(pool,classes,groups,rng)
    manifest={'case_id':case['case_id'],'method':name+'; fixed-count ensemble search and fixed-cell bond fitting','configurations':[]}
    for c,arr in enumerate(chosen,1):
        atoms=[elems[t] for t in arr]
        relaxed=fit_bonds(lattice,coords,atoms,parents,vectors,case['formula'])
        structure=Structure(lattice,atoms,relaxed%1)
        path=directory/f'config_{c}.cif'
        CifWriter(structure,significant_figures=12).write_file(path)
        parsed=Structure.from_file(path)
        distance=lattice.get_all_distances(parsed.frac_coords,coords)
        order=np.argmin(distance,axis=1)
        assert len(set(order))==case['explicit_atoms']
        assert all(atoms[k]==s.specie.symbol for k,s in zip(order,parsed))
        mapping=[{'parent_site_index':int(parents[k]),'cell_offset':image_ids[k].tolist()} for k in order]
        manifest['configurations'].append({'file':path.name,'mapping':mapping})
    (directory/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print(case['case_id'],name,flush=True)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cases',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--seed',type=int,required=True)
    options=parser.parse_args()
    for case in json.loads(options.cases.read_text())['cases']:
        write_case(case,options.output/case['case_id'],options.seed)

if __name__=='__main__':
    main()
