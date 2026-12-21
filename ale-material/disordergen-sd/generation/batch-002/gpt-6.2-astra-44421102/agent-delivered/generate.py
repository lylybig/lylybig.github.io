#!/usr/bin/env python3
"""Construct crystal models and optimize four fixed-population decorations per model."""
import argparse
import itertools
import json
import os
from fractions import Fraction
from pathlib import Path

# Small linear algebra problems benefit from a single worker.
for variable in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[variable] = "1"

import numpy as np
import spglib
from scipy.optimize import minimize
from pymatgen.core import Lattice, Structure

FCC = np.array([[0, 1, 1], [1, 0, 1], [1, 1, 0]]) / 2


def model(cell, species, coordinates, repeat=None):
    structure = Structure(cell, species.split(), coordinates, to_unit_cell=True)
    if repeat is not None:
        structure.make_supercell(repeat)
    return structure


def diagonal(*values):
    return np.diag(values)


def hexcell(a, c):
    return Lattice.hexagonal(a, c)


def centered(sg, cell, species, coordinates):
    structure = Structure.from_spacegroup(sg, cell, species.split(), coordinates)
    return structure.get_primitive_structure(tolerance=.05)


def build(formula):
    """Elements tag site classes here. They are replaced by rational vectors below."""
    if formula == 'Fe1Zn13':
        # Seven basal primitive cells per layer, with one alloy site in each layer.
        s = model(hexcell(2.692, 4.82), 'Zn Zn', [[0,0,0],[2/3,1/3,.5]],
                  [[2,-1,0],[1,3,0],[0,0,1]])
        s.replace(0, 'Fe')
        s.replace(10, 'Fe')
        return s
    if formula == 'Rh7.2Ta4.8':
        return model(diagonal(3.105,3.105,3.105),'Rh Ta',[[0,0,0],[.5,.5,.5]],
                     [[1,0,0],[0,2,0],[0,0,3]])
    if formula == 'Ag4.5Zn4.5':
        # Omega motif, with the two honeycomb sites sharing the Ag-rich vector.
        return model(hexcell(4.71,2.91),'Zn Ag Ag',[[0,0,0],[1/3,2/3,.5],[2/3,1/3,.5]],
                     [[1,-1,0],[1,2,0],[0,0,1]])
    if formula == 'Al2Ca1Mg2N4':
        # UCr4C4-type square channels and tetrahedra. Conventional I cell.
        return centered(87, diagonal(8.1504,8.1504,3.3957),'Ca Al N',
                        [[0,0,0],[.36377,.17899,0],[.24650,.40406,0]])
    if formula == 'Bi2Co2O12Ru2Sr2':
        a = 3.92
        s = model(diagonal(a,a,a),'Bi Co O O O',
                  [[.5,.5,.5],[0,0,0],[.5,0,0],[0,.5,0],[0,0,.5]],
                  [[1,1,0],[-1,1,0],[0,0,2]])
        # Alternate in-plane oxygen displacements produce rotations about c.
        for i,site in enumerate(s):
            x,y,z = site.coords/a
            if site.specie.symbol=='O' and abs(z-round(z))<1e-6:
                x0,y0=int(np.floor(x+1.e-6)),int(np.floor(y+1.e-6))
                sign=(-1)**((x0+y0+round(z))%2)
                shift=[0,.18*sign,0] if abs(x-round(x))>.1 else [-.18*sign,0,0]
                s.translate_sites(i,shift,frac_coords=False)
        return s
    if formula == 'Al1Ba1N7O2Si5':
        return sialon()
    if formula == 'N4O4':
        # Four close-packed molecular centers with Pa-3 orientational order.
        centers = np.vstack([[0,0,0], FCC])
        axes = np.array([[1,1,1],[1,-1,1],[1,1,-1],[-1,1,1]]) / np.sqrt(3)
        a = 5.53
        positions = [r+sign*.574/a*u for r,u in zip(centers,axes) for sign in [-1,1]]
        return model(np.eye(3)*a, ' '.join(['N']*8), positions)
    if formula == 'Cu1.5Ni0.5O4Sr2':
        return model(diagonal(3.92,3.92,3.43),'Cu O O Sr',
                     [[0,0,0],[.5,0,0],[0,.5,0],[.5,.5,.5]],[1,1,2])
    if formula == 'Fe4O10Ti2':
        return centered(63,diagonal(3.755,9.80,10.00),'Fe Fe O O O',
                        [[0,.193,.25],[0,.134,.562],[0,.765,.25],
                         [0,.048,.117],[0,.314,.069]])
    if formula == 'Al1Ga1O8P2':
        return phosphate()
    if formula == 'Co3Ni3P3':
        def tri(x,z):
            return [[x,0,z],[0,x,z],[-x,-x,z]]
        return model(hexcell(5.86,3.43),'Ni Ni Ni Co Co Co P P P',
                     tri(.257,0)+tri(.595,.5)+[[0,0,.5],[1/3,2/3,0],[2/3,1/3,0]])
    if formula == 'Al2Ca2Mg1O12Si3':
        return centered(15,Lattice.monoclinic(9.77,8.94,5.27,105.75),
                        'Mg Si Ca O O O',[[0,.907,.25],[.286,.093,.229],[0,.30,.25],
                        [.116,.087,.141],[.362,.249,.321],[.350,.017,.995]])
    if formula == 'Na1Ni0.5Sn0.5':
        return model(6.22*FCC,'Na Ni',[[0,0,0],[.5,.5,.5]])
    if formula == 'Ge1Si1':
        return model(5.611*FCC,'Ge Ge',[[0,0,0],[.25,.25,.25]])
    if formula in ('Ba1Co1.2Cu0.8O5Y1','Ba1Cu1Fe1O5Y1'):
        # Two square pyramids share an apical oxygen in the Ba plane.
        a,c = (3.895,7.58) if 'Co' in formula else (3.90,7.64)
        metals = 'Co Co' if 'Co' in formula else 'Cu Fe'
        return model(diagonal(a,a,c),'Ba Y '+metals+' O O O O O',
                     [[.5,.5,0],[.5,.5,.5],[0,0,.265],[0,0,.735],
                      [0,0,0],[.5,0,.300],[0,.5,.300],[.5,0,.700],[0,.5,.700]])
    if formula == 'Cu0.4In0.4S1Zn0.2':
        return model(5.57*FCC,'Cu S',[[0,0,0],[.25,.25,.25]])
    if formula == 'Mg4O8Pt2':
        u=.260
        tetra = np.array([[1,1,1],[-1,-1,-1]])/8
        octa = [[.5,.5,.5],[.5,.75,.75],[.75,.5,.75],[.75,.75,.5]]
        oxygen = np.array([[u,u,u],[u,.25-u,.25-u],[.25-u,u,.25-u],[.25-u,.25-u,u]])
        coords = np.vstack([tetra,octa,oxygen,-oxygen]) @ np.linalg.inv(FCC)
        return model(8.39*FCC,'Mg Mg Pt Pt Pt Pt '+' '.join(['O']*8),coords)
    if formula == 'Mg1Ni1O6Ti2':
        return centered(148,hexcell(5.065,13.93),'Mg Ti O',
                        [[0,0,.355],[0,0,.146],[.316,.021,.245]])
    if formula == 'Cs1Ga1Se6Sn2':
        # Hexagonal corner-sharing tetrahedral net, threaded by a Cs channel.
        return quartz_selenide()
    if formula == 'Co2Sb2V2':
        return model(5.84*FCC,'Co Co Sb',[[0,0,0],[.25,.25,.25],[.5,.5,.5]],[1,1,2])
    if formula == 'As1.6Pb0.4Pd2':
        return model(hexcell(3.82,5.67),'Pd Pd As As',
                     [[0,0,0],[0,0,.5],[1/3,2/3,.25],[2/3,1/3,.75]],
                     [[1,1,0],[0,1,0],[0,2,1]])
    if formula == 'As1Sb1':
        a,c,u = 4.05,10.95,.231
        cell=np.array([[a/2,-a/(2*np.sqrt(3)),c/3],[0,a/np.sqrt(3),c/3],
                       [-a/2,-a/(2*np.sqrt(3)),c/3]])
        return model(cell,'As As',[[u]*3,[-u]*3])
    if formula == 'Co0.5Li1Ni0.5O2':
        return centered(166,hexcell(2.857,14.18),'Li Co O',[[0,0,0],[0,0,.5],[0,0,.241]])
    if formula == 'Bi0.5Ca1Cu1.5O4Sr1':
        return model(diagonal(3.87,3.87,6.83),'Cu Cu Ca Sr O O O O',
                     [[0,0,0],[0,0,.5],[.5,.5,.245],[.5,.5,.755],
                      [.5,0,0],[0,.5,0],[.5,0,.5],[0,.5,.5]])
    raise ValueError(f'Unrecognized composition {formula}')


def phosphate():
    # Start from diamond connectivity and twist the two tetrahedral sublattices
    # in opposite senses about z, bending the bridging oxygen angles.
    a=7.55
    sites=[[0,0,0],[.25,.25,.25]]
    bridge=[]
    for signs in [(1,1,1),(1,-1,-1),(-1,1,-1),(-1,-1,1)]:
        direction=np.array(signs)/np.sqrt(3)
        perpendicular=np.cross([0,0,1],direction)
        p=(1.78*direction+.48*perpendicular) @ np.linalg.inv(a*FCC)
        bridge.append(p)
    return model(a*FCC,'Al P O O O O',sites+bridge,[1,1,2])


def quartz_selenide():
    # Screw-related tetrahedral centers and general-position bridging Se.
    s = Structure.from_spacegroup(152,hexcell(7.772,7.785),['Ga','Se'],
                                  [[.54426,0,1/3],[.42011,.12480,.08863]])
    s.append('Cs',[0,0,0])
    return s


def sialon():
    # Two sheets of tetrahedra point their apices toward a shared anion plane.
    # Each outer nitride bridges three tetrahedra. The inner anions bridge two.
    c=9.03
    s=model(hexcell(3.06,c),'Al Al N N F',
            [[0,0,1.75/c],[0,0,-1.75/c],[1/3,2/3,2.35/c],
             [2/3,1/3,-2.35/c],[0,0,0]],[[1,-1,0],[1,2,0],[0,0,1]])
    s.replace(0,'Si')
    s.replace(4,'Si')
    s.replace(12,'O')
    s.append('Ba',[0,0,.5])
    return s


# Prototype site labels specify a representative and, where necessary, resolve
# two vectors that have identical support. Input probabilities remain exact.
def probabilities(case,s):
    vectors=[{k:Fraction(v) for k,v in vec.items()} for vec in case['occupancy_vectors']]
    result=[]
    for site in s:
        e=site.specie.symbol
        if e=='F':
            candidates=[v for v in vectors if 'O' in v and 'N' in v]
        else:
            candidates=[v for v in vectors if e in v]
            # Pure site labels denote their pure class when present. Mixed-only
            # labels use the vector richest in that element.
            candidates.sort(key=lambda v:-v[e])
        if not candidates:
            raise ValueError(f'{case["formula"]}: no site class for {e}')
        v=candidates[0]
        vectors.remove(v)
        result.append(v)
    assert not vectors and len(result)==case['num_average_sites']
    return result


def cif(path,cell,coords,probs):
    lattice=Lattice(cell)
    lines=['data_crystal',"_symmetry_space_group_name_H-M 'P 1'",'_symmetry_Int_Tables_number 1']
    for prefix,keys,values in [('length','abc',lattice.abc),('angle',('alpha','beta','gamma'),lattice.angles)]:
        lines.extend(f'_cell_{prefix}_{k} {v:.12f}' for k,v in zip(keys,values))
    lines.extend(["loop_","_symmetry_equiv_pos_as_xyz","'x,y,z'","loop_"])
    lines.extend('_atom_site_'+k for k in ('label','type_symbol','fract_x','fract_y','fract_z','occupancy'))
    for i,(f,vec) in enumerate(zip(coords,probs)):
        for e,p in vec.items():
            xyz=' '.join(f'{a:.12f}' for a in np.mod(f,1))
            lines.append(f'{e}{i+1} {e} {xyz} {float(p):.12f}')
    path.write_text('\n'.join(lines)+'\n')

def shells(structure,parent_ids,probabilities,m,elements):
    """Tabulate directed mixed-site edges and their exact-population expectations."""
    i,j,_,dist=structure.get_neighbor_list(6.000001)
    is_mixed=np.array([len(probabilities[k])>1 for k in parent_ids])
    mask=(i!=j)&is_mixed[i]&is_mixed[j]&(np.round(dist,8)<=6)
    i,j,dist=i[mask],j[mask],np.round(np.round(dist[mask],8),3)
    groups={}
    types=[tuple(sorted(v.items())) for v in probabilities]
    for d in sorted(set(dist))[:3]:
        for u,v in zip(i[dist==d],j[dist==d]):
            g=(d,types[parent_ids[u]],types[parent_ids[v]])
            groups.setdefault(g,[]).append((u,v))
    result=[]
    for (_,va,vb),edges in groups.items():
        u,v=np.array(edges).T
        first=np.array([float(dict(va).get(e,0)) for e in elements])
        second=np.array([float(dict(vb).get(e,0)) for e in elements])
        same=np.mean(parent_ids[u]==parent_ids[v])
        products=np.outer(first,second)
        target=(1-same)*products+same*(m*products-np.diag(first))/(m-1)
        result.append((u,v,target))
    if not groups:
        raise ValueError('No mixed-site pairs inside the cutoff')
    return result


def permutations_of_sites(structure,classes):
    numbers=[classes.index(t)+1 for t in classes]
    group=spglib.get_symmetry((structure.lattice.matrix,structure.frac_coords,numbers),symprec=2e-4)
    positions=structure.frac_coords
    mappings=[]
    for rotation,translation in zip(group['rotations'],group['translations']):
        p=positions@rotation.T+translation
        d=p[:,None,:]-positions
        d-=np.rint(d)
        mappings.append(np.argmin(np.sum(d*d,axis=2),axis=1))
    return np.unique(mappings,axis=0)


def occupation_pool(structure,probs,m,rng,elements):
    assert all((m*f).denominator==1 for vec in probs for f in vec.values())
    rows=[[elements.index(e) for e,f in v.items() for _ in range(int(m*f))] for v in probs]
    changing=[i for i,v in enumerate(probs) if len(v)>1]
    # Sampling unlabeled arrangements alone can over-count equivalent decorations
    # in small cells. Here exact symmetry orbits are cheap to enumerate.
    if len(changing)<=2:
        maps=permutations_of_sites(structure,[tuple(sorted(v)) for v in probs for _ in range(m)])
        canon=set()
        options=[sorted(set(itertools.permutations(rows[i]))) for i in changing]
        result=[]
        for parts in itertools.product(*options):
            for i,row in zip(changing,parts):
                rows[i]=row
            a=np.asarray(rows,dtype=np.int16).ravel()
            key=min(t.tobytes() for t in a[maps])
            if key not in canon:
                canon.add(key)
                result.append(a)
        return np.array(result)
    count=768
    draws=np.broadcast_to(np.array(rows,dtype=np.int16),(count,len(probs),m))
    order=rng.random(draws.shape).argsort(axis=2)
    return np.take_along_axis(draws,order,axis=2).reshape(count,-1)


def choose_ensemble(pool,groups,rng):
    """Coordinate exchange over candidate occupations using shell TV directly."""
    if len(pool)<4:
        raise ValueError(f'Only {len(pool)} independent arrangements')
    features=[]
    slices=[]
    for u,v,t in groups:
        n=len(t)
        active=np.flatnonzero(t.ravel()>0)
        # At fixed site counts every positive observed bin has positive target.
        codes=pool[:,u]*n+pool[:,v]
        features.append(np.stack([(codes==k).mean(axis=1)-t.ravel()[k] for k in active],axis=1))
        slices.append(len(active))
    x=np.hstack(features)
    starts=np.cumsum([0]+slices[:-1])
    def score(residuals):
        tv=np.add.reduceat(abs(residuals),starts,axis=-1)/8
        return tv.mean(axis=-1)+.25*tv.max(axis=-1)
    best=float('inf')
    for _ in range(24):
        selected=rng.choice(len(pool),4,replace=False)
        for sweep in range(7):
            old=selected.copy()
            for k in rng.permutation(4):
                other=np.delete(selected,k)
                losses=score(x+x[other].sum(axis=0))
                losses[other]=np.inf
                selected[k]=np.argmin(losses)
            if np.array_equal(old,selected):
                break
        loss=score(x[selected].sum(axis=0))
        if loss<best:
            best,answer=loss,selected.copy()
        if best<1e-10:
            break
    return pool[answer]


# Relative sizes for bounded local strain relaxation, in Angstrom. Only
# variations WITHIN each sublattice affect the target contact lengths.
SIZES={'Ag':1.44,'Al':.53,'As':1.21,'Ba':1.61,'Bi':1.22,'Ca':1.14,
       'Co':.68,'Cs':1.88,'Cu':.73,'Fe':.65,'Ga':.61,'Ge':1.245,'In':.82,
       'Li':.76,'Mg':.72,'N':1.46,'Na':1.16,'Ni':.69,'O':1.38,'P':1.07,
       'Pb':1.47,'Pd':1.38,'Pt':.625,'Rh':1.345,'Ru':.62,'S':1.84,'Sb':1.41,
       'Se':1.98,'Si':1.18,'Sn':.89,'Sr':1.42,'Ta':1.46,'Ti':.605,'V':1.34,
       'Y':1.02,'Zn':1.335}


def tetrahedral_relax(structure,labels,formula):
    """Minimize a Keating valence-force function for a four-connected net."""
    i,j,offset,d=structure.get_neighbor_list(3.0)
    n=len(labels)
    assert np.all(np.bincount(i,minlength=n)==4)
    vec=(structure.frac_coords[j]+offset-structure.frac_coords[i])@structure.lattice.matrix
    if formula=='Ge1Si1':
        diam={'Si':2.369,'Ge':2.495}
        stiffness={'Si':3.03,'Ge':2.40}
        bending={'Si':.86,'Ge':.65}
        target=np.array([(diam[labels[a]]+diam[labels[b]])/2 for a,b in zip(i,j)])
        alpha=np.array([np.sqrt(stiffness[labels[a]]*stiffness[labels[b]]) for a,b in zip(i,j)])
        beta=np.array([bending[labels[a]] for a in i])
    else:
        natural={'Cu':2.339,'In':2.515,'Zn':2.354}
        target=np.array([natural[labels[a] if labels[a]!='S' else labels[b]] for a,b in zip(i,j)])
        alpha=np.full(len(i),2.1)
        beta=np.full(len(i),.27)
    # Each central atom supplies six unordered pairs of distinct bonds,
    # including bonds to different periodic images of the same neighbor.
    pairs=np.concatenate([np.array(list(itertools.combinations(np.flatnonzero(i==a),2))) for a in range(n)])
    u,v=pairs.T
    bond_coeff=(3/16)*alpha/target**2
    side=target[u]*target[v]
    angle_coeff=(3/8)*np.sqrt(beta[u]*beta[v])/side
    def objective(flat):
        pos=flat.reshape(-1,3)
        r=vec+pos[j]-pos[i]
        stretch=np.einsum('ij,ij->i',r,r)-target**2
        bend=np.einsum('ij,ij->i',r[u],r[v])+side/3
        derivative=(4*bond_coeff*stretch)[:,None]*r
        weights=(2*angle_coeff*bend)[:,None]
        np.add.at(derivative,u,weights*r[v])
        np.add.at(derivative,v,weights*r[u])
        grad=np.zeros_like(pos)
        np.add.at(grad,i,-derivative)
        np.add.at(grad,j,derivative)
        return bond_coeff@(stretch**2)+angle_coeff@(bend**2),grad.ravel()
    result=minimize(objective,np.zeros(3*n),jac=True,method='L-BFGS-B',
                    options={'ftol':1e-15,'gtol':1e-9,'maxiter':300})
    return structure.frac_coords+result.x.reshape(-1,3)@np.linalg.inv(structure.lattice.matrix)


def strain_relax(structure,labels,probs,parent_ids,formula):
    """Fit size-dependent contact lengths while preserving the prototype geometry."""
    if formula in ('Ge1Si1','Cu0.4In0.4S1Zn0.2'):
        return tetrahedral_relax(structure,labels,formula)
    sizes=SIZES.copy()
    if formula=='Na1Ni0.5Sn0.5':
        sizes.update(Ni=1.25,Sn=1.57)
    if formula in ('Rh7.2Ta4.8','Ag4.5Zn4.5','Fe1Zn13','Co2Sb2V2','Co3Ni3P3'):
        sizes.update(Co=1.25,Ni=1.245,Fe=1.26)
    if formula in ('Al1Ba1N7O2Si5','Al2Ca2Mg1O12Si3'):
        sizes.update(Si=.26,Al=.43)
    if formula=='Cs1Ga1Se6Sn2':
        sizes.update(Ga=2.41,Sn=2.59)
    mean=np.array([sum(sizes[e]*float(f) for e,f in v.items()) for v in probs])
    delta=np.array([sizes[e] for e in labels])-mean[parent_ids]
    i,j,offset,d=structure.get_neighbor_list(5.2)
    # Use both directions with half weight (the common factor is irrelevant).
    vector=(structure.frac_coords[j]+offset-structure.frac_coords[i])@structure.lattice.matrix
    shortest=np.full(len(labels),np.inf)
    np.minimum.at(shortest,i,d)
    scale=d/np.maximum(shortest[i],shortest[j])
    weight=np.exp(-9*np.maximum(scale-1,0))
    adjust=(delta[i]+delta[j])*np.exp(-3*np.maximum(scale-1,0))
    target=d+adjust
    if formula=='N4O4':
        near=d<1.5
        target[near]=[{'NN':1.105,'NO':1.158,'OO':1.221}[''.join(sorted([labels[u],labels[v]]))]
                      for u,v in zip(i[near],j[near])]
    active=weight>1.e-4
    i,j,vector,target,weight=(x[active] for x in (i,j,vector,target,weight))
    def objective(flat):
        x=flat.reshape(-1,3)
        bond=vector+x[j]-x[i]
        length=np.linalg.norm(bond,axis=1)
        residual=length-target
        energy=.5*np.dot(weight,residual*residual)+.001*np.sum(x*x)
        force=(weight*residual/length)[:,None]*bond
        grad=.002*x
        np.add.at(grad,i,-force)
        np.add.at(grad,j,force)
        return energy,grad.ravel()
    result=minimize(objective,np.zeros(3*len(labels)),jac=True,method='L-BFGS-B',
                    bounds=[(-.27,.27)]*(3*len(labels)),options={'ftol':1e-14,'gtol':1e-8,'maxiter':300})
    return structure.frac_coords+result.x.reshape(-1,3)@np.linalg.inv(structure.lattice.matrix)


def generate_case(case,root,seed):
    formula=case['formula']
    rng=np.random.default_rng([seed,int(case['case_id'][3:],16)])
    s=build(formula)
    probs=probabilities(case,s)
    folder=root/case['case_id']
    folder.mkdir(parents=True,exist_ok=True)
    cif(folder/'average.cif',s.lattice.matrix,s.frac_coords,probs)
    parent=Structure.from_file(folder/'average.cif')
    # Use parsed parent order, including the parser's canonical species sort.
    parent_order=s.lattice.get_all_distances(parent.frac_coords,s.frac_coords).argmin(axis=1)
    assert len(set(parent_order))==len(s)
    probs=[probs[k] for k in parent_order]
    S=np.array(case['supercell_matrix'])
    assert np.array_equal(S,np.diag(S.diagonal())) and np.all(S.diagonal()>0)
    offsets=np.array(list(itertools.product(*(range(h) for h in S.diagonal()))))
    m=len(offsets)
    ids=np.repeat(np.arange(len(parent)),m)
    images=np.tile(offsets,(len(parent),1))
    coordinates=(parent.frac_coords[ids]+images)@np.linalg.inv(S)
    anchors=Structure(S@parent.lattice.matrix,['H']*len(ids),coordinates,to_unit_cell=True)
    elements=sorted({e for v in probs for e in v})
    groups=shells(anchors,ids,probs,m,elements)
    pool=occupation_pool(anchors,probs,m,rng,elements)
    ensemble=choose_ensemble(pool,groups,rng)
    entries=[]
    for k,occupation in enumerate(ensemble,1):
        names=[elements[j] for j in occupation]
        f=strain_relax(anchors,names,probs,ids,formula)
        filename=f'config_{k}.cif'
        cif(folder/filename,anchors.lattice.matrix,f,[{e:1} for e in names])
        parsed=Structure.from_file(folder/filename)
        order=anchors.lattice.get_all_distances(parsed.frac_coords,f).argmin(axis=1)
        assert len(set(order))==len(ids) and all(str(site.specie)==names[j] for site,j in zip(parsed,order))
        entries.append(dict(file=filename,mapping=[dict(parent_site_index=int(ids[j]),cell_offset=images[j].tolist()) for j in order]))
    manifest=dict(case_id=case['case_id'],method='Chemistry-specific prototype, fixed-count shell optimization and local bond-length refinement',configurations=entries)
    (folder/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print(f'{case["case_id"]}  {formula}  {len(ids)} atoms  {len(pool)} candidates',flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cases',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--seed',type=int,required=True)
    args=parser.parse_args()
    for case in json.loads(args.cases.read_text())['cases']:
        generate_case(case,args.output,args.seed)


if __name__=='__main__':
    main()
