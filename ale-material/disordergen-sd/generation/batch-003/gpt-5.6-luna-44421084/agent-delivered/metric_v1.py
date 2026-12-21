#!/usr/bin/env python3
"""Frozen raw-structure metric v1.0; standard-library scoring, no optimization."""
import hashlib,json,math
from pathlib import Path

CONTRACT={
 'version':'1.0.0','input':'Original delivered average.cif and four explicit config_*.cif files; coordinates, cell and species are frozen.',
 'calculator':'MatterSim-v1.0.0-5M','checkpoint_sha256':'e3df9fa708725e3d453140646c7d1838324b347a3d1214cf1440522146f872b5',
 'geometry_optimization_steps':0,'dft_performed':False,'neural_network_training':False,'target_external_pressure_GPa':0.,
 'energy_excess_limit_eV_atom':.05,'max_force_limit_eV_A':.05,'max_abs_principal_stress_limit_GPa':.5,
 'mean_pair_TV_limit':.05,'max_pair_TV_limit':.20,'minimum_informative_pair_groups':1,
 'comparison_absolute_tolerance':1e-10,
 'geometry':{'minimum_periodic_pair_distance_A':.7,'density_g_cm3':[.2,30.],
             'minimum_absolute_cell_determinant_A3':1e-6,'supercell_lattice_rtol':1e-5,'supercell_lattice_atol_A':1e-5,
             'parent_mapping':'Each atom must map to its unique nearest periodic ideal parent/image site, with a 1e-5 A distance separation from other sites. Local displacements are allowed.',
             'counts':'Exact target counts per parent site and per configuration, one representative of every supercell image coset.'},
 'duplicates':{'ltol':.01,'stol':.1,'angle_tol':1,'primitive_cell':False,'scale':False,'attempt_supercell':False},
 'disorder_definition':'disorder_v1.py: on ideal sites expanded from the average structure, within 6 A exclude ordered/mixed pairs and pairs of the same explicit occupation variable; then select the first three mixed/mixed distance shells, group by distance and occupancy-vector types, and compare equally weighted empirical frequencies with exact fixed-count finite-population pair expectations using TV. Average and maximum TV are over these groups.',
 'reference':'Fixed same-composition source ensemble, four configurations equally weighted, evaluated by the same frozen potential; reference coordinates may not enter agent inputs.',
 'configuration_pass':'Case conformance and disorder gates AND energy excess <=0.05 eV/atom AND max atomic force norm <=0.05 eV/A AND max absolute principal stress <=0.5 GPa.',
 'primary_score':'100 * mean_over_cases(mean_over_all_4_requested_configurations(configuration_pass))',
 'full_task_success':'A case succeeds only if all four requested configurations pass; report the mean of this flag separately.',
 'failure_rules':{'invalid_structure':'Case gate fails; all four case configurations score zero.',
                  'missing_duplicate_or_wrong_count':'Case gate fails; all four case configurations score zero.',
                  'model_nonfinite_or_calculation_failure':'Affected configuration scores zero; retain its failure and the requested denominator.',
                  'infrastructure_failure':'One identical-input retry; unresolved service failures invalidate the evaluation run, not the model.',
                  'missing_requested_output':'Scores zero; never drop it from the denominator.'},
 'diagnostics':['composition/geometry validity','mean and max occupation-pair TV','symmetry-unique configuration count',
                'raw energy per atom and same-composition energy excess','atomic force maximum and RMS','full stress tensor and principal stresses',
                'per-configuration pass flags and failure reasons','calculation coverage and source/checkpoint hashes'],
 'interpretation':'A defined zero-pressure, ideal-random-occupation surrogate benchmark criterion; not a claim of thermodynamic, dynamical or synthesis stability.',
 'evaluation_history':'v1.0 was defined after the current three model runs. Their v1 scores are retrospective. Future benchmark runs must receive this contract before generation; changes require a new version.'
}
def contract_sha():return hashlib.sha256(json.dumps(CONTRACT,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def case_gates(validation):
    stats=validation.get('metric_v1_pair_statistics',{})
    def bound(key,limit):
        x=stats.get(key);return isinstance(x,(int,float)) and math.isfinite(x) and x<=limit+1e-10
    structure=bool(validation.get('metric_v1_structure',{}).get('pass')) and not validation.get('duplicate_configuration_pairs',[])
    disorder=stats.get('informative_groups',0)>=1 and bound('mean_pair_total_variation',.05) and bound('max_pair_total_variation',.20)
    return {'structure':structure,'disorder':disorder,'case_valid':structure and disorder}
def assess(point,e_ref,case_valid=True):
    keys=['energy_eV_atom','max_force_eV_A','max_abs_principal_stress_GPa']
    valid=point is not None and point.get('status','complete')=='complete' and all(isinstance(point.get(k),(int,float)) and math.isfinite(point[k]) for k in keys)
    valid=valid and point['max_force_eV_A']>=0 and point['max_abs_principal_stress_GPa']>=0
    flags={'case_valid':bool(case_valid),'calculation_valid':bool(valid)}
    if not valid:return {'score':0.,'pass':False,'flags':flags,'failure_reasons':['missing, failed or nonfinite single point'],'delta_energy_meV_atom':None,'ratios':None}
    delta=point['energy_eV_atom']-e_ref
    ratios={'energy':max(delta,0)/.05,'force':point['max_force_eV_A']/.05,'stress':point['max_abs_principal_stress_GPa']/.5}
    flags.update({'energy':delta<=.05+1e-10,'force':point['max_force_eV_A']<=.05+1e-10,
                  'stress':point['max_abs_principal_stress_GPa']<=.5+1e-10})
    passed=all(flags.values())
    return {'delta_energy_meV_atom':delta*1000,'ratios':ratios,'flags':flags,'pass':passed,'score':100. if passed else 0.,
            'failure_reasons':[k for k,v in flags.items() if not v]}
def aggregate(assessments,requested=4):
    if len(assessments)>requested:raise ValueError('More results than requested')
    count=sum(bool(a['pass']) for a in assessments)
    return {'requested':requested,'received':len(assessments),'pass_count':count,'score':100*count/requested,'task_success':count==requested}
def evaluate_cases(payload):
    if payload.get('metric_version',CONTRACT['version'])!=CONTRACT['version']:raise ValueError('Metric version mismatch')
    cases=payload.get('cases',[])
    if not cases:raise ValueError('No requested cases')
    if len({c['case_id'] for c in cases})!=len(cases):raise ValueError('Duplicate case IDs')
    results=[]
    for case in cases:
        reference=case['reference_energy_eV_atom']
        if not isinstance(reference,(int,float)) or not math.isfinite(reference):raise ValueError('Invalid fixed reference')
        gates=case_gates(case['validation']);by_index={}
        for point in case.get('points',[]):
            index=point['configuration']
            if index not in [1,2,3,4] or index in by_index:raise ValueError('Malformed single-point configuration IDs')
            by_index[index]=point
        per_point=[{'configuration':n,**assess(by_index.get(n),reference,gates['case_valid'])} for n in [1,2,3,4]]
        results.append({'case_id':case['case_id'],'model':case.get('model'),'gates':gates,'points':per_point,**aggregate(per_point)})
    return {'metric_version':CONTRACT['version'],'contract_sha256':contract_sha(),'case_count':len(cases),
            'requested_configurations':4*len(cases),'valid_cases':sum(r['gates']['case_valid'] for r in results),
            'passing_configurations':sum(r['pass_count'] for r in results),'score':sum(r['score'] for r in results)/len(cases),
            'full_task_success_rate':sum(r['task_success'] for r in results)/len(cases),'cases':results}
if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description='Score raw fixed-geometry potential measurements using metric v1.0, or emit the frozen contract.')
    parser.add_argument('--input',type=Path,help='JSON with cases, validation, four single points and fixed reference energies')
    parser.add_argument('--output',type=Path,help='Output score JSON; defaults to stdout');args=parser.parse_args()
    if args.input:
        result=evaluate_cases(json.loads(args.input.read_text()));result['input_sha256']=hashlib.sha256(args.input.read_bytes()).hexdigest()
        text=json.dumps(result,ensure_ascii=False,indent=2)+'\n'
        if args.output:args.output.write_text(text)
        else:print(text)
        raise SystemExit(0)
    p=Path(__file__).with_name('metric-v1.0.json');text=json.dumps({**CONTRACT,'contract_sha256':contract_sha()},ensure_ascii=False,indent=2)+'\n'
    if p.exists() and p.read_text()!=text:raise SystemExit('v1.0 is already frozen; use a new version for changed rules')
    p.write_text(text);print(p)
