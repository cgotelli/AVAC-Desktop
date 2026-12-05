"""Run the acceptance basin with zero inflow to detect initialization waves."""
from pathlib import Path
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import numpy as np

sys.path.insert(0, str(Path.cwd()))
from avac_desktop.core.runtime_execution import runtime_solver
from avac_desktop.wave import WaveResults

record = sorted(Path.cwd().parent.glob("acceptance-*/result.json"))[-1]
source = Path(json.loads(record.read_text())["wave"])
target = record.parent / "lake-rest"
shutil.copytree(source, target)  # Never overwrite a prior check or original run.
metadata = json.loads((target / ".avac_qgis_wave_run.json").read_text())
runtime = Path(metadata["runtime"])
inflow = target / "CL/shore_inflow.data"
lines = inflow.read_text().splitlines()
nt, nc = map(int, lines[0].split())
assert len(lines) == 2 + nc * (nt + 1)
for c in range(nc):
    start = 3 + c * (nt + 1)
    lines[start:start+nt] = ["0 0 0"] * nt
inflow.write_text("\n".join(lines) + "\n")
environment = dict(os.environ, OMP_NUM_THREADS="2")
environment["PATH"] = os.pathsep.join((str(runtime / "bin"), str(runtime / "lib"), environment["PATH"]))
with (target / "rest-test.log").open("w") as log:
    subprocess.run([str(runtime_solver(runtime))], cwd=target / "Wave/_output",
                   env=environment, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=120)
maximum = 0.
with contextlib.redirect_stdout(io.StringIO()):
    results = WaveResults(target)
    for i in range(len(results.discovery.frames)):
        time, raster = results.raster("surface_displacement", i)
        assert not np.isinf(raster.z).any()
        maximum = max(maximum, float(np.nanmax(np.abs(raster.z))))
assert maximum < 1.e-10, f"Lake at rest moved by {maximum} m"
report = dict(frames=len(results.discovery.frames), duration_s=time, max_displacement_m=maximum)
(target / "rest-check.json").write_text(json.dumps(report, indent=2))
print(json.dumps(report, indent=2))
