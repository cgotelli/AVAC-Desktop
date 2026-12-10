"""Inspect the native initial AVAC grid without advancing a simulation."""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import os
import shutil
import subprocess
import tempfile
import re
from pathlib import Path

import numpy as np


@dataclass(frozen=True)
class MeshLayer:
    name: str
    # Columns: xlow, ylow, nx, ny, dx, dy, AMR level. No ghost cells.
    patches: np.ndarray
    layout_id: bytes


@dataclass(frozen=True)
class MeshSnapshot:
    layers: tuple[MeshLayer, ...] = ()
    notice: str = ""

def mesh_layer(name, patches):
    values = np.array(patches, dtype=np.float64).reshape((-1, 7))
    if (not len(values) or not np.isfinite(values).all() or
            (values[:, 2:7] <= 0).any() or
            (values[:, 2:4] > 1_000_000_000).any() or (values[:, 6] > 100).any() or
            (values[:, [2, 3, 6]] != np.floor(values[:, [2, 3, 6]])).any()):
        raise ValueError("Invalid solver mesh patch geometry.")
    with np.errstate(over='ignore', invalid='ignore'):
        if not np.isfinite(values[:, :2]+values[:, 2:4]*values[:, 4:6]).all():
            raise ValueError("Solver mesh extent is not finite.")
    values.setflags(write=False)
    return MeshLayer(name, values, hashlib.blake2b(values.tobytes(), digest_size=16).digest())


def read_initial_mesh(path):
    path = Path(path)
    if path.stat().st_size > 16*1024*1024:
        raise ValueError("Initial mesh exceeds the display size limit.")
    values = np.loadtxt(path, dtype=np.float64, ndmin=2)
    if values.ndim != 2 or values.shape[1] != 7 or not 0 < len(values) <= 50_000:
        raise ValueError("Invalid initial solver mesh geometry.")
    return MeshSnapshot((mesh_layer('AVAC', values),))


def _initialization_controls(path):
    """Request only t0 using the official Clawpack output controls."""
    text = path.read_text(encoding='ascii')
    initial = re.search(r'^\s*(\S+)\s+=:\s*t0\s*$', text, re.M)
    if initial is None:
        raise ValueError('Missing initial time in prepared solver controls.')
    for key, value in dict(num_output_times='1', tfinal=initial[1], output_t0='T', output_format='2').items():
        text, count = re.subn(r'^.*=:\s*' + key + r'\s*$',
                             f'{value:20} =: {key}', text, flags=re.M)
        if count != 1:
            raise ValueError(f'Missing or repeated solver control: {key}')
    path.write_text(text, encoding='ascii')


def _initial_patch_geometry(directory):
    # Binary fort.q files contain only headers; field values are in fort.b.
    # Read geometry without loading the potentially large state arrays.
    header = directory/'fort.q0000'
    if header.stat().st_size > 16*1024*1024:
        raise ValueError('Initial mesh exceeds the display size limit.')
    records = [line.split() for line in header.read_text(encoding='ascii').splitlines() if line.strip()]
    keys = ['grid_number', 'AMR_level', 'mx', 'my', 'xlow', 'ylow', 'dx', 'dy']
    patches = []
    if len(records) % 8:
        raise ValueError('Invalid initial mesh header.')
    for start in range(0, len(records), 8):
        block = records[start:start+8]
        if [line[-1] for line in block] != keys:
            raise ValueError('Unexpected initial mesh header.')
        values = [float(line[0]) for line in block]
        patches.append([values[i] for i in (4, 5, 2, 3, 6, 7, 1)])
    return mesh_layer('AVAC', patches)


def inspect_initial_mesh(session, task=None):
    """Initialize once in a sibling of _output, preserving relative inputs.

    Prepared controls and simulation outputs remain untouched. Only the small
    patch geometry is retained; temporary initialization files are removed.
    """
    from . import simulation
    from .project import atomic_text
    if task and task.cancelled.is_set():
        raise ValueError('Initial mesh inspection cancelled.')
    root, solver = simulation.verify_ready(session)
    cache = root/'AVAC'/'initial_mesh.txt'
    if cache.is_file():
        return read_initial_mesh(cache)
    environment = dict(os.environ)
    for key in ('CLAW', 'CLAW_PYTHON', 'FC', 'PYTHONPATH', 'AVAC_INITIAL_MESH_ONLY'):
        environment.pop(key, None)
    from .cpu_policy import resolve_threads
    scheduling=resolve_threads(0 if session.thread_mode=='auto' else session.threads,
                               root/'AVAC/_output','AVAC')
    environment['OMP_NUM_THREADS'] = str(scheduling['resolved_threads'])
    from .core.run_project import read_run_metadata
    runtime = Path(read_run_metadata(root)['runtime'])
    environment['PATH'] = os.pathsep.join((str(runtime/'bin'), str(runtime/'lib'), environment.get('PATH', '')))
    if os.name != 'nt':
        original = environment.get('LD_LIBRARY_PATH_ORIG', environment.get('LD_LIBRARY_PATH', ''))
        environment['LD_LIBRARY_PATH'] = str(runtime/'lib') + (os.pathsep + original if original else '')
    # Same depth as _output: its staged ../ and ../../ references stay valid.
    with tempfile.TemporaryDirectory(prefix='_initial_mesh-', dir=root/'AVAC') as directory:
        directory = Path(directory)
        for control in (root/'AVAC'/'_output').glob('*.data'):
            shutil.copy2(control, directory/control.name)
        _initialization_controls(directory/'claw.data')
        with (directory/'inspection.log').open('wb') as log:
            with subprocess.Popen([str(solver)], cwd=directory, env=environment, stdout=log,
                                  stderr=subprocess.STDOUT, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0)) as process:
                while True:
                    try:
                        code = process.wait(timeout=.1)
                        break
                    except subprocess.TimeoutExpired:
                        if task and task.cancelled.is_set():
                            process.terminate()
                            process.wait()
                            raise ValueError('Initial mesh inspection cancelled.')
            time_files = sorted(directory.glob('fort.t[0-9]*'))
            times = [float(path.read_text(encoding='ascii').split()[0]) for path in time_files]
            # Upstream writes a duplicate final frame at t0 during cleanup.
            if code or not (directory/'fort.q0000').is_file() or not times or any(t != times[0] for t in times):
                detail = (directory/'inspection.log').read_text(encoding='utf-8', errors='replace')[-4000:]
                raise ValueError(f'Initial mesh initialization failed.\n{detail}')
            layer = _initial_patch_geometry(directory)
            result = MeshSnapshot((layer,))
            atomic_text(cache, '\n'.join(' '.join(format(x, '.17g') for x in row)
                                       for row in layer.patches)+'\n')
    return result
