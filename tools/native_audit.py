"""Instrument independent solver builds and compare unrounded native states."""
from __future__ import annotations

from pathlib import Path
import gzip
import re

import numpy as np


def instrument(sources: list[Path], folder: Path) -> list[Path]:
    """Create overlays, leaving both the release and working sources untouched."""
    result = []
    found = set()
    for path in sources:
        if path.name not in ('tick.f', 'amr2.f90', 'stepgrid.f'):
            result.append(path)
            continue
        text = path.read_text(encoding='utf-8')
        if path.name == 'tick.f':
            hooks = {
                '      ncycle         = nstart':
                    '      call avac_audit_snapshot(0,0,nvar,naux,\n'
                    '     &                         time,0.d0,0.d0)',
                '          call advanc(level,nvar,dtlevnew,vtime,naux)':
                    '          call avac_audit_snapshot(1,level,nvar,naux,\n'
                    '     &          tlevel(level)+possk(level),\n'
                    '     &          possk(level),cfl_level)',
                '          call conck(1,nvar,naux,time,rest)':
                    '          call avac_audit_snapshot(2,0,nvar,naux,\n'
                    '     &                             time,possk(1),0.d0)',
            }
            for needle, hook in hooks.items():
                if text.count(needle) != 1:
                    raise ValueError(f'Cannot instrument {path}: {needle}')
                text = text.replace(needle, needle+'\n'+hook)
        elif path.name == 'stepgrid.f':
            declaration = '      real(kind=8) :: fgout_tnext'
            text = text.replace(declaration, declaration+'\n'
                '      logical, external :: avac_budget_enabled\n'
                '      logical :: avac_budget_on\n'
                '      real(kind=8) :: avac_budget_q(3,4)')
            needle = '      FGOUT_tcfmax = -rinfinity'
            text = text.replace(needle, '      avac_budget_on=avac_budget_enabled()\n'+needle)
            hooks = [
                ('      call step2(mbig,nvar,maux,', 1),
                ('      forall(i=1:mitot, j=1:mjtot, q(1,i,j) < dry_tolerance)', 2),
                ('      if (method(5).eq.1) then', 3),
                ('c     ::::::::::::::::::::::::fgout data afterstep', 4),
            ]
            for needle, stage in hooks:
                if text.count(needle) != 1:
                    raise ValueError(f'Cannot instrument budget stage {stage}')
                hook = ('      if(avac_budget_on) call avac_budget_sum(q,nvar,\n'
                        '     &    mitot,mjtot,mbc,dx,dy,\n'
                        f'     &    avac_budget_q(1,{stage}))\n')
                if stage == 4:
                    hook += ('      if(avac_budget_on) call avac_budget_write(\n'
                        '     &    avac_budget_q,mptr,time,dt,dx,dy,nvar,\n'
                        '     &    mitot,mjtot,mbc,fm,fp,gm,gp)\n')
                text = text.replace(needle, hook+needle)
        else:
            needle = '    ! Open parameter and debug files'
            if text.count(needle) != 1:
                raise ValueError('Cannot identify start of amr2')
            text = text.replace(needle, "    call avac_stage('start')\n"+needle)
            needle = '    if (FG_num_fgrids > 0) call fgmax_finalize()'
            if text.count(needle) != 1:
                raise ValueError('Cannot instrument maximum-map finalization')
            text = text.replace(needle,"    call avac_stage('fgmax_finalize:before')\n"+needle+
                                "\n    call avac_stage('fgmax_finalize:after')")
            calls = ('setprob', 'read_topo_settings', 'set_qinit', 'set_fgout',
                     'set_fgmax', 'domain', 'setgrd', 'tick', 'cleanup')
            for name in calls:
                pattern = re.compile(r'(?mi)^(\s*)call '+name+r'\([^\n]*$')
                def hook(match, name=name):
                    # The matched calls are single-line in supported sources.
                    line = match.group(0).lstrip('\n')
                    return (f"    call avac_stage('{name}:before')\n"+line+
                            f"\n    call avac_stage('{name}:after')")
                text, count = pattern.subn(hook, text)
                if not count:
                    raise ValueError(f'Cannot instrument stage {name}')
        target = folder/path.name
        target.write_text(text, encoding='utf-8')
        result.append(target)
        found.add(path.name)
    if found != {'tick.f', 'amr2.f90', 'stepgrid.f'}:
        raise ValueError('Incomplete solver instrumentation')
    result.append(Path(__file__).with_suffix('.f90'))
    return result


def snapshots(path: Path):
    """Yield canonical interior-cell records; never interpolate AMR states."""
    def read(stream, dtype, count):
        raw=stream.read(np.dtype(dtype).itemsize*count)
        if len(raw) != np.dtype(dtype).itemsize*count:
            raise ValueError(f'Truncated native validation file: {path}')
        return np.frombuffer(raw,dtype=dtype)

    if not path.exists() and path.with_suffix(path.suffix+'.gz').exists():
        path=path.with_suffix(path.suffix+'.gz')
    opener=gzip.open if path.suffix=='.gz' else open
    with opener(path,'rb') as stream:
        magic = stream.read(8)
        if magic not in (b'AVACAUD1',b'AVACAUD2'):
            raise ValueError('Invalid native validation header')
        while True:
            raw=stream.read(24)
            if not raw:break
            if len(raw)!=24:raise ValueError(f'Truncated native validation header: {path}')
            header=np.frombuffer(raw,dtype='<i4')
            kind, selected, nvar, naux, npatches, levels = map(int, header)
            if (kind not in (0, 1, 2) or nvar < 1 or naux < 0 or
                    levels < 1 or selected > levels or npatches < 1):
                raise ValueError('Invalid native validation record')
            timing = read(stream, '<f8', 7)
            spacings = read(stream, '<f8', 2*levels)
            dtype = np.dtype([('level','<i4'),('j','<i4'),('i','<i4'),
                              ('time','<f8'),('q','<f8',(nvar,)),('aux','<f8',(naux,))])
            cells = []
            for _ in range(npatches):
                level, i0, j0, nx, ny = map(int, read(stream, '<i4', 5))
                patch_time = read(stream, '<f8', 1)[0]
                if not (1 <= level <= levels and nx > 0 and ny > 0):
                    raise ValueError('Invalid native validation patch')
                q = read(stream, '<f8', nx*ny*nvar).reshape(ny*nx, nvar)
                aux = read(stream, '<f8', nx*ny*naux).reshape(ny*nx, naux)
                if not (np.isfinite(q).all() and np.isfinite(aux).all() and
                        np.isfinite(patch_time)):
                    raise ValueError('Non-finite native state')
                block = np.empty(nx*ny, dtype=dtype)
                block['level'] = level
                block['i'] = np.tile(np.arange(i0, i0+nx), ny)
                block['j'] = np.repeat(np.arange(j0, j0+ny), nx)
                block['time'], block['q'], block['aux'] = patch_time, q, aux
                cells.append(block)
            canonical = np.concatenate(cells)
            canonical.sort(order=['level','j','i'])
            indices = canonical[['level','j','i']]
            if np.any((indices[1:]['level'] == indices[:-1]['level']) &
                      (indices[1:]['i'] == indices[:-1]['i']) &
                      (indices[1:]['j'] == indices[:-1]['j'])):
                raise ValueError('Overlapping patch interiors on the same level')
            if not np.isfinite(timing).all() or not np.isfinite(spacings).all():
                raise ValueError('Non-finite native timing/geometry')
            diagnostics = []
            if magic == b'AVACAUD2':
                nfg = int(read(stream,'<i4',1)[0])
                if not 0 <= nfg <= 50:
                    raise ValueError('Invalid maximum-grid count')
                for _ in range(nfg):
                    description=read(stream,'<i4',5)
                    number,npts,nvalues,nauxfg,nlevels=map(int,description)
                    if min(number,npts,nvalues,nauxfg,nlevels) < 1:
                        raise ValueError('Invalid maximum-grid layout')
                    values=read(stream,'<f8',npts*(3+2*nvalues+nauxfg*nlevels)+nlevels)
                    coverage=read(stream,'<i4',npts)
                    if not np.isfinite(values).all():
                        raise ValueError('Non-finite maximum-grid state')
                    diagnostics.append((tuple(description),values.tobytes(),coverage.tobytes()))
            yield dict(header=(magic,*header[[0,1,2,3,5]]), timing=timing,
                       spacings=spacings, cells=canonical,diagnostics=diagnostics)


def compare(reference: Path, candidate: Path) -> dict:
    from itertools import zip_longest
    steps = cells = diagnostic_grids = 0
    for index, (a, b) in enumerate(zip_longest(snapshots(reference), snapshots(candidate))):
        if a is None or b is None:
            raise ValueError(f'Native snapshot count differs at record {index}')
        if a['header'] != b['header']:
            raise ValueError(f'Level advance/refinement history differs at record {index}')
        for field in ('timing','spacings','cells'):
            if a[field].dtype != b[field].dtype or a[field].shape != b[field].shape:
                raise ValueError(f'Native {field} layout/coverage differs at record {index}')
            if a[field].tobytes() != b[field].tobytes():
                detail = ''
                if field == 'cells' and a[field].dtype == b[field].dtype:
                    delta = np.abs(a[field]['q'] - b[field]['q'])
                    detail = f'; max state difference {delta.max(initial=0):.17g}'
                raise ValueError(f'Native {field} differs at record {index}{detail}')
        if a['diagnostics'] != b['diagnostics']:
            raise ValueError(f'Double-precision maximum/arrival diagnostics differ at record {index}')
        diagnostic_grids += len(a['diagnostics'])
        steps += 1
        cells += len(a['cells'])
    if not steps:
        raise ValueError('Empty native validation stream')
    return dict(bitwise_equal=True, snapshots=steps, compared_cell_states=cells,
                compared_diagnostic_grids=diagnostic_grids)


def compare_budgets(reference: Path, candidate: Path) -> dict:
    """Compare native flux/source budgets, without assuming conservation.

    Cartesian cell integrals of (h, hu, hv); Riemann fluctuations include
    gravity/bed and Coulomb terms. The source split reports the dry correction
    and src2 drag separately. Compare identical partitions for exact sums.
    """
    dtype=np.dtype([('geometry','<i4',(5,)),('time','<f8'),('dt','<f8'),
                    ('dx','<f8'),('dy','<f8'),('totals','<f8',(4,3)),
                    ('flux','<f8',(3,)),('boundary','<f8',(3,))])
    def read(path):
        with path.open('rb') as stream:
            if stream.read(8)!=b'AVACBUD1':raise ValueError('Invalid budget header')
            raw=stream.read()
        if not raw or len(raw)%dtype.itemsize:raise ValueError('Empty/truncated budget stream')
        result=np.frombuffer(raw,dtype=dtype).copy()
        indices=np.lexsort((result['geometry'][:,2],result['geometry'][:,1],
                            result['geometry'][:,0],result['time']))
        result=result[indices]
        if not all(np.isfinite(result[field]).all() for field in dtype.names):
            raise ValueError('Non-finite budget record')
        return result
    a,b=read(reference),read(candidate)
    if a.shape!=b.shape or a.tobytes()!=b.tobytes():
        raise ValueError('Native boundary/source/momentum budgets differ')
    error=a['totals'][:,1]-a['totals'][:,0]-a['flux']
    return dict(bitwise_equal=True,patch_steps=len(a),
        units=['m3','m4/s','m4/s'],
        maximum_roundoff_closure=np.max(np.abs(error),axis=0).tolist(),
        boundary_fluctuation_sum=np.sum(a['boundary'],axis=0).tolist(),
        internal_riemann_source_sum=np.sum(a['flux']-a['boundary'],axis=0).tolist(),
        dry_correction_sum=np.sum(a['totals'][:,2]-a['totals'][:,1],axis=0).tolist(),
        split_source_sum=np.sum(a['totals'][:,3]-a['totals'][:,2],axis=0).tolist(),
        note='Sums over all advanced patches/levels; AMR levels overlap. These are baseline equivalence diagnostics, not a global conservation claim.')
