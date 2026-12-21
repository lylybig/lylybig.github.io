#!/usr/bin/env python3
"""Construct crystals from analytic prototypes; optimize finite-count occupations.

No downloaded structures, fitted models, or energy oracle are used.  See METHOD.md.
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
from scipy.optimize import minimize
from pymatgen.core import Lattice, Structure
from pymatgen.analysis.structure_matcher import StructureMatcher


def vector(v):
    return tuple(sorted((e, str(Fraction(p))) for e, p in v.items()))


def frac(v):
    return {e: float(Fraction(p)) for e, p in v.items()}


def prototype(sg, lattice, elements, positions):
    return Structure.from_spacegroup(sg, lattice, elements, positions).get_primitive_structure()


def assign(structure, replacements):
    """Replace placeholder elements with exact requested average-site species."""
    return Structure(structure.lattice, [replacements[str(s.specie)] for s in structure],
                     structure.frac_coords)


def repeat(structure, matrix):
    out = structure.copy()
    out.make_supercell(matrix)
    return out


def spinel(a, tetra, octa, anion):
    s = prototype('Fd-3m:2', Lattice.cubic(a), ['Mg', 'Al', 'O'],
                  [[.125]*3, [.5]*3, [.256]*3])
    return assign(s, {'Mg': tetra, 'Al': octa, 'O': anion})


def pyrochlore(a, large, metal, anion):
    s = prototype('Fd-3m:2', Lattice.cubic(a), ['Cs', 'Al', 'F'],
                  [[.375]*3, [0]*3, [.315, .125, .125]])
    assert len(s) == 18
    return assign(s, {'Cs': large, 'Al': metal, 'F': anion})


def rutile(a, c, metal, n=1):
    u = .305
    s = Structure(Lattice.tetragonal(a, c), [metal]*2 + [{'O': 1}]*4,
                  [[0,0,0], [.5,.5,.5], [u,u,0], [-u,-u,0],
                   [.5+u,.5-u,.5], [.5-u,.5+u,.5]])
    return repeat(s, [1,1,n])


def layered(a, c, z, a_species, b_species):
    s = prototype(166, Lattice.hexagonal(a, c), ['Li','Co','O'],
                  [[0,0,0], [0,0,.5], [0,0,z]])
    return assign(s, {'Li': a_species, 'Co': b_species, 'O': {'O': 1}})


def fluorite(a, species, anion):
    s = prototype(225, Lattice.cubic(a), ['Ca', 'F'], [[0,0,0], [.25]*3])
    return assign(s, {'Ca': species, 'F': anion})


def half_heusler(a, first, second, third):
    cell = a/2 * np.array([[0,1,1],[1,0,1],[1,1,0]])
    return Structure(cell, [first,second,third], [[0,0,0],[.5]*3,[.25]*3])


def hcp(a, c, species):
    return Structure(Lattice.hexagonal(a,c), [species]*2,
                     [[1/3,2/3,.25], [2/3,1/3,.75]])


def ca_si(a, c, large, small):
    return Structure(Lattice.hexagonal(a,c), [large,small,small],
                     [[0,0,0], [1/3,2/3,.42], [2/3,1/3,.58]])


def bond_valence_refine(s, params, steps=700):
    """Classical, soft coordination/overlap refinement of uncertain prototypes.

    Bond valence is exp((R0-r)/b); this is a geometric prior, not an energy model.
    All periodic images in the fixed initial 4.5 A neighbor graph are included.
    The lattice is held fixed, and Cartesian tethering limits topology changes.
    """
    targets, pair_r0, lower, tether = params
    lattice = s.lattice.matrix
    initial = s.frac_coords.copy()
    i, j, shifts, d = s.get_neighbor_list(4.5)
    one = np.array([(a < b) or (a == b and tuple(t) > (0,0,0))
                    for a,b,t in zip(i,j,shifts)])
    i,j,shifts = i[one],j[one],shifts[one]
    names = [next(iter(x.species)).symbol for x in s]
    r0 = np.array([pair_r0.get(tuple(sorted((names[a],names[b]))), -100.) for a,b in zip(i,j)])
    active = r0 > -10
    lo = np.array([lower.get(tuple(sorted((names[a],names[b]))), 1.5) for a,b in zip(i,j)])
    target = np.array([targets[x] for x in names])
    n = len(s)
    def objective(x):
        f=x.reshape(n,3)
        delta=(f[j]-f[i]+shifts) @ lattice
        r=np.maximum(np.linalg.norm(delta,axis=1), .1)
        val=np.zeros(len(i)); val[active]=np.exp(np.clip((r0[active]-r[active])/.37,-40,12))
        sums=np.bincount(i,weights=val,minlength=n)+np.bincount(j,weights=val,minlength=n)
        residual=(sums-target)/np.sqrt(np.maximum(target,1))
        e=np.dot(residual,residual)
        dv=2*(residual[i]/np.sqrt(np.maximum(target[i],1)) + residual[j]/np.sqrt(np.maximum(target[j],1))) * (-val/.37)
        overlap=np.minimum(r-lo,0)
        e+=20*np.dot(overlap,overlap)
        dv+=40*overlap
        cartgrad=dv[:,None]*delta/r[:,None]
        g=np.zeros((n,3));np.add.at(g,j,cartgrad);np.add.at(g,i,-cartgrad)
        dis=(f-initial) @ lattice
        e+=tether*np.sum(dis**2)
        g+=2*tether*dis
        return e,(g@lattice.T).ravel()
    result=minimize(objective, initial.ravel(),jac=True,method='L-BFGS-B',
                    options={'maxiter':steps,'ftol':1e-12,'gtol':1e-6,'maxls':40})
    return Structure(lattice,s.species,np.mod(result.x.reshape(n,3),1)), {
        'classical_geometric_objective': float(result.fun), 'iterations': int(result.nit),
        'optimizer_converged':bool(result.success)}


def build(case):
    cid=case['case_id']; meta={}
    if cid=='dg-09b43b875e38':
        s=rutile(4.68,3.10,{'Fe':.5,'Sb':.5},3); name='Three-repeat rutile Fe/Sb octahedral framework'
    elif cid=='dg-0ad2610d37ea':
        s=spinel(10.03,{'Cu':.6,'Fe':.4},{'Cr':1},{'S':1}); name='Normal sulfide spinel'
    elif cid=='dg-0b73208b3988':
        s=spinel(10.82,{'Ag':1},{'In':1},{'Cl':.25,'S':.75}); name='Ag/In anion-substituted spinel'
    elif cid=='dg-0d9cf0763d4e':
        s=Structure(Lattice.cubic(4.93),[{'Si':.625,'Sn':.375}]*2+[{'V':1}]*6,
                    [[0,0,0],[.5]*3,[0,.5,.25],[0,.5,.75],[.25,0,.5],[.75,0,.5],[.5,.25,0],[.5,.75,0]])
        name='A15 chain intermetallic'
    elif cid=='dg-127714bf9aea':
        # A periodic T4O12 silicate ring with terminal oxygen and interstitial Fe/Cs.
        a,b,c=6.8,6.8,5.6
        t=np.array([[.25,.25,.5],[.75,.25,.5],[.75,.75,.5],[.25,.75,.5]])
        oxy=[[.5,.17,.5],[.83,.5,.5],[.5,.83,.5],[.17,.5,.5]]
        for p in t:
            outward=np.sign(p[:2]-.5)*.10
            oxy += [[p[0]+outward[0],p[1]+outward[1],.5+.24],
                    [p[0]+outward[0],p[1]+outward[1],.5-.24]]
        s=Structure(Lattice.orthorhombic(a,b,c),[{'Si':1}]*4+[{'Cs':1}]+[{'Fe':1}]*3+[{'O':1}]*12,
                    list(t)+[[.5,.5,0],[0,0,0],[0,.5,.08],[.5,0,.92]]+oxy)
        s,meta=bond_valence_refine(s,({'Si':3.75,'Cs':1,'Fe':8/3,'O':2},
                 {('O','Si'):1.64,('Fe','O'):1.75,('Cs','O'):2.42},
                 {('O','Si'):1.50,('Fe','O'):1.82,('Cs','O'):2.70,('O','O'):2.25,
                  ('Fe','Si'):2.7,('Cs','Si'):3.1,('Fe','Fe'):2.7,('Cs','Fe'):3.2,('Si','Si'):2.8},.03))
        s=Structure(s.lattice,[{'Al':.25,'Si':.75}]*4+[x.species for x in s[4:]],s.frac_coords)
        name='Classically refined stuffed T4O12 ring framework (exploratory)'
    elif cid=='dg-223f51a46543':
        s=ca_si(3.97,5.05,{'Ca':.5,'Sr':.5},{'Si':1});name='Buckled trigonal disilicide layers'
    elif cid=='dg-61a413b530ab':
        s=layered(3.07,17.2,.110,{'Cu':1},{'Fe':.5,'V':.5});name='Rhombohedral delafossite'
    elif cid=='dg-72e283617bd8':
        # Beta-Si3N4 topology, expanded channel for Sr and an added oxygen.
        s0=Structure.from_spacegroup(176,Lattice.hexagonal(7.78,3.40),['Si','N','O'],
                         [[.173,.769,.25],[1/3,2/3,.25],[.329,.031,.25]])
        # O is a temporary label for the six general-position nitrogens.
        si=[x.frac_coords for x in s0 if str(x.specie)=='Si']
        ni=[x.frac_coords for x in s0 if str(x.specie)=='N']
        ng=[x.frac_coords for x in s0 if str(x.specie)=='O']
        assert (len(si),len(ni),len(ng))==(6,2,6)
        # A staggered, doubled-height channel avoids the Sr/O axial overlap.
        lat=Lattice.hexagonal(7.8,4.9)
        coords=si+ng+ni+[[0,0,.5],[0,0,0]]
        s=Structure(lat,[{'Si':1}]*6+[{'N':1}]*8+[{'O':1},{'Sr':1}],coords)
        # Break the artificial mirror before geometric refinement.
        ff=s.frac_coords.copy();ff[14,:2]=[.15,.08]
        s=Structure(lat,s.species,ff)
        s,meta=bond_valence_refine(s,({'Si':4,'N':3,'O':2,'Sr':2},
                 {('N','Si'):1.77,('O','Si'):1.64,('N','Sr'):2.25,('O','Sr'):2.12},
                 {('N','Si'):1.62,('O','Si'):1.5,('N','N'):2.35,('N','O'):2.3,('O','O'):2.3,
                  ('N','Sr'):2.5,('O','Sr'):2.4,('Si','Sr'):3.0,('Si','Si'):2.7},.015),1200)
        species=[{'Al':.25,'Si':.75}]*4+[{'Si':1}]*2+[{'N':1}]*6+[{'N':.5,'O':.5}]*2+[{'O':1},{'Sr':1}]
        s=Structure(s.lattice,species,s.frac_coords)
        name='Classically refined channel oxynitride from beta nitride topology (exploratory)'
    elif cid=='dg-976213f0d251':
        s=hcp(2.79,4.48,{'Os':.6,'V':.4});name='Hexagonal close-packed alloy'
    elif cid=='dg-0bedcc751571':
        s=spinel(8.43,{'Mg':1},{'Mg':.5,'V':.5},{'O':1});name='Normal vanadate spinel'
    elif cid=='dg-0c9e3e03d2ec':
        q=prototype(167,Lattice.hexagonal(5.26,14.25),['Al','O'],[[0,0,.355],[.312,0,.25]])
        metals=[{'Mn':1},{'Mn':.125,'Sc':.875},{'Mn':.875,'Sc':.125},{'Sb':1}]
        k=iter(metals);s=Structure(q.lattice,[next(k) if str(x.specie)=='Al' else {'O':1} for x in q],q.frac_coords)
        name='Cation-decorated corundum framework'
    elif cid=='dg-0d59d9e6ac2f':
        s=Structure(Lattice.cubic(3.84),[{'Cr':.5,'Mn':.5},{'Sr':1}]+[{'O':1}]*3,
                    [[.5]*3,[0]*3,[.5,.5,0],[.5,0,.5],[0,.5,.5]])
        name='Cubic perovskite'
    elif cid=='dg-12d1ee389926':
        s=rutile(4.73,3.10,{'Co':1/3,'Nb':2/3});name='Rutile mixed octahedral oxide'
    elif cid=='dg-1686290a55e9':
        s=prototype(148,Lattice.hexagonal(5.12,23.4),['Ba','Ni','As','O','S'],
                    [[0,0,0],[0,0,.17],[0,0,.387],[0,0,.29],[.31,.02,.397]])
        assert len(s)==13
        # S temporarily distinguishes the general oxygen position.
        s=assign(s,{'Ba':{'Ba':1},'Ni':{'Ni':1},'As':{'As':1},'O':{'O':1},'S':{'O':1}})
        s,meta=bond_valence_refine(s,({'Ba':2,'Ni':2,'As':5,'O':2},
                 {('As','O'):1.77,('Ni','O'):1.65,('Ba','O'):2.285},
                 {('As','O'):1.58,('Ni','O'):1.86,('Ba','O'):2.55,('O','O'):2.25,
                  ('As','Ni'):2.8,('As','Ba'):3.2,('As','As'):2.9,('Ni','Ni'):2.8,('Ba','Ni'):3.2},.015))
        s=Structure(s.lattice,[{'As':2/3,'V':1/3} if str(x.specie)=='As' else x.species for x in s],s.frac_coords)
        name='Layered trigonal barium nickel tetraoxo framework'
    elif cid=='dg-22a14cd0e9ba':
        s=fluorite(5.85,{'Bi':.5,'Tl':.5},{'F':1});name='Divalent-average fluorite'
    elif cid=='dg-63734860000f':
        s=layered(2.94,14.45,.24,{'Li':1},{'Cr':.5,'Li':1/6,'Mn':1/3});name='Layered lithium transition-metal oxide'
    elif cid=='dg-76d502400913':
        s=Structure(Lattice.hexagonal(3.61,10.5),[{'S':1}]*2+[{'N':1}]*2+[{'Na':1}]+[{'Zr':1}]*2,
                    [[1/3,2/3,.10],[2/3,1/3,.90],[2/3,1/3,.38],[1/3,2/3,.62],
                     [0,0,0],[1/3,2/3,.32],[2/3,1/3,.68]])
        s,meta=bond_valence_refine(s,({'Zr':4,'N':3,'Na':1,'S':1.5},
                 {('N','Zr'):2.1,('S','Zr'):2.38,('Na','S'):2.30,('N','Na'):2.20},
                 {('N','Zr'):1.98,('S','Zr'):2.4,('Na','S'):2.65,('N','Na'):2.5,
                  ('N','N'):2.45,('S','S'):3.0,('N','S'):2.9,('Zr','Zr'):3.0,('Na','Zr'):3.1},.02))
        s=Structure(s.lattice,[{'Cl':.5,'S':.5}]*2+[x.species for x in s[2:]],s.frac_coords)
        name='Intercalated zirconium nitride chalcogenide bilayer (exploratory)'
    elif cid=='dg-9e6dcf686fab':
        s=hcp(2.72,4.88,{'Li':.2,'Zn':.8});name='Hexagonal close-packed dilute alloy'
    elif cid=='dg-0ce0ae9a2f99':
        s=pyrochlore(10.10,{'Cs':1},{'Cu':.5,'Ga':.5},{'F':1});name='Cesium beta-pyrochlore fluoride'
    elif cid=='dg-0fd75eb24177':
        anions=[[0,0,0],[0,.5,.5],[.5,0,.5],[.5,.5,0]]
        s=Structure(Lattice.cubic(5.6),[{'Cu':1}]*2+[{'P':1}]+[{'S':1}]*4,
                    [[.25,.25,.25],[.25,.75,.75],[.75,.25,.75]]+anions)
        s,meta=bond_valence_refine(s,({'Cu':1.5,'P':5,'S':2},
                 {('Cu','S'):1.98,('P','S'):2.13},
                 {('Cu','S'):2.18,('P','S'):1.95,('S','S'):3.0,('Cu','P'):3.0,('Cu','Cu'):2.9},.02))
        s=Structure(s.lattice,[{'Cu':.5,'Zn':.5}]*2+[x.species for x in s[2:]],s.frac_coords)
        name='Vacancy zincblende thiophosphate'
    elif cid=='dg-13f109efa193':
        # Ten close-packed oxygens and eight occupied octahedral holes.
        base=Structure(Lattice.hexagonal(3.05,4.94),['O','O','Fe','Fe'],
                       [[1/3,2/3,.25],[2/3,1/3,.75],[0,0,0],[0,0,.5]])
        q=repeat(base,[[1,0,0],[0,5,0],[0,0,1]])
        os=[x.frac_coords for x in q if str(x.specie)=='O']
        ms=[x.frac_coords for x in q if str(x.specie)=='Fe']
        ms=[p for k,p in enumerate(ms) if k not in (0,7)]
        s=Structure(q.lattice,[{'Fe':1}]*8+[{'O':1}]*10,ms+os)
        s,meta=bond_valence_refine(s,({'Fe':2.5,'O':2},
                 {('Fe','O'):1.75},{('Fe','O'):1.83,('O','O'):2.35,('Fe','Fe'):2.55},.03))
        s=Structure(s.lattice,[{'Fe':1}]*6+[{'Fe':.5,'Si':.5}]*2+[{'O':1}]*10,s.frac_coords)
        name='Vacancy-decorated close-packed octahedral iron silicate (exploratory)'
    elif cid=='dg-19ec6ec57b71':
        s=pyrochlore(10.25,{'Cs':1},{'Ni':.5,'W':.5},{'F':.5,'O':.5});name='Cesium beta-pyrochlore oxyfluoride'
    elif cid=='dg-1bd5c5bb7041':
        s=repeat(half_heusler(5.85,{'Ge':.75,'Zn':.25},{'Ge':.75,'Zn':.25},{'Li':1}),[1,1,2])
        name='Doubled stuffed zincblende Zintl framework'
    elif cid=='dg-22bdff813260':
        s=half_heusler(6.30,{'Mn':.5,'Te':.5},{'Mn':.5,'Te':.5},{'Pd':1});name='Half-Heusler average framework'
    elif cid=='dg-6b5b16012f3c':
        s=prototype(225,Lattice.cubic(6.15),['Pb','Se'],[[0,0,0],[.5,.5,.5]])
        s=assign(s,{'Pb':{'Ag':1/3,'Pb':1/3,'Sb':1/3},'Se':{'Se':1}});name='Rocksalt mixed-cation selenide'
    else:
        raise ValueError('No construction for '+cid)
    assert len(s)==case['num_average_sites'], (cid,len(s))
    actual=Counter(tuple(sorted((e.symbol,round(float(p),8)) for e,p in x.species.items())) for x in s)
    wanted=Counter(tuple(sorted((e,round(float(Fraction(p)),8)) for e,p in v.items())) for v in case['occupancy_vectors'])
    assert actual==wanted,(cid,actual,wanted)
    return s,name,meta


def write_cif(path, s):
    """P1 CIF with enough significant digits for reliable shell/mapping checks."""
    a,b,c=s.lattice.abc;al,be,ga=s.lattice.angles
    lines=['data_generated',"_symmetry_space_group_name_H-M 'P 1'",'_symmetry_Int_Tables_number 1',
           f'_cell_length_a {a:.12f}',f'_cell_length_b {b:.12f}',f'_cell_length_c {c:.12f}',
           f'_cell_angle_alpha {al:.12f}',f'_cell_angle_beta {be:.12f}',f'_cell_angle_gamma {ga:.12f}',
           'loop_','_symmetry_equiv_pos_as_xyz',"'x,y,z'",'loop_',
           '_atom_site_label','_atom_site_type_symbol','_atom_site_fract_x','_atom_site_fract_y',
           '_atom_site_fract_z','_atom_site_occupancy']
    for k,site in enumerate(s):
        xyz=np.mod(site.frac_coords,1)
        for e,p in sorted(site.species.items(),key=lambda ep:ep[0].symbol):
            lines.append(f'{e.symbol}{k+1} {e.symbol} '+ ' '.join(f'{v:.12f}' for v in xyz)+f' {p:.12f}')
    path.write_text('\n'.join(lines)+'\n')


def anchors_for(parent, case):
    matrix=np.array(case['supercell_matrix'],dtype=int)
    assert np.array_equal(matrix,np.diag(np.diag(matrix)))
    offsets=list(itertools.product(*(range(int(k)) for k in np.diag(matrix))))
    mapping=[{'parent_site_index':p,'cell_offset':list(off)} for p in range(len(parent)) for off in offsets]
    f=np.array([(parent[r['parent_site_index']].frac_coords+r['cell_offset'])@np.linalg.inv(matrix) for r in mapping])%1
    return matrix@parent.lattice.matrix, f, mapping


def pair_graph(parent, case, lattice, anchors, mapping):
    """Implement the published ideal-site graph and exact rational targets."""
    m=round(abs(np.linalg.det(case['supercell_matrix'])))
    elements=sorted({e.symbol for x in parent for e in x.species}); lookup={e:k for k,e in enumerate(elements)}
    species=[{e.symbol:Fraction(str(float(p))).limit_denominator(1000) for e,p in x.species.items()} for x in parent]
    mixed=[i for i,r in enumerate(mapping) if len(species[r['parent_site_index']])>1]
    limits=np.ceil(6*np.linalg.norm(np.linalg.inv(lattice),axis=0)+1).astype(int)
    edges=[];f=anchors[mixed]
    for image in itertools.product(*(range(-int(n),int(n)+1) for n in limits)):
        d=np.linalg.norm((f[:,None,:]-f[None,:,:]+image)@lattice,axis=-1)
        for i,j in np.argwhere((d>0)&(d<=6+1e-8)):
            if i==j:continue
            d8=round(float(d[i,j]),8)
            if d8<=6:edges.append((round(d8,3),mixed[i],mixed[j]))
    shells=sorted({d for d,i,j in edges})[:3]
    groups={};counts=Counter()
    for d,i,j in edges:
        if d not in shells:continue
        pi,pj=mapping[i]['parent_site_index'],mapping[j]['parent_site_index']
        key=(d,tuple(sorted(species[pi].items())),tuple(sorted(species[pj].items())))
        if key not in groups:groups[key]=len(groups)
        counts[(groups[key],i,j)]+=1
    G=len(groups);E=len(elements);target=np.zeros((G,E,E));den=np.zeros(G)
    ei=[];ej=[];eg=[];ew=[]
    for (g,i,j),weight in counts.items():
        pi,pj=mapping[i]['parent_site_index'],mapping[j]['parent_site_index']
        den[g]+=weight;ei.append(i);ej.append(j);eg.append(g);ew.append(weight)
        for a,pa in species[pi].items():
            for b,pb in species[pj].items():
                q=(m*pa)*(m*pb-int(a==b))/(m*(m-1)) if pi==pj else pa*pb
                target[g,lookup[a],lookup[b]]+=float(q)*weight
    assert G>0,'No informative mixed pair groups'
    target/=den[:,None,None]
    return elements, species, (np.array(ei),np.array(ej),np.array(eg),np.array(ew)),target,den,shells


MATCHER=StructureMatcher(ltol=.01,stol=.1,angle_tol=1,primitive_cell=False,scale=False,attempt_supercell=False)


def optimize_occupations(parent,case,lattice,anchors,mapping,rng, budget=180000):
    elements,species,edges,target,den,shells=pair_graph(parent,case,lattice,anchors,mapping)
    ei,ej,eg,ew=edges;E=len(elements);G=len(den);N=len(mapping)
    m=N//len(parent);lookup={e:i for i,e in enumerate(elements)}
    pools=[];initial=np.zeros(N,dtype=int)
    for p,sp in enumerate(species):
        inds=np.arange(p*m,(p+1)*m)
        values=[]
        for e,prob in sorted(sp.items()):values += [lookup[e]]*int(m*prob)
        assert len(values)==m
        initial[inds]=values
        if len(sp)>1:pools.append(inds)
    # Precompute each possible within-parent swap's affected edges.
    swaps=[]
    for inds in pools:
        for a,b in itertools.combinations(inds,2):
            incident=np.flatnonzero((ei==a)|(ei==b)|(ej==a)|(ej==b))
            swaps.append((int(a),int(b),incident))
    flat_target=target.ravel()
    norm=np.repeat(4*den,E*E)
    group_index=eg*E*E
    def histogram(arr):
        out=np.zeros(G*E*E)
        for row in arr:out+=np.bincount(group_index+row[ei]*E+row[ej],weights=ew,minlength=G*E*E)
        return out
    def errors(hist):
        return .5*np.abs((hist/norm-flat_target).reshape(G,E*E)).sum(axis=1)
    def score(hist):
        tv=errors(hist)
        return float(np.mean(tv**2)+3*np.mean(np.maximum(tv-.18,0)**2))
    def structures(arr):
        return [Structure(lattice,[elements[k] for k in row],anchors) for row in arr]
    pair_cache={}
    structure_cache={}
    def unique(arr):
        keys=[np.asarray(row,dtype=np.uint8).tobytes() for row in arr]
        for a,b in itertools.combinations(range(4),2):
            if keys[a]==keys[b]:return False
            key=tuple(sorted((keys[a],keys[b])))
            if key not in pair_cache:
                for k in (a,b):
                    if keys[k] not in structure_cache:
                        structure_cache[keys[k]]=Structure(lattice,[elements[v] for v in arr[k]],anchors)
                pair_cache[key]=MATCHER.fit(structure_cache[keys[a]],structure_cache[keys[b]])
                if len(structure_cache)>2048:structure_cache.clear()
            if pair_cache[key]:return False
        return True
    best=None;best_score=np.inf;best_tv=None;total=0
    # Several independent anneals; retain a conforming, symmetry-distinct ensemble.
    for restart in range(16):
        arr=np.tile(initial,(4,1))
        for row in arr:
            for inds in pools:row[inds]=rng.permutation(row[inds])
        hist=histogram(arr);cost=score(hist)
        local_steps=budget//4 if restart<4 else budget//8
        for step in range(local_steps):
            q=int(rng.integers(4));a,b,inc=swaps[int(rng.integers(len(swaps)))];row=arr[q]
            if row[a]==row[b]:continue
            ii,jj,gg,ww=ei[inc],ej[inc],group_index[inc],ew[inc]
            old=gg+row[ii]*E+row[jj]
            row[a],row[b]=row[b],row[a]
            new=gg+row[ii]*E+row[jj]
            change=np.bincount(new,weights=ww,minlength=len(hist))-np.bincount(old,weights=ww,minlength=len(hist))
            trial=hist+change;trial_cost=score(trial)
            phase=step/max(local_steps-1,1)
            temperature=.0015*(1-phase)**3+1e-8
            if trial_cost<=cost or rng.random()<math.exp(min(0,(cost-trial_cost)/temperature)):
                hist=trial;cost=trial_cost
            else:row[a],row[b]=row[b],row[a]
            total+=1
            tv=errors(hist)
            if tv.mean()<=.049999999 and tv.max()<=.199999999 and cost<best_score-1e-14:
                # Matcher calls are only needed for new viable ensemble optima.
                if unique(arr):best=arr.copy();best_score=cost;best_tv=tv.copy()
            if best is not None and (best_tv.mean()<.008 or step>local_steps//2):break
        if best is not None:break
    if best is None:
        raise RuntimeError(f'{case["case_id"]}: no distinct valid ensemble; last TV {errors(hist)}')
    return structures(best), {'distance_shells_A':shells,'informative_groups':G,
                'mean_pair_total_variation':float(best_tv.mean()),'max_pair_total_variation':float(best_tv.max()),
                'occupation_swap_trials':total}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cases',type=Path,required=True);parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--seed',type=int,default=20261220)
    parser.add_argument('--only',help='Optional comma-separated case IDs for development')
    args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=True)
    cases=json.loads(args.cases.read_text())['cases']
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        for case in cases:
            if args.only and case['case_id'] not in args.only.split(','):continue
            seed=int.from_bytes(hashlib.sha256(f'{args.seed}:{case["case_id"]}'.encode()).digest()[:8],'little')
            rng=np.random.default_rng(seed)
            directory=args.output/case['case_id'];directory.mkdir(parents=True,exist_ok=True)
            parent,name,details=build(case)
            write_cif(directory/'average.cif',parent)
            # Use the parser's actual site order and canonical lattice throughout.
            parent=Structure.from_file(directory/'average.cif')
            lattice,anchors,mapping=anchors_for(parent,case)
            configs,stats=optimize_occupations(parent,case,lattice,anchors,mapping,rng)
            entries=[]
            for i,s in enumerate(configs,1):
                filename=f'config_{i}.cif';write_cif(directory/filename,s)
                parsed=Structure.from_file(directory/filename)
                distances=parsed.lattice.get_all_distances(parsed.frac_coords,anchors)
                indices=np.argmin(distances,axis=1)
                # CifParser can rationalize coordinates very close to 1/3 or 2/3.
                # Require precisely the validator's unique-nearest identity rule.
                own=distances[np.arange(len(parsed)),indices].copy()
                other=distances.copy();other[np.arange(len(parsed)),indices]=np.inf
                assert len(set(indices))==len(mapping) and np.all(own+1e-5<other.min(axis=1))
                entries.append({'file':filename,'mapping':[mapping[k] for k in indices]})
            manifest={'case_id':case['case_id'],'method':name,'seed':args.seed,
                      'configuration_coordinates':'Ideal expanded parent sites, without species-dependent displacement',
                      'construction_details':details,'occupation_optimization':stats,'configurations':entries,
                      'physics_evaluated':False}
            (directory/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
            print(case['case_id'],name,'TV',round(stats['mean_pair_total_variation'],6),round(stats['max_pair_total_variation'],6),flush=True)


if __name__=='__main__':
    main()
