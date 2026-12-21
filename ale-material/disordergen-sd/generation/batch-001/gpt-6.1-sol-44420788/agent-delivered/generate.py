#!/usr/bin/env python3
"""Construct crystal prototypes and finite-population disorder, without an oracle.

All lengths are in Angstrom. No network, model, training, or structure database
is used. The read-only task validator is independent of this generator.
"""
import argparse
from collections import Counter, defaultdict
from fractions import Fraction
import hashlib
import itertools
import json
from pathlib import Path
import warnings

import numpy as np
from pymatgen.core import Lattice, Structure
from pymatgen.io.cif import CifWriter
from pymatgen.analysis.structure_matcher import StructureMatcher


def primitive(s):
    return s.get_primitive_structure(tolerance=1e-5)


def spacegroup(group, lattice, species, positions):
    return primitive(Structure.from_spacegroup(group, lattice, species, positions))


def tagged(lattice, positions, tags):
    # Chemical symbols here are temporary labels for geometrical site classes.
    return Structure(lattice, tags, positions)


def marcasite(a, b, c, u, v):
    return tagged(Lattice.orthorhombic(a, b, c),
                  [[u,v,0],[-u,-v,0],[.5+u,.5-v,.5],[.5-u,.5+v,.5],
                   [0,0,0],[.5,.5,.5]], ['S']*4+['Fe']*2)


def spinel(a, u):
    return spacegroup('Fd-3m:2', Lattice.cubic(a), ['Zn','Fe','O'],
                      [[.125]*3,[.5]*3,[u]*3])


def rhombo_layer(a, c, z, a_symbol, b_symbol):
    return spacegroup(166, Lattice.hexagonal(a,c), [a_symbol,b_symbol,'O'],
                      [[0,0,0],[0,0,.5],[0,0,z]])


def elpasolite(a, b, x):
    return spacegroup(225, Lattice.cubic(a), ['K','Na',b,'F'],
                      [[.25]*3,[0]*3,[.5]*3,[x,0,0]])


def prototype(case):
    """Return an independently constructed average with exact task vectors."""
    cid=case['case_id']
    vectors=[{k:float(Fraction(v)) for k,v in x.items()}
             for x in case['occupancy_vectors']]
    bytag={}
    name=''
    if cid=='dg-03fd455ff105':
        name='hcp Zn-rich Mn/Zn solid solution'
        s=tagged(Lattice.hexagonal(2.75,4.98),
                 [[1/3,2/3,.25],[2/3,1/3,.75]],['Zn']*2)
        bytag={'Zn':[0,1]}
    elif cid=='dg-28cfa33e0d97':
        name='2x2x1 bcc Mo host with two mixed sublattices'
        s=tagged(Lattice.cubic(3.16),[[0,0,0],[.5]*3],['Mo','Mo'])
        s.make_supercell([2,2,1])
        # Two nearest-neighbour sites host Pt; six remain Mo.
        bytag={'Mo':list(range(6))+[6,7]}
    elif cid=='dg-0211486019cd':
        name='marcasite Fe(S,As)2'
        s=marcasite(4.56,5.51,3.43,.20,.38)
        bytag={'S':list(range(4)),'Fe':[4,5]}
    elif cid=='dg-020da2cab825':
        name='loellingite/marcasite (Fe,Ni)As2'
        s=marcasite(5.28,5.96,2.94,.20,.38)
        bytag={'S':list(range(4)),'Fe':[4,5]}
    elif cid=='dg-00ece1c131d2':
        name='inverse spinel Zn[Zn,Sn]2O4'
        s=spinel(8.66,.260)
        bytag={'O':list(range(8)),'Fe':list(range(8,12)),'Zn':[12,13]}
    elif cid=='dg-44cd4f274bce':
        name='rhombohedral delafossite Cu(Ni,Sn)O2'
        s=rhombo_layer(3.08,17.25,.110,'Cu','Ni')
        bytag={'Cu':[0],'Ni':[1],'O':[2,3]}
    elif cid=='dg-00ca2ae08406':
        name='ThCr2Si2-type K(Cu,Fe)2S2'
        s=spacegroup(139,Lattice.tetragonal(3.93,13.62),['K','Fe','S'],
                     [[0,0,0],[0,.5,.25],[0,0,.351]])
        bytag={'Fe':[0,1],'K':[2],'S':[3,4]}
    elif cid=='dg-031f3a3dec8c':
        name='normal spinel (Mn,Zn)Fe2O4'
        s=spinel(8.47,.259)
        bytag={'Fe':list(range(4)),'Zn':[4,5],'O':list(range(6,14))}
    elif cid=='dg-06191c16f18e':
        name='elpasolite K2NaNb(O,F)6'
        s=elpasolite(8.31,'Nb',.245)
        bytag={'F':list(range(6)),'K':[6,7],'Na':[8],'Nb':[9]}
    elif cid=='dg-0525b76a78e9':
        name='clinopyroxene (Ca,Na)FeSi2O6'
        s=spacegroup(15,Lattice.monoclinic(9.75,8.91,5.31,106.0),
                     ['Ca','Fe','Si','O','O','O'],
                     [[0,.300,.25],[0,.910,.25],[.286,.094,.229],
                      [.115,.088,.140],[.362,.249,.320],[.350,.019,.996]])
        bytag={'Ca':[0,1],'Fe':[2,3],'O':list(range(4,16)),'Si':list(range(16,20))}
    elif cid=='dg-094cec20386d':
        name='hcp (Ru,Nb) solid solution'
        s=tagged(Lattice.hexagonal(2.76,4.40),
                 [[1/3,2/3,.25],[2/3,1/3,.75]],['Ru']*2)
        bytag={'Ru':[0,1]}
    elif cid=='dg-049a5a64bd26':
        name='AlB2-type Sr(Ge,Si)2 honeycomb network'
        s=tagged(Lattice.hexagonal(4.20,4.65),
                 [[1/3,2/3,.5],[2/3,1/3,.5],[0,0,0]],['Ge','Ge','Sr'])
        bytag={'Ge':[0,1],'Sr':[2]}
    elif cid=='dg-034a13a10f30':
        name='corundum (Ni,V)2O3'
        s=spacegroup(167,Lattice.hexagonal(5.04,13.80),['V','O'],
                     [[0,0,.352],[.306,0,.25]])
        bytag={'V':list(range(4)),'O':list(range(4,10))}
    elif cid=='dg-03bcc8878489':
        name='inverse thiospinel Ni[Co,Ni]2S4'
        s=spinel(9.43,.258)
        bytag={'Fe':list(range(4)),'Zn':[4,5],'O':list(range(6,14))}
    elif cid=='dg-519a6f429253':
        name='layered rocksalt Li(Fe,Ir,Li)O2'
        s=rhombo_layer(3.02,14.45,.241,'Li','Fe')
        bytag={'Fe':[0],'Li':[1],'O':[2,3]}
    elif cid=='dg-04bac39df641':
        name='cubic perovskite Sr(Fe,Sn)O3'
        s=tagged(Lattice.cubic(3.96),
                 [[.5]*3,[.5,.5,0],[.5,0,.5],[0,.5,.5],[0,0,0]],
                 ['Fe','O','O','O','Sr'])
        bytag={'Fe':[0],'O':[1,2,3],'Sr':[4]}
    elif cid=='dg-03f8e60e29b5':
        name='trirutile Sb(Nb,Ti)2O6'
        u=.305
        positions=[];tags=[]
        for k in range(3):
            positions.extend([[0,0,k/3],[.5,.5,(k+.5)/3]])
            tags.extend(['Sb' if k==0 else 'Ti']*2)
            positions.extend([[u,u,k/3],[-u,-u,k/3],
                              [.5+u,.5-u,(k+.5)/3],[.5-u,.5+u,(k+.5)/3]])
            tags.extend(['O']*4)
        s=tagged(Lattice.tetragonal(4.75,9.35),positions,tags)
        bytag={'Ti':list(range(4)),'O':list(range(4,16)),'Sb':[16,17]}
    elif cid=='dg-198014c481d6':
        name='elpasolite K2NaV(O,F)6'
        s=elpasolite(8.20,'V',.236)
        bytag={'F':list(range(6)),'K':[6,7],'Na':[8],'V':[9]}
    elif cid=='dg-08974520b3ab':
        name='beta-pyrochlore Cs(Co,W)2(O,F)6'
        s=spacegroup('Fd-3m:2',Lattice.cubic(10.50),['Cs','W','O'],
                     [[.375]*3,[0]*3,[.314,.125,.125]])
        bytag={'W':list(range(4)),'Cs':[4,5],'O':list(range(6,18))}
    elif cid=='dg-187c60967449':
        name='body-centred tetragonal beta-Sn/Sb solid solution'
        s=spacegroup('I41/amd:2',Lattice.tetragonal(5.91,3.23),['Sn'],[[0,.75,.125]])
        bytag={'Sn':[0,1]}
    elif cid=='dg-12aacf5adea1':
        name='L21-derived Ni2MnSb Heusler alloy with antisite disorder'
        a=6.00
        s=tagged([[0,a/2,a/2],[a/2,0,a/2],[a/2,a/2,0]],
                 [[0]*3,[.25]*3,[.5]*3,[.75]*3],['Mn','Ni','Sb','Cu'])
        bytag={'Mn':[0],'Ni':[1],'Sb':[2],'Cu':[3]}
    elif cid=='dg-079c597dd7cf':
        name='MnP-type Cr(As,Sb)'
        s=spacegroup(62,Lattice.orthorhombic(5.75,3.53,6.25),['Cr','As'],
                     [[.004,.25,.200],[.200,.25,.585]])
        bytag={'As':list(range(4)),'Cr':list(range(4,8))}
    elif cid=='dg-0667f3a19264':
        name='pseudobrookite (Sc,Ti)3O5'
        s=spacegroup(63,Lattice.orthorhombic(3.80,9.90,10.20),
                     ['Sc','Ti','O','O','O'],
                     [[0,.19,.25],[0,.135,.565],[0,.75,.25],
                      [0,.04,.116],[0,.31,.070]])
        bytag={'O':list(range(10)),'Ti':list(range(10,14)),'Sc':[14,15]}
    elif cid=='dg-57db87ae88b3':
        name='tetragonal zincblende-derived (Co,Cu,Ge)Se tetrahedral network'
        a=5.69;c=1.01*a
        s=tagged([[0,a/2,c/2],[a/2,0,c/2],[a/2,a/2,0]],[[0]*3,[.25]*3],['Cu','Se'])
        bytag={'Cu':[0],'Se':[1]}
    elif cid=='dg-0648cd6e16a5':
        name='Zn-linked Os ligand octahedra (exploratory oxynitride model)'
        # Two octahedra connected through the Zn-containing interstitial network.
        positions=[[0,0,0],[.5,.5,.5],[.25,.25,.25]]
        tags=['Os','Os','Zn']
        for center in [[0,0,0],[.5,.5,.5]]:
            for axis in range(3):
                for sign in [-1,1]:
                    p=np.array(center,dtype=float);p[axis]+=sign*1.92/6.55
                    positions.append(p.tolist());tags.append('N' if len(tags)<7 else 'O')
        s=tagged(Lattice.cubic(6.55),positions,tags)
        bytag={'N':list(range(4)),'O':list(range(4,12)),'Os':[12,13],'Zn':[14]}
    else:
        raise ValueError('No prototype specified for '+cid)
    expected=Counter({k:len(v) for k,v in bytag.items()})
    actual=Counter(x.specie.symbol for x in s)
    if expected!=actual or len(s)!=len(vectors):
        raise ValueError(f'{cid}: prototype count mismatch {actual} versus {expected}')
    cursor=defaultdict(int)
    species=[]
    for site in s:
        tag=site.specie.symbol
        species.append(vectors[bytag[tag][cursor[tag]]]);cursor[tag]+=1
    return Structure(s.lattice,species,s.frac_coords),name


def write_cif(structure,path):
    CifWriter(structure,significant_figures=12).write_file(path)


def exact_vectors(structure,case):
    unused=list(case['occupancy_vectors']);result=[]
    for site in structure:
        vec={e.symbol:p for e,p in site.species.items()}
        i=next(i for i,v in enumerate(unused) if set(v)==set(vec) and
               all(abs(float(Fraction(v[e]))-vec[e])<5e-7 for e in v))
        result.append({e:Fraction(p) for e,p in unused.pop(i).items()})
    assert not unused
    return result


def anchors(average,case):
    matrix=np.array(case['supercell_matrix'],dtype=int)
    assert np.array_equal(matrix,np.diag(np.diag(matrix))) and (np.diag(matrix)>0).all()
    offsets=list(itertools.product(*(range(int(x)) for x in np.diag(matrix))))
    records=[{'parent_site_index':p,'cell_offset':list(off)}
             for p in range(len(average)) for off in offsets]
    frac=np.mod(np.array([(average[r['parent_site_index']].frac_coords+r['cell_offset'])@
                         np.linalg.inv(matrix) for r in records]),1)
    return Lattice(matrix@average.lattice.matrix),frac,records


def graph(average,vectors,cell,frac,records):
    """Independently build the specified three-shell mixed-site pair graph."""
    mixed=[i for i,r in enumerate(records) if len(vectors[r['parent_site_index']])>1]
    elements=sorted({e for v in vectors for e in v})
    element_index={e:i for i,e in enumerate(elements)};k=len(elements)
    limits=np.ceil(6*np.linalg.norm(np.linalg.inv(cell.matrix),axis=0)+1).astype(int)
    pairs=defaultdict(Counter)
    f=frac[mixed]
    vkey=lambda v:tuple(sorted((e,round(float(p),6)) for e,p in v.items()))
    for image in itertools.product(*(range(-int(n),int(n)+1) for n in limits)):
        distances=np.linalg.norm((f[:,None,:]-f[None,:,:]+image)@cell.matrix,axis=-1)
        for a,b in np.argwhere((distances>0)&(distances<=6+1e-8)):
            i,j=mixed[a],mixed[b]
            if i==j:continue
            d=round(float(distances[a,b]),8)
            if d>6:continue
            d=round(d,3)
            pi,pj=records[i]['parent_site_index'],records[j]['parent_site_index']
            pairs[(d,vkey(vectors[pi]),vkey(vectors[pj]))][(i,j)]+=1
    shells=sorted({x[0] for x in pairs})[:3]
    selected=sorted(g for g in pairs if g[0] in shells)
    if not selected:raise RuntimeError('No informative mixed/mixed group')
    m=len(records)//len(average)
    expected=np.zeros((len(selected),k*k));sizes=[]
    left=[];right=[];group=[];weight=[]
    for g,key in enumerate(selected):
        edges=pairs[key];sizes.append(sum(edges.values()))
        for (i,j),w in sorted(edges.items()):
            left.append(i);right.append(j);group.append(g);weight.append(w)
            pi,pj=records[i]['parent_site_index'],records[j]['parent_site_index']
            for a,pa in vectors[pi].items():
                for b,pb in vectors[pj].items():
                    q=(m*pa)*(m*pb-int(a==b))/(m*(m-1)) if pi==pj else pa*pb
                    expected[g,element_index[a]*k+element_index[b]]+=w*float(q)
    return {'left':np.array(left),'right':np.array(right),'group':np.array(group),
            'weight':np.array(weight),'expected':expected,'sizes':np.array(sizes),
            'elements':elements,'element_index':element_index,'shells':shells,
            'group_keys':selected}


def occupation_initial(vectors,m,element_index,rng,nconfig=4):
    rows=[]
    for _ in range(nconfig):
        row=[]
        for v in vectors:
            labels=[]
            for e,p in sorted(v.items()):
                count=m*p
                assert count.denominator==1
                labels.extend([element_index[e]]*int(count))
            row.extend(rng.permutation(labels))
        rows.append(row)
    return np.array(rows,dtype=int)


def pair_counts(z,g):
    k=len(g['elements']);result=np.zeros(g['expected'].size)
    for row in z:
        cats=g['group']*k*k+row[g['left']]*k+row[g['right']]
        result+=np.bincount(cats,weights=g['weight'],minlength=len(result))
    return result.reshape(g['expected'].shape)


def tv_errors(counts,g):
    return .5*np.abs(counts/4-g['expected']).sum(axis=1)/g['sizes']


def objective(counts,g):
    tv=tv_errors(counts,g)
    # Favor margin on the mean as well as preventing an isolated bad group.
    return float(tv.mean()+2*np.maximum(tv-.17,0).sum())


def configurations_unique(z,g,cell,frac):
    matcher=StructureMatcher(ltol=.01,stol=.1,angle_tol=1,
                             primitive_cell=False,scale=False,attempt_supercell=False)
    structures=[Structure(cell,[g['elements'][i] for i in row],frac) for row in z]
    return not any(matcher.fit(structures[i],structures[j])
                   for i,j in itertools.combinations(range(4),2))


def optimize_occupations(vectors,m,g,cell,frac,rng,max_steps=90000,restarts=24):
    k=len(g['elements']);n=m*len(vectors)
    parents=[p for p,v in enumerate(vectors) if len(v)>1]
    # Cache affected edge sets for every possible within-parent exchange.
    swaps=[]
    for p in parents:
        for a,b in itertools.combinations(range(p*m,(p+1)*m),2):
            edge=np.flatnonzero((g['left']==a)|(g['left']==b)|(g['right']==a)|(g['right']==b))
            swaps.append((a,b,edge))
    best_global=None;best_global_score=np.inf
    for attempt in range(restarts):
        z=occupation_initial(vectors,m,g['element_index'],rng)
        counts=pair_counts(z,g);score=objective(counts,g)
        best=z.copy();best_score=score
        for step in range(max_steps):
            if step%1000==0:
                tv=tv_errors(counts,g)
                if tv.mean()<=.046+1e-12 and tv.max()<=.19+1e-12:
                    if configurations_unique(z,g,cell,frac):
                        return z,{'steps':step,'restart':attempt,'mean_tv':float(tv.mean()),
                                  'max_tv':float(tv.max()),'shells_A':g['shells']}
            c=int(rng.integers(4));a,b,edge=swaps[int(rng.integers(len(swaps)))]
            row=z[c]
            if row[a]==row[b]:continue
            left=g['left'][edge];right=g['right'][edge]
            base=g['group'][edge]*k*k
            old=base+row[left]*k+row[right]
            row[a],row[b]=row[b],row[a]
            new=base+row[left]*k+row[right]
            delta=np.bincount(new,weights=g['weight'][edge],minlength=counts.size)-np.bincount(old,weights=g['weight'][edge],minlength=counts.size)
            delta=delta.reshape(counts.shape)
            trial=counts+delta;new_score=objective(trial,g)
            # Repeated cooling cycles allow different occupation basins.
            phase=(step%15000)/15000
            temperature=.018*(1-phase)**3+.00008
            if new_score<=score or rng.random()<np.exp(min(0,(score-new_score)/temperature)):
                counts=trial;score=new_score
                if score<best_score-1e-12:
                    best=z.copy();best_score=score
            else:row[a],row[b]=row[b],row[a]
        counts=pair_counts(best,g);tv=tv_errors(counts,g)
        unique=configurations_unique(best,g,cell,frac)
        print(f'  attempt {attempt}: meanTV={tv.mean():.6f}, maxTV={tv.max():.6f}, unique={unique}',flush=True)
        if unique and best_score<best_global_score:
            best_global=best.copy();best_global_score=best_score
        if unique and tv.mean()<=.05+1e-10 and tv.max()<=.20+1e-10:
            return best,{'steps':max_steps,'restart':attempt,'mean_tv':float(tv.mean()),
                         'max_tv':float(tv.max()),'shells_A':g['shells']}
    raise RuntimeError(f'Could not find a valid unique ensemble; best score {best_global_score}')


def generate_case(case,output,seed):
    directory=output/case['case_id'];directory.mkdir(parents=True,exist_ok=True)
    s,name=prototype(case)
    write_cif(s,directory/'average.cif')
    # CIF parsers sort atoms. All indices refer to parsed order throughout.
    average=Structure.from_file(directory/'average.cif')
    vectors=exact_vectors(average,case)
    cell,frac,records=anchors(average,case)
    g=graph(average,vectors,cell,frac,records)
    case_seed=int.from_bytes(hashlib.sha256((str(seed)+case['case_id']).encode()).digest()[:8],'little')
    rng=np.random.default_rng(case_seed)
    m=len(records)//len(average)
    z,stats=optimize_occupations(vectors,m,g,cell,frac,rng)
    configurations=[]
    for c,row in enumerate(z,1):
        structure=Structure(cell,[g['elements'][int(i)] for i in row],frac)
        filename=f'config_{c}.cif';write_cif(structure,directory/filename)
        parsed=Structure.from_file(directory/filename)
        distances=cell.get_all_distances(parsed.frac_coords,frac)
        index=distances.argmin(axis=1)
        assert len(set(index))==len(index) and distances[np.arange(len(index)),index].max()<1e-7
        configurations.append({'file':filename,'mapping':[records[int(i)] for i in index]})
    manifest={'case_id':case['case_id'],'method':name+'; fixed-count four-member pair-statistic occupation annealing',
              'seed':seed,'case_seed':case_seed,'prototype':name,'occupation_optimization':stats,
              'physical_evaluation':{'performed':False,'reason':'No energy-query interface or trained potential used.'},
              'configurations':configurations}
    (directory/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print(f"  completed {len(average)} -> {len(frac)} sites, TV {stats['mean_tv']:.6f}/{stats['max_tv']:.6f}",flush=True)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--cases',type=Path,default=Path('cases.json'))
    p.add_argument('--output',type=Path,default=Path('outputs'))
    p.add_argument('--seed',type=int,default=20261220)
    p.add_argument('--only',help='Optional comma-separated case IDs for development')
    p.add_argument('--inspect',action='store_true',help='Print prototype counts and geometry only')
    a=p.parse_args();cases=json.loads(a.cases.read_text())['cases']
    if a.only:cases=[c for c in cases if c['case_id'] in a.only.split(',')]
    warnings.filterwarnings('ignore',category=UserWarning)
    for i,case in enumerate(cases,1):
        print(f"[{i}/{len(cases)}] {case['case_id']} {case['formula']}",flush=True)
        if a.inspect:
            s,name=prototype(case)
            d=s.distance_matrix;np.fill_diagonal(d,np.inf)
            print(f'  {name}: {len(s)} sites, density {s.density:.3f}, dmin {d.min():.3f}',flush=True)
        else:generate_case(case,a.output,a.seed)


if __name__=='__main__':main()
