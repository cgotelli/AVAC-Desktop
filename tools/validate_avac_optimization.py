"""Run the bounded binary64 regression matrix against an explicit reference.

Requires independently built --audit executables. Runs sequentially, retains
every log/result, and can resume completed experiments without overwriting them.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
CASES = [
    ('uniform-voellmy',[]),
    ('uniform-coulomb',['--model','Coulomb']),
    ('uniform-cohesive',['--model','cohesive_Voellmy']),
    ('amr-voellmy',['--levels','2']),
    ('amr-coulomb',['--levels','2','--model','Coulomb']),
    ('amr-cohesive',['--levels','2','--model','cohesive_Voellmy']),
    ('zoned-corrections',['--zoned','--corrections','--model','cohesive_Voellmy']),
    ('mostly-wet',['--scenario','wet']),
    ('narrow',['--scenario','narrow','--duration','12']),
    ('late-voellmy',['--duration','30']),
]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace',type=Path,required=True)
    parser.add_argument('--reference-solver',type=Path,required=True)
    parser.add_argument('--candidate-solver',type=Path,required=True)
    parser.add_argument('--label',required=True)
    parser.add_argument('--reference-name',default='reference-v2-t1')
    parser.add_argument('--resources',type=Path)
    parser.add_argument('--case',action='append',choices=[name for name,_ in CASES])
    args=parser.parse_args()
    workspace=args.workspace.resolve()
    workspace.mkdir(parents=True,exist_ok=True)
    environment=os.environ.copy()
    environment['OPENBLAS_NUM_THREADS']='1'
    prefix=Path(sys.prefix)
    share=prefix/'Library/share' if os.name == 'nt' else prefix/'share'
    environment['PROJ_DATA']=str(share/'proj')
    environment['GDAL_DATA']=str(share/'gdal')
    base=[sys.executable,str(ROOT/'tools/profile_avac.py'),'--workspace',str(workspace)]
    reference=args.reference_solver.resolve(strict=True)
    candidate=args.candidate_solver.resolve(strict=True)
    reference_hash=hashlib.sha256(reference.read_bytes()).hexdigest()
    candidate_hash=hashlib.sha256(candidate.read_bytes()).hexdigest()
    results=[]

    def invoke(command, log):
        with log.open('wb') as stream:
            subprocess.run(base+command,cwd=ROOT,env=environment,stdout=stream,stderr=subprocess.STDOUT,check=True)

    def run(case,name,solver,expected_hash,threads,extra):
        path=workspace/case/'experiments'/name/'measurement.json'
        if not path.exists():
            invoke(['run','--case',case,'--name',name,'--solver',str(solver),
                    '--threads',str(threads),'--audit','--compress-audit',*extra],workspace/f'{case}-{name}.log')
        result=json.loads(path.read_text())
        if not result['success'] or result['solver_sha256'] != expected_hash or not result.get('audit'):
            raise ValueError(f'Existing experiment is not a passing matching audit: {path}')
        if solver==candidate:
            comparison=result.get('native_comparison',{})
            if not (comparison.get('bitwise_equal') and comparison.get('compared_diagnostic_grids',0)>0
                    and result.get('byte_identical_fixed_grid_outputs')):
                raise ValueError(f'Incomplete equivalence evidence: {path}')
        return result

    for case,extra in CASES:
        if args.case and case not in args.case:continue
        print('Validating',case,flush=True)
        if not (workspace/case/'case.json').exists():
            resources=['--resources',str(args.resources)] if args.resources else []
            invoke(['prepare','--name',case,'--case','synthetic','--cell','1',
                    '--duration','8','--frames','5','--gauges',*extra,*resources],workspace/f'{case}-prepare.log')
        run(case,args.reference_name,reference,reference_hash,1,[])
        comparisons=[('--threads1',1,[]),('--threads4',4,[])]
        if '--levels' not in extra:
            comparisons.append(('--partition40',4,['--max1d','40']))
        for suffix,threads,options in comparisons:
            name=args.label+suffix
            result=run(case,name,candidate,candidate_hash,threads,
                       ['--reference',args.reference_name,'--require-equal',*options])
            results.append(dict(case=case,name=name,**result['native_comparison']))
            print('  Passed',name,result['native_comparison']['snapshots'],'snapshots',flush=True)
        (workspace/f'validation-{args.label}.json').write_text(json.dumps(dict(
            reference_sha256=reference_hash,candidate_sha256=candidate_hash,results=results),indent=2)+'\n')
    print('MATRIX COMPLETE',len(results),'comparisons',flush=True)


if __name__=='__main__':main()
