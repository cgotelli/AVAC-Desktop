"""Run the acceptance basin with zero inflow to detect initialization waves."""
from pathlib import Path
import argparse
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from avac_desktop.core.runtime_execution import runtime_solver
from avac_desktop.wave import WaveResults

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--result',type=Path,required=True,help='Explicit acceptance result.json')
parser.add_argument('--output',type=Path,required=True)
parser.add_argument('--wave-runtime',type=Path)
parser.add_argument('--threads',type=int,default=2)
args=parser.parse_args()
record = args.result.resolve(strict=True)
source = Path(json.loads(record.read_text())["wave"])
target = args.output.resolve()
if target.exists():raise ValueError('Choose a new lake-rest output directory')
shutil.copytree(source, target)  # Never overwrite a prior check or original run.
output=target/'Wave/_output'
expected_frames=len(list(output.glob('fort.t[0-9]*')))
# The copied completed frames must not mask an early native STOP with exit 0.
for pattern in ('fort.[bqta][0-9]*','fgout*.b[0-9]*','fgout*.q[0-9]*',
                'fgout*.t[0-9]*','fgmax*.txt','gauge*.txt','timing.txt','fort.amr'):
    for path in output.glob(pattern):
        if not path.resolve().is_relative_to(target):raise ValueError('Unsafe copied output path')
        path.unlink()
metadata = json.loads((target / ".avac_qgis_wave_run.json").read_text())
runtime = args.wave_runtime.resolve(strict=True) if args.wave_runtime else Path(metadata["runtime"])
from avac_desktop import wave
wave.ensure_runtime=lambda kind='WAVE':runtime
solver=runtime_solver(runtime)
inflow = target / "CL/shore_inflow.data"
lines = inflow.read_text().splitlines()
nt, nc = map(int, lines[0].split())
assert len(lines) == 2 + nc * (nt + 1)
for c in range(nc):
    start = 3 + c * (nt + 1)
    lines[start:start+nt] = ["0 0 0"] * nt
inflow.write_text("\n".join(lines) + "\n")
environment = dict(os.environ, OMP_NUM_THREADS=str(args.threads))
environment["PATH"] = os.pathsep.join((str(runtime / "bin"), str(runtime / "lib"), environment["PATH"]))
if os.name!='nt':environment['LD_LIBRARY_PATH']=str(runtime/'lib')
with (target / "rest-test.log").open("w") as log:
    subprocess.run([str(solver)], cwd=target / "Wave/_output",
                   env=environment, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=120)
assert len(list(output.glob('fort.t[0-9]*')))==expected_frames and (output/'timing.txt').is_file(), 'Incomplete lake-rest run'
maximum = 0.
with contextlib.redirect_stdout(io.StringIO()):
    results = WaveResults(target)
    for i in range(len(results.discovery.frames)):
        time, raster = results.raster("surface_displacement", i)
        assert not np.isinf(raster.z).any()
        maximum = max(maximum, float(np.nanmax(np.abs(raster.z))))
assert maximum < 1.e-10, f"Lake at rest moved by {maximum} m"
from avac_desktop.geo import sha256_file
report = dict(frames=len(results.discovery.frames), duration_s=time, max_displacement_m=maximum,
              source_result=str(record),runtime=str(runtime),solver_sha256=sha256_file(solver),threads=args.threads)
(target / "rest-check.json").write_text(json.dumps(report, indent=2))
print(json.dumps(report, indent=2))
