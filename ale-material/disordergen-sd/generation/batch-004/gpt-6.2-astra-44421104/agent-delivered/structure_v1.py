"""Composition, geometry and nearest-parent identity; local displacements allowed."""
import itertools
from collections import Counter,defaultdict
from fractions import Fraction
from pathlib import Path
import numpy as np

def validate(case,visual,manifest,legacy_geometry):
    errors=[]
    try:
        frames={Path(f['cif_path']).name:f for f in visual['frames']};parent=frames['average.cif'];sites=parent['sites'];cell=np.array(parent['lattice'])
        vector=lambda v:tuple(sorted((e,round(float(Fraction(str(p))),6)) for e,p in v.items()))
        if len(sites)!=case['num_average_sites'] or Counter(vector(s['species']) for s in sites)!=Counter(vector(v) for v in case['occupancy_vectors']):errors.append('Average site count/occupancy mismatch')
        matrix=np.array(case['supercell_matrix']);m=int(round(abs(np.linalg.det(matrix))));inv=np.linalg.inv(matrix)
        def geometry(frame,metrics):
            c=np.array(frame['lattice']);f=np.array([s['frac_coords'] for s in frame['sites']])
            return np.isfinite(c).all() and np.isfinite(f).all() and abs(np.linalg.det(c))>1e-6 and metrics['minimum_periodic_distance_A']>=.7 and .2<=metrics['density_g_cm3']<=30
        if not geometry(parent,legacy_geometry['average_geometry']):errors.append('Invalid average geometry')
        entries=manifest['configurations']
        if manifest['case_id']!=case['case_id'] or len(entries)!=4 or len({e['file'] for e in entries})!=4:errors.append('Missing/repeated files or wrong case ID')
        for e in entries:
            frame=frames[e['file']];mapping=e['mapping'];n=len(frame['sites']);c=np.array(frame['lattice']);counts=defaultdict(Counter);offsets=defaultdict(list);anchors=[]
            if n!=case['explicit_atoms'] or len(mapping)!=n:raise ValueError('Wrong atom/mapping count')
            if not np.allclose(c,matrix@cell,rtol=1e-5,atol=1e-5):errors.append('Wrong supercell lattice')
            if not geometry(frame,legacy_geometry['configuration_geometry'][e['file']]):errors.append('Invalid explicit geometry')
            for s,r in zip(frame['sites'],mapping):
                p=r['parent_site_index'];off=np.array(r['cell_offset'])
                if not isinstance(p,int) or not 0<=p<len(sites) or off.shape!=(3,) or not np.array_equal(off,np.rint(off)):raise ValueError('Invalid parent/image mapping')
                if len(s['species'])!=1 or next(iter(s['species'].values()))!=1:errors.append('Fractional explicit atom')
                counts[p][next(iter(s['species']))]+=1;offsets[p].append(off);anchors.append((np.array(sites[p]['frac_coords'])+off)@inv)
            for p,s in enumerate(sites):
                expected={e:int(m*Fraction(str(v))) for e,v in s['species'].items()}
                if dict(counts[p])!=expected or len(offsets[p])!=m:errors.append('Per-parent count mismatch')
                for a,b in itertools.combinations(offsets[p],2):
                    difference=(a-b)@inv
                    if np.allclose(difference,np.rint(difference),rtol=0,atol=1e-8):errors.append('Repeated parent/image coset')
            frac=np.array([s['frac_coords'] for s in frame['sites']]);d=frac[:,None,:]-np.array(anchors)[None,:,:];d-=np.rint(d)
            own_upper=float(np.linalg.norm(d[np.arange(n),np.arange(n)]@c,axis=1).max())
            limits=np.ceil(own_upper*np.linalg.norm(np.linalg.inv(c),axis=0)+1).astype(int)
            distance=np.full((n,n),np.inf)
            for image in itertools.product(*(range(-int(k),int(k)+1) for k in limits)):
                distance=np.minimum(distance,np.linalg.norm((d+image)@c,axis=-1))
            own=np.diag(distance).copy();np.fill_diagonal(distance,np.inf)
            if not np.all(own+1e-5<distance.min(axis=1)):errors.append('Assigned parent/image is not the unique nearest ideal site')
        if legacy_geometry.get('duplicate_configuration_pairs',[]):errors.append('Symmetry-equivalent duplicate configurations')
    except Exception as exc:errors.append(type(exc).__name__+': '+str(exc))
    return {'pass':not errors,'errors':errors,'local_displacements_allowed':True,'mapping_rule':'Unique nearest periodically equivalent ideal parent/image site; no evaluator movement.'}
