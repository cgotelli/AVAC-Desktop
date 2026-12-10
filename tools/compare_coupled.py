"""Strict comparison of two explicitly selected coupled acceptance results."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
import yaml

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from profile_avac import output_hashes


def compare(reference: Path, candidate: Path) -> dict:
    a,b=(json.loads(path.read_text()) for path in (reference,candidate))
    report={}
    for kind,directory in [('avac','AVAC'),('wave','Wave')]:
        ao=Path(a[kind])/directory/'_output'
        bo=Path(b[kind])/directory/'_output'
        ah,bh=output_hashes(ao),output_hashes(bo)
        if not ah or ah!=bh:
            raise ValueError(f'{kind} scientific output files differ')
        report[kind]=dict(byte_identical=True,files=len(ah))
    ar,br=Path(a['wave']),Path(b['wave'])
    for relative in ('CL/shoreline_faces.txt','CL/active_shoreline_faces.txt',
                     'CL/internal_inflow.data','CL/shore_inflow.data',
                     'Topo/mask.asc','Topo/topography_lake.asc'):
        if (ar/relative).read_bytes()!=(br/relative).read_bytes():
            raise ValueError('Coupling geometry, timing or sources changed: '+relative)
    summaries=[yaml.safe_load((root/'CL/summary_config.yaml').read_text()) for root in (ar,br)]
    for summary in summaries:
        summary.pop('source_avac_run',None)
    if summaries[0]!=summaries[1]:
        raise ValueError('Coupling mass/momentum ledger changed')
    report['coupling']=dict(byte_identical=True,ledger=summaries[0])
    from avac_desktop import wave
    from avac_desktop.core.runtime import validate_runtime
    runtime=Path(b['runtimes']['WAVE'])
    validate_runtime(runtime)
    wave.ensure_runtime=lambda kind='WAVE':runtime
    histories=[]
    for root in (ar,br):
        results=wave.WaveResults(root)
        rows=[]
        for index in range(len(results.discovery.frames)):
            time,raster=results.raster('surface_displacement',index)
            values=raster.z
            if np.isinf(values).any():raise ValueError('Non-finite wave surface')
            rows.append([time,float(np.nanmax(np.abs(values))),
                         float(np.nansum(values)),float(values[values.shape[0]//2,values.shape[1]*3//4])])
        histories.append(np.asarray(rows))
    if not np.array_equal(histories[0],histories[1],equal_nan=True):
        raise ValueError('Wave surface time histories changed')
    report['wave_surface_history_sha256']=hashlib.sha256(histories[0].tobytes()).hexdigest()
    return report


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference',type=Path,required=True)
    parser.add_argument('--candidate',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    report=compare(args.reference,args.candidate)
    args.output.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    print(json.dumps(report,indent=2))
