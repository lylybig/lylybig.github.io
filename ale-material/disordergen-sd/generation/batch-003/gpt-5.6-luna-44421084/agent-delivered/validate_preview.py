#!/usr/bin/env python3
"""Read-only, generic-matrix validation. No source structures or physics oracle."""
import argparse,itertools,json,warnings
from fractions import Fraction
from pathlib import Path
import numpy as np
from pymatgen.core import Structure
from pymatgen.analysis.structure_matcher import StructureMatcher
import structure_v1,disorder_v1

def exact_vectors(parent,case):
    remaining=list(case['occupancy_vectors']);out=[]
    for site in parent:
        values={e.symbol:float(p) for e,p in site.species.items()}
        match=next((i for i,v in enumerate(remaining) if set(v)==set(values) and all(abs(float(Fraction(v[e]))-values[e])<5e-7 for e in v)),None)
        if match is None:raise ValueError('Average occupancies mismatch exact input')
        out.append({e:Fraction(p) for e,p in remaining.pop(match).items()})
    if remaining:raise ValueError('Missing average sites')
    return out

def frame(structure,path,vectors=None):
    return {'cif_path':str(path),'lattice':structure.lattice.matrix.tolist(),'sites':[
        {'species':vectors[i] if vectors is not None else {e.symbol:float(p) for e,p in s.species.items()},'xyz':s.coords.tolist(),'frac_coords':s.frac_coords.tolist()} for i,s in enumerate(structure)]}

def geometry(structure):
    d=structure.distance_matrix.copy();np.fill_diagonal(d,np.inf)
    images=np.array([v for v in itertools.product(range(-2,3),repeat=3) if any(v)])
    minimum=min(float(d.min()),float(np.linalg.norm(images@structure.lattice.get_lll_reduced_lattice().matrix,axis=1).min()))
    close=structure.get_neighbor_list(.7)[3]
    if len(close):minimum=min(minimum,float(np.min(close)))
    return {'minimum_periodic_distance_A':minimum,'density_g_cm3':float(structure.density)}

def validate_case(case,root):
    result={'case_id':case['case_id'],'formula':case['formula'],'pass':False};visual={'case_id':case['case_id'],'frames':[]}
    try:
        directory=root/case['case_id'];parent=Structure.from_file(directory/'average.cif');vectors=exact_vectors(parent,case)
        manifest=json.loads((directory/'manifest.json').read_text())
        entries=manifest['configurations']
        if len(entries)!=4 or len({e['file'] for e in entries})!=4:raise ValueError('Four distinct named configuration files required')
        if any(Path(e['file']).name!=e['file'] for e in entries):raise ValueError('Configuration paths must be basenames')
        configurations=[Structure.from_file(directory/e['file']) for e in entries]
        matcher=StructureMatcher(ltol=.01,stol=.1,angle_tol=1,primitive_cell=False,scale=False,attempt_supercell=False)
        duplicates=[[i+1,j+1] for i,j in itertools.combinations(range(4),2) if matcher.fit(configurations[i],configurations[j])]
        visual['frames']=[frame(parent,directory/'average.cif',vectors)]+[frame(s,directory/e['file']) for s,e in zip(configurations,entries)]
        legacy={'average_geometry':geometry(parent),'configuration_geometry':{e['file']:geometry(s) for s,e in zip(configurations,entries)},'duplicate_configuration_pairs':duplicates}
        structural=structure_v1.validate(case,visual,manifest,legacy)
        stats=disorder_v1.pair_statistics(visual,manifest)
        disorder=stats['informative_groups']>=1 and stats['mean_pair_total_variation']<=.05+1e-10 and stats['max_pair_total_variation']<=.2+1e-10
        result.update({'metric_v1_structure':structural,'metric_v1_pair_statistics':stats,'duplicate_configuration_pairs':duplicates,'geometry':legacy,
                       'structure_pass':structural['pass'] and not duplicates,'disorder_pass':disorder,'pass':bool(structural['pass'] and not duplicates and disorder)})
    except Exception as e:result['error']=type(e).__name__+': '+str(e)
    return result,visual

def main():
    p=argparse.ArgumentParser();p.add_argument('--cases',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--report',type=Path,required=True);p.add_argument('--viewer-data',type=Path);a=p.parse_args()
    reports=[];visuals=[]
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        for case in json.loads(a.cases.read_text())['cases']:
            r,v=validate_case(case,a.output);reports.append(r);visuals.append(v)
    result={'cases_total':len(reports),'cases_passed':sum(r['pass'] for r in reports),'cases':reports,
            'physics_computed':False,'count_arithmetic':'Exact rational task occupancies matched to parsed average sites; supports all integer input supercell matrices.'}
    a.report.write_text(json.dumps(result,indent=2)+'\n')
    if a.viewer_data:
        a.viewer_data.write_text(json.dumps({'cases':visuals},default=lambda x:float(x) if isinstance(x,Fraction) else str(x))+'\n')
    print(json.dumps({k:result[k] for k in ['cases_total','cases_passed','physics_computed']}))
    raise SystemExit(0 if result['cases_passed']==result['cases_total'] else 1)

if __name__=='__main__':main()
