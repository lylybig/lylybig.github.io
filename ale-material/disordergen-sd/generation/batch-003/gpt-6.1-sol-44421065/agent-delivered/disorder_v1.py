"""Finite-population TV on mixed/mixed, non-self occupation pairs only."""
import itertools
from collections import Counter
from pathlib import Path
import numpy as np

def pair_statistics(visual_case,manifest,cutoff=6.0,shell_count=3):
    frames={Path(f['cif_path']).name:f for f in visual_case['frames']};average=frames['average.cif'];parent=average['sites']
    entries=manifest['configurations'];first=frames[entries[0]['file']];mapping=entries[0]['mapping']
    m=len(first['sites'])//len(parent);assert m>=2 and len(parent)*m==len(first['sites'])
    mixed=[i for i,r in enumerate(mapping) if len(parent[r['parent_site_index']]['species'])>1]
    keys=[(mapping[i]['parent_site_index'],tuple(mapping[i]['cell_offset'])) for i in mixed]
    cell=np.array(first['lattice']);supercell=cell@np.linalg.inv(np.array(average['lattice']))
    frac=np.mod(np.array([(np.array(parent[mapping[i]['parent_site_index']]['frac_coords'])+mapping[i]['cell_offset'])@np.linalg.inv(supercell) for i in mixed]),1.)
    limits=np.ceil(cutoff*np.linalg.norm(np.linalg.inv(cell),axis=0)+1).astype(int)
    pairs=[]
    for image in itertools.product(*(range(-int(n),int(n)+1) for n in limits)):
        d=np.linalg.norm((frac[:,None,:]-frac[None,:,:]+image)@cell,axis=-1)
        for i,j in np.argwhere((d>0)&(d<=cutoff+1e-8)):
            if keys[i]==keys[j]:continue
            distance=round(round(float(d[i,j]),8),3)
            if round(float(d[i,j]),8)<=cutoff:pairs.append((distance,keys[i],keys[j]))
    shells=sorted({p[0] for p in pairs})[:shell_count]
    assignments=[]
    for entry in entries:
        sites=frames[entry['file']]['sites'];assignments.append({(r['parent_site_index'],tuple(r['cell_offset'])):next(iter(s['species'])) for r,s in zip(entry['mapping'],sites)})
    groups={}
    vector=lambda v:tuple(sorted((e,round(float(p),6)) for e,p in v.items()))
    for distance,ki,kj in pairs:
        if distance not in shells:continue
        pi,pj=ki[0],kj[0];vi=parent[pi]['species'];vj=parent[pj]['species']
        group=groups.setdefault((distance,vector(vi),vector(vj)),{'edges':0,'expected':Counter(),'observed':Counter()});group['edges']+=1
        for a,pa in vi.items():
            for b,pb in vj.items():
                probability=(m*pa)*(m*pb-int(a==b))/(m*(m-1)) if pi==pj else pa*pb
                group['expected'][a,b]+=probability
        for assignment in assignments:group['observed'][assignment[ki],assignment[kj]]+=1/len(assignments)
    errors=[]
    for g in groups.values():
        categories=set(g['expected'])|set(g['observed'])
        errors.append(.5*sum(abs(g['expected'][k]-g['observed'][k]) for k in categories)/g['edges'])
    return {'distance_shells_A':shells,'informative_groups':len(errors),'mean_pair_total_variation':float(np.mean(errors)) if errors else None,
            'max_pair_total_variation':max(errors) if errors else None,'mixed_mixed_nonself_only':True,'cutoff_A':cutoff,
            'scope':'Fixed-count ideal random occupations; ordered/mixed pairs and same explicit occupation variable are excluded before shell selection.'}
