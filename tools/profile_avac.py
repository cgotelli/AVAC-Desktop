"""Reproducible CPU experiments in a separate workspace; never edits a runtime.

Prepare a tutorial or synthetic case, then run independent copies with selected
thread counts, executables and OpenMP settings. JSON records retain raw timing,
scientific-output hashes, native timing counters and optional perf profiles.
"""
from __future__ import annotations

import argparse
import cProfile
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2)+'\n', encoding='utf-8')


def compress_audit(path):
    """Retain exact audit bytes with a verified lossless archive."""
    checksum=digest(path)
    compressed=path.with_suffix(path.suffix+'.gz')
    with path.open('rb') as source, gzip.open(compressed,'xb',compresslevel=1) as target:
        shutil.copyfileobj(source,target)
    with gzip.open(compressed,'rb') as source:
        verified=hashlib.file_digest(source,'sha256').hexdigest()
    if verified!=checksum:
        raise ValueError('Audit archive verification failed; original retained')
    path.unlink()
    return dict(sha256=checksum,archive_bytes=compressed.stat().st_size)


def compress_existing(args):
    count=0
    for record_path in args.workspace.resolve().glob('*/experiments/*/measurement.json'):
        record=json.loads(record_path.read_text())
        path=record_path.parent/'AVAC/_output/validation.bin'
        if record.get('success') and record.get('audit') and path.is_file():
            record['audit_archive']=compress_audit(path)
            write_json(record_path,record)
            count+=1
    print('Verified and compressed',count,'audit streams',flush=True)


def prepare(args):
    import numpy as np
    from osgeo import gdal, osr
    from avac_desktop import runtime, simulation
    from avac_desktop.project import ProjectSession
    from avac_desktop.geo import read_terrain, read_polygons, sha256_file
    from avac_desktop.geometry import release_geojson
    from avac_desktop.core.configuration import load_complete_configuration
    from avac_desktop.core.runtime_execution import runtime_solver
    if args.resources:
        runtime.RESOURCES = args.resources.resolve()
    folder = args.workspace.resolve()/args.name
    folder.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    terrain = folder/'terrain.tif'
    release = folder/'release.geojson'
    if args.case == 'tutorial':
        from fetch_tutorial import verify_tutorial
        dem, polygons = verify_tutorial(ROOT/'tutorial')
        # This explicitly defines a coarser benchmark dataset, not a silent
        # change to a user's model. All variants reuse these exact inputs.
        dataset = gdal.Warp(str(terrain), str(dem), xRes=args.cell, yRes=args.cell,
                            resampleAlg='bilinear', format='GTiff')
        if dataset is None:
            raise RuntimeError('Could not create benchmark terrain.')
        dataset = None
        shutil.copy2(polygons, release)
    else:
        length, width = (320.,12.) if args.scenario == 'narrow' else (80.,40.)
        x = np.arange(round(length/args.cell))*args.cell+args.cell/2
        y = np.arange(round(width/args.cell))*args.cell+args.cell/2
        xx, yy = np.meshgrid(x, y)
        bank_half = max(width/4,width/2-6)
        bed = np.maximum(0,35-xx)*.6+np.maximum(0,xx-(length-10))*2+np.maximum(0,abs(yy-width/2)-bank_half)*2
        ds = gdal.GetDriverByName('GTiff').Create(str(terrain), len(x), len(y), 1, gdal.GDT_Float64)
        ds.SetGeoTransform((0,args.cell,0,width,0,-args.cell))
        srs = osr.SpatialReference(); srs.ImportFromEPSG(2056)
        ds.SetProjection(srs.ExportToWkt()); ds.GetRasterBand(1).WriteArray(bed[::-1]); ds = None
        a,b = width/2-min(5,width/4),width/2+min(5,width/4)
        left,right = 5.,12.
        if args.scenario == 'wet':
            left,right,a,b = args.cell,length-args.cell,args.cell,width-args.cell
        release.write_text(release_geojson([(np.array([[left,a],[right,a],[right,b],[left,b],[left,a]],float),[])], 'EPSG:2056'))
    session = ProjectSession(configuration=load_complete_configuration(ROOT/'avac_desktop/resources/AVAC_configuration100.yaml'), thread_mode='manual')
    session.terrain = read_terrain(terrain)
    session.release_path, session.release_hash = release, sha256_file(release)
    session.rings = read_polygons(release, session.terrain.wkt)
    cfg = session.configuration
    cfg['computation'].update(t_max=args.duration, cell_size=args.cell, refinement=args.levels,
                              cell_size_reference='finest', nb_simul=args.frames-1)
    cfg['animation']['n_out'] = args.frames
    cfg['output']['delta_t'] = args.duration/(args.frames-1)
    if args.case == 'synthetic':
        cfg['release'].update(d0=2., correction_slope=False, correction_elevation=False)
        cfg['rheology'].update(mu=.1, xi=1000.)
        if args.gauges:
            cfg['gauges'].update(gauge_recording=True,gauges=[[1,20.,width/2],[2,45.,width/2]])
    cfg['rheology']['model'] = args.model
    if args.model == 'Coulomb':
        cfg['computation']['limiter'] = 'minmod'
    if args.model == 'cohesive_Voellmy':
        cfg['rheology']['C'] = 100.
    if args.zoned:
        cfg['rheology'].update(mu=[.1,.2],xi=[1000.,1100.],C=[0.,100.],z_breaks=[10.])
    if args.corrections:
        cfg['computation'].update(friction_slope_correction=True,friction_curvature_correction=True,
                                  friction_static_increase=.05)
    session.workspace = folder
    load_seconds = time.perf_counter()-started
    profiler = cProfile.Profile()
    started = time.perf_counter()
    result = profiler.runcall(simulation.prepare, session)
    if args.gauges or args.extra_monitor:
        # Desktop deliberately disables imported fixed-coordinate gauges.
        # This audit explicitly restores two in-domain native gauges after
        # normal preparation and regenerates authenticated controls.
        import yaml
        from avac_desktop.core.runtime_execution import prepare_runtime_execution
        from avac_desktop.native_paths import stage_execution_paths
        avac=result['prepared'].avac_dir
        path=avac/'AVAC_configuration.yaml'
        actual=yaml.safe_load(path.read_text())
        if args.gauges:actual['gauges']=cfg['gauges']
        path.write_text(yaml.safe_dump(actual,sort_keys=False))
        output=prepare_runtime_execution(result['runtime'],avac)
        if args.extra_monitor:
            path=output/'fgmax_grids.data'
            text=path.read_text()
            text,count=re.subn(r'(?m)^1\s+(?==: num_fgmax_grids)', '2                    ',text)
            if count!=1:raise ValueError('Expected one monitoring grid before adding validation grid')
            # A second shifted grid with bilinear interpolation exercises
            # grid identity and points on both sides of patch boundaries.
            marker=re.search(r'(?m)^1\s+# fgno',text)
            if marker is None:raise ValueError('Missing monitoring-grid definition')
            original=text[marker.start():]
            extra=re.sub(r'(?m)^1\s+(?=# fgno)', '2                           ',original,count=1)
            extra=re.sub(r'(?m)^0\s+(?=# interp_method)', '1                           ',extra,count=1)
            lines=extra.splitlines()
            for i,line in enumerate(lines):
                if '# x1, y1' in line or '# x2, y2' in line:
                    x,y=map(float,line.split('#')[0].split())
                    sign=1 if '# x1, y1' in line else -1
                    lines[i]=f'{x+sign*args.cell*.25:.17g} {y+sign*args.cell*.25:.17g} # '+line.split('#')[1]
            path.write_text(text+'\n'+'\n'.join(lines)+'\n')
        stage_execution_paths(output,avac.parent)
    preparation_seconds = time.perf_counter()-started
    profiler.dump_stats(str(folder/'preparation.pstats'))
    record = dict(name=args.name, case=args.case, cell=args.cell, levels=args.levels,
                  duration=args.duration, frames=args.frames, shape=list(session.terrain.raster.z.shape),
                  template=str(result['prepared'].run_root), solver=str(runtime_solver(result['runtime'])),
                  runtime=str(result['runtime']), load_seconds=load_seconds,
                  preparation_profiled_seconds=preparation_seconds,
                  terrain_sha256=digest(terrain), release_sha256=digest(release),
                  scenario=args.scenario, configuration=cfg, native_gauges=args.gauges, extra_monitor=args.extra_monitor)
    write_json(folder/'case.json', record)
    print(json.dumps(record), flush=True)


def compile_solver(args):
    from build_windows_solvers import _consolidated_sources
    folder = args.workspace.resolve()/'builds'/args.name
    folder.mkdir(parents=True, exist_ok=False)
    source_root = args.source_root.resolve()
    sources, modules = _consolidated_sources(source_root/'native/src'/args.target, real_world_topo=True,
                                             clawpack=source_root/'native/clawpack-v5.14.0')
    for item in args.override_source:
        old, replacement = item.split('=', 1)
        replacement = Path(replacement).resolve(strict=True)
        matches = [p for p in [*modules,*sources] if p.name == old]
        if len(matches) != 1:
            raise ValueError('Source override must match exactly one source filename: '+old)
        sources = [replacement if p == matches[0] else p for p in sources]
        modules = [replacement if p == matches[0] else p for p in modules]
    original_sources = [*modules, *sources]
    source_hashes = {str(p.relative_to(source_root)) if p.is_relative_to(source_root) else str(p): digest(p)
                     for p in original_sources}
    if args.audit:
        from native_audit import instrument
        sources = instrument(sources, folder)
    snapshot=folder/'compiled-sources'
    snapshot.mkdir()
    compiled=[]
    compiled_hashes={}
    for index,path in enumerate([*modules,*sources]):
        captured=snapshot/f'{index:03d}_{path.name}'
        shutil.copy2(path,captured)
        compiled.append(captured)
        compiled_hashes[str(path)]=digest(captured)
    compiler = shutil.which(args.compiler) or args.compiler
    executable = folder/('xgeoclaw.exe' if os.name == 'nt' else 'xgeoclaw')
    flags = args.flags.split()
    command = [compiler, *flags, '-cpp', '-DREAL_WORLD_TOPO=1', '-fopenmp',
               '-ffree-line-length-none', '-fallow-argument-mismatch', '-J'+str(folder), '-I'+str(folder),
               *(str(p) for p in compiled), '-o', str(executable)]
    # Response files avoid Windows' command-line length limit.
    response = folder/'compile.args'
    response.write_text('\n'.join('"'+str(arg).replace('\\','/')+'"' for arg in command[1:])+'\n')
    with (folder/'compile.log').open('wb') as stream:
        subprocess.run([compiler, '@'+str(response)], cwd=folder, stdout=stream, stderr=subprocess.STDOUT, check=True)
    record = dict(executable=str(executable), sha256=digest(executable), flags=flags,
                  compiler=subprocess.check_output([compiler,'--version'],text=True).splitlines()[0],
                  source_sha256=source_hashes, target=args.target, audit=args.audit,
                  source_commit=subprocess.check_output(['git','-C',str(source_root),'rev-parse','HEAD'],text=True).strip(),
                  compiled_sha256=compiled_hashes)
    write_json(folder/'build.json', record)
    print('Built', executable, flush=True)


def parse_timing(output):
    path = output/'timing.txt'
    if not path.is_file():
        return {}
    text = path.read_text()
    result = {}
    for label in ('stepgrid', 'BC/ghost cells', 'Regridding', 'Output (valout)', 'Total time:'):
        match = re.search(re.escape(label)+r'\s+([\d.Ee+-]+)\s+([\d.Ee+-]+)', text)
        if match:
            result[label] = dict(wall=float(match[1]), cpu=float(match[2]))
    return result


def output_hashes(output):
    patterns = ('fort.b[0-9]*', 'fort.q[0-9]*', 'fort.t[0-9]*', 'fort.a[0-9]*',
                'fgout*.b[0-9]*', 'fgout*.q[0-9]*', 'fgout*.t[0-9]*', 'fgmax*.txt', 'gauge*.txt')
    files = sorted({p for pattern in patterns for p in output.glob(pattern)})
    return {p.name: dict(bytes=p.stat().st_size, sha256=digest(p)) for p in files}


def scientific_difference(output, reference):
    import numpy as np
    result = dict(max_abs=0., l2_relative=0., files=0)
    difference_sum = reference_sum = 0.
    files = sorted(output.glob('fgout*.b[0-9]*'))
    if not files or {p.name for p in files} != {p.name for p in reference.glob('fgout*.b[0-9]*')}:
        return dict(error='Fixed-grid output file set differs or is empty')
    for p in files:
        other = reference/p.name
        if not other.is_file() or p.stat().st_size != other.stat().st_size:
            return dict(error='Fixed-grid output count/shape differs')
        a, b = np.fromfile(p, dtype='<f4').astype(float), np.fromfile(other,dtype='<f4').astype(float)
        if not (np.isfinite(a).all() and np.isfinite(b).all()):
            return dict(error='Non-finite fixed-grid samples')
        delta = a-b
        result['max_abs'] = max(result['max_abs'], float(np.max(np.abs(delta), initial=0)))
        difference_sum += float(delta@delta)
        reference_sum += float(b@b)
        result['files'] += 1
    result['l2_relative'] = float(np.sqrt(difference_sum/max(reference_sum,1e-300)))
    return result


def run_measured(command, output, environment, log, timeout):
    """Wall time and OS peak resident memory for the owned native process."""
    if os.name == 'nt':
        import ctypes
        from ctypes import wintypes
        class Counters(ctypes.Structure):
            _fields_ = [('cb',wintypes.DWORD),('PageFaultCount',wintypes.DWORD)] + [
                (name,ctypes.c_size_t) for name in ('PeakWorkingSetSize','WorkingSetSize',
                'QuotaPeakPagedPoolUsage','QuotaPagedPoolUsage','QuotaPeakNonPagedPoolUsage',
                'QuotaNonPagedPoolUsage','PagefileUsage','PeakPagefileUsage')]
        get_memory = ctypes.WinDLL('psapi').GetProcessMemoryInfo
        get_memory.argtypes = [wintypes.HANDLE,ctypes.POINTER(Counters),wintypes.DWORD]
        get_memory.restype = wintypes.BOOL
        get_times = ctypes.WinDLL('kernel32').GetProcessTimes
        get_times.argtypes = [wintypes.HANDLE,*([ctypes.POINTER(wintypes.FILETIME)]*4)]
    else:
        import resource
        previous=resource.getrusage(resource.RUSAGE_CHILDREN)
    started = time.perf_counter()
    peak = 0
    with subprocess.Popen(command,cwd=output,env=environment,stdout=log,stderr=subprocess.STDOUT,
                          start_new_session=os.name!='nt') as process:
        try:
            while True:
                if os.name == 'nt':
                    counters = Counters()
                    counters.cb = ctypes.sizeof(counters)
                    if get_memory(int(process._handle),ctypes.byref(counters),counters.cb):
                        peak = max(peak,counters.PeakWorkingSetSize)
                remaining = timeout - (time.perf_counter()-started)
                if remaining <= 0:
                    raise subprocess.TimeoutExpired(command,timeout)
                try:
                    code = process.wait(timeout=min(.05,remaining))
                    break
                except subprocess.TimeoutExpired:
                    continue
        except BaseException:
            if os.name=='nt':
                process.kill()
            else:
                import signal
                os.killpg(process.pid,signal.SIGKILL)
            process.wait()
            raise
        cpu_seconds=None
        if os.name=='nt':
            times=[wintypes.FILETIME() for _ in range(4)]
            if get_times(int(process._handle),*(ctypes.byref(value) for value in times)):
                cpu_seconds=sum((value.dwHighDateTime<<32)+value.dwLowDateTime for value in times[2:])*1.e-7
    elapsed = time.perf_counter()-started
    if os.name != 'nt':
        usage=resource.getrusage(resource.RUSAGE_CHILDREN)
        peak = int(usage.ru_maxrss)*1024
        cpu_seconds=usage.ru_utime+usage.ru_stime-previous.ru_utime-previous.ru_stime
    return code, elapsed, peak, cpu_seconds


def run(args):
    folder = args.workspace.resolve()/args.case
    case = json.loads((folder/'case.json').read_text())
    run_root = folder/'experiments'/args.name
    if run_root.exists():
        raise ValueError('Choose a new experiment name; previous results are never overwritten.')
    def copy_input(source, target):
        if Path(source).suffix.lower() in ('.asc', '.xyz', '.tif'):
            try:
                os.link(source, target)
                return target
            except OSError:
                pass
        return shutil.copy2(source, target)
    shutil.copytree(case['template'], run_root, copy_function=copy_input)
    output = run_root/'AVAC/_output'
    template = Path(case['template'])
    for path in output.glob('*.data'):
        contents = path.read_text()
        rewritten = contents.replace(str(template), str(run_root))
        rewritten = rewritten.replace(template.as_posix(), run_root.as_posix())
        if rewritten != contents:
            path.write_text(rewritten)
    if args.max1d:
        path = output/'amr.data'
        text = path.read_text()
        text, count = re.subn(r'(?m)^.*(?= =: max1d\b)', str(args.max1d).ljust(20), text)
        if count != 1:
            raise ValueError('Could not identify max1d control')
        path.write_text(text)
    inputs = {p.relative_to(run_root).as_posix():dict(bytes=p.stat().st_size,sha256=digest(p))
              for p in sorted(run_root.rglob('*'))
              if p.is_file() and p.suffix.lower() in ('.data','.asc','.xyz','.tif','.yaml')}
    environment = os.environ.copy()
    for key in list(environment):
        if key.startswith(('OMP_', 'GOMP_')) or key in ('CLAW','CLAW_PYTHON','FC','PYTHONPATH'):
            environment.pop(key)
    environment['OMP_NUM_THREADS'] = str(args.threads)
    environment['OPENBLAS_NUM_THREADS'] = '1'
    environment.pop('AVAC_VALIDATION',None)
    environment.pop('AVAC_STAGE_TIMING',None)
    environment.pop('AVAC_BUDGET',None)
    if args.audit:
        environment['AVAC_VALIDATION'] = '1'
    if args.stage_timing:
        environment['AVAC_STAGE_TIMING'] = '1'
    if args.budget:
        if not args.audit:raise ValueError('--budget requires --audit')
        environment['AVAC_BUDGET']='1'
    for pair in args.env:
        key, value = pair.split('=',1)
        environment[key] = value
    runtime = Path(case['runtime'])
    environment['PATH'] = os.pathsep.join([str(runtime/'bin'),str(runtime/'lib'),environment.get('PATH','')])
    if os.name != 'nt':
        environment['LD_LIBRARY_PATH'] = str(runtime/'lib')
    executable = (args.solver or Path(case['solver'])).resolve()
    command = [str(executable)]
    if args.perf:
        command = [str(args.perf), 'record', '-e', 'cycles:u', '-F', '199', '-g',
                   '--call-graph', 'dwarf,8192', '-o', str(run_root/'perf.data'), '--', *command]
    with (run_root/'solver.log').open('wb') as stream:
        code, elapsed, peak, cpu_seconds = run_measured(command,output,environment,stream,args.timeout)
    hashes = output_hashes(output)
    frame_count = len(list(output.glob('fort.t[0-9]*')))
    successful = code == 0 and frame_count == case['frames'] and (output/'timing.txt').is_file()
    record = dict(case=args.case, name=args.name, threads=args.threads, environment=args.env,
                  max1d=args.max1d, solver=str(executable), solver_sha256=digest(executable),
                  elapsed=elapsed, process_cpu_seconds=cpu_seconds, timing=parse_timing(output), success=successful,
                  frame_count=frame_count, outputs=hashes, output_bytes=sum(p.stat().st_size for p in output.iterdir() if p.is_file()),
                  profiling=bool(args.perf), audit=args.audit, peak_resident_bytes=peak, inputs=inputs,
                  stage_timing=args.stage_timing, cache_state=args.cache_state, budget=args.budget)
    if args.audit and not (output/'validation.bin').is_file():
        successful = record['success'] = False
        record['validation_error'] = 'Instrumented solver did not write validation.bin'
    if args.budget and not (output/'budget.bin').is_file():
        successful=record['success']=False
        record['validation_error']='Instrumented solver did not write budget.bin'
    if (output/'stages.tsv').is_file():
        record['native_stages'] = (output/'stages.tsv').read_text().splitlines()
    if args.reference:
        reference_root = folder/'experiments'/args.reference
        baseline = json.loads((reference_root/'measurement.json').read_text())
        record['byte_identical_scientific_outputs'] = hashes == baseline['outputs']
        record['byte_identical_fixed_grid_outputs'] = (
            {k:v for k,v in hashes.items() if k.startswith('fg')} ==
            {k:v for k,v in baseline['outputs'].items() if k.startswith('fg')})
        record['fixed_grid_difference'] = scientific_difference(output, reference_root/'AVAC/_output')
        record['byte_identical_gauges']=(
            {k:v for k,v in hashes.items() if k.startswith('gauge')}==
            {k:v for k,v in baseline['outputs'].items() if k.startswith('gauge')})
        if args.audit and successful:
            from native_audit import compare
            try:
                record['native_comparison'] = compare(reference_root/'AVAC/_output/validation.bin',output/'validation.bin')
                if args.budget:
                    from native_audit import compare_budgets
                    record['budget_comparison']=compare_budgets(reference_root/'AVAC/_output/budget.bin',output/'budget.bin')
            except (ValueError,OSError) as exc:
                record['validation_error'] = str(exc)
                successful = record['success'] = False
        if args.require_equal and (not record['byte_identical_fixed_grid_outputs']
                or not record['byte_identical_gauges'] or 'error' in record['fixed_grid_difference']):
            record['validation_error'] = record.get('validation_error','') + '; saved fixed-grid/maximum/gauge fields differ'
            successful = record['success'] = False
    if args.compress_audit and args.audit and successful:
        record['audit_archive']=compress_audit(output/'validation.bin')
    write_json(run_root/'measurement.json', record)
    print(json.dumps({k:v for k,v in record.items() if k not in ('outputs','inputs')}), flush=True)
    if not successful:
        raise RuntimeError('Benchmark failed; inspect '+str(run_root/'solver.log'))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, required=True)
    sub = parser.add_subparsers(dest='action', required=True)
    p = sub.add_parser('prepare')
    p.add_argument('--name', required=True)
    p.add_argument('--case', choices=['synthetic','tutorial'], required=True)
    p.add_argument('--cell', type=float, required=True)
    p.add_argument('--levels', type=int, default=1)
    p.add_argument('--duration', type=float, default=20.)
    p.add_argument('--frames', type=int, default=5)
    p.add_argument('--model',choices=['Voellmy','Coulomb','cohesive_Voellmy'],default='Voellmy')
    p.add_argument('--scenario',choices=['release','narrow','wet'],default='release')
    p.add_argument('--zoned',action='store_true')
    p.add_argument('--corrections',action='store_true')
    p.add_argument('--gauges',action='store_true')
    p.add_argument('--extra-monitor',action='store_true')
    p.add_argument('--resources', type=Path)
    p.set_defaults(function=prepare)
    p = sub.add_parser('build')
    p.add_argument('--name', required=True)
    p.add_argument('--compiler', default='gfortran')
    p.add_argument('--flags', default='-O2 -g -fno-omit-frame-pointer')
    p.add_argument('--source-root',type=Path,default=ROOT)
    p.add_argument('--target',choices=['AVAC','WAVE'],default='AVAC')
    p.add_argument('--audit',action='store_true',help='Build validation/state and startup timing hooks')
    p.add_argument('--override-source', action='append', default=[], metavar='FILENAME=PATH',
                   help='Compile an experimental source copy without changing the source tree')
    p.set_defaults(function=compile_solver)
    p = sub.add_parser('run')
    p.add_argument('--case', required=True)
    p.add_argument('--name', required=True)
    p.add_argument('--threads', type=int, required=True)
    p.add_argument('--solver', type=Path)
    p.add_argument('--max1d', type=int)
    p.add_argument('--env', action='append', default=[])
    p.add_argument('--reference')
    p.add_argument('--audit',action='store_true',help='Record and compare native binary64 states')
    p.add_argument('--stage-timing',action='store_true')
    p.add_argument('--budget',action='store_true',help='Validation-only flux/source budget comparison (same partitions)')
    p.add_argument('--require-equal',action='store_true')
    p.add_argument('--cache-state',choices=['unspecified','first-launch','warm'],default='unspecified')
    p.add_argument('--compress-audit',action='store_true')
    p.add_argument('--perf', type=Path)
    p.add_argument('--timeout', type=float, default=600.)
    p.set_defaults(function=run)
    p=sub.add_parser('compress-audits')
    p.set_defaults(function=compress_existing)
    args = parser.parse_args()
    if args.action == 'prepare' and (args.cell <= 0 or args.duration <= 0 or args.frames < 2 or args.levels < 1):
        parser.error('Cell size, duration and levels must be positive, with at least two frames.')
    if args.action == 'run' and (args.threads < 1 or args.timeout <= 0 or (args.max1d is not None and args.max1d < 1)):
        parser.error('Threads, timeout and max1d must be positive.')
    if args.action == 'run' and args.require_equal and not args.reference:
        parser.error('--require-equal requires a reference run.')
    args.function(args)


if __name__ == '__main__':
    main()
