"""GeoClaw ASCII grids, retaining point coordinates and native elevations.

Supports regular XYZ (topotype 1), scalar/row grids (2/3), and GRASS ASCII.
Header conventions follow Clawpack topotools and Ancey's module_avac. This
reader does not reproject, interpolate, fill holes, or infer a geographic CRS.
"""
from itertools import chain
from pathlib import Path

import numpy as np

from .core.preprocessing import AvacRaster

MAX_CELLS = 100_000_000
KEYS = {
    'ncols': 'nx', 'mx': 'nx', 'cols': 'nx',
    'nrows': 'ny', 'my': 'ny', 'rows': 'ny',
    'xlower': 'xlower', 'ylower': 'ylower',
    'xllcenter': 'xlower', 'yllcenter': 'ylower',
    'xllcorner': 'xcorner', 'yllcorner': 'ycorner',
    'cellsize': 'spacing', 'dx': 'dx', 'dy': 'dy',
    'nodata_value': 'nodata', 'nodatavalue': 'nodata', 'nodataval': 'nodata',
    'north': 'north', 'south': 'south', 'east': 'east', 'west': 'west',
}


def _number(value):
    return float(value.replace('D', 'e').replace('d', 'e'))


def _header(line):
    tokens = line.replace(':', ' ').split()
    if not tokens:
        return None
    if tokens[0].lower() in KEYS:
        key, values = KEYS[tokens[0].lower()], tokens[1:]
    elif tokens[-1].lower() in KEYS:
        key, values = KEYS[tokens[-1].lower()], tokens[:-1]
    else:
        return None
    expected = (1, 2) if key == 'spacing' else (1,)
    if len(values) not in expected:
        raise ValueError(f'Invalid ASCII terrain header: {line.strip()}')
    try:
        return key, [_number(value) for value in values]
    except ValueError as exc:
        raise ValueError(f'Invalid number in ASCII terrain header: {line.strip()}') from exc


def _dimensions(header):
    result = []
    for key in ('nx', 'ny'):
        value = header.get(key, [0])[0]
        if not np.isfinite(value) or value < 1 or value != int(value):
            raise ValueError('ASCII terrain needs positive integer row and column counts.')
        result.append(int(value))
    if result[0]*result[1] > MAX_CELLS:
        raise ValueError('DEM exceeds the current 100 million cell memory limit.')
    return result


def _square_spacing(dx, dy):
    if not np.all(np.isfinite([dx, dy])) or dx <= 0 or dy <= 0:
        raise ValueError('ASCII terrain spacing must be positive and finite.')
    if not np.isclose(dx, dy, rtol=0, atol=max(dx, dy, 1)*1e-8):
        raise ValueError('AVAC requires square terrain cells; explicitly resample this input first.')


def _raster(x0, y0, dx, z, nodata=-9999.):
    if not np.all(np.isfinite([x0, y0])):
        raise ValueError('ASCII terrain origin must be finite.')
    z = np.ascontiguousarray(z, dtype=np.float64)
    z[(z == nodata) | ~np.isfinite(z)] = np.nan
    if not np.any(np.isfinite(z)):
        raise ValueError('DEM contains no finite elevation samples.')
    ny, nx = z.shape
    x = x0 + np.arange(nx)*dx
    y = y0 + np.arange(ny)*dx
    z.setflags(write=False)
    metadata = dict(xmin=x0-dx/2, xmax=x0+(nx-.5)*dx,
                    ymin=y0-dx/2, ymax=y0+(ny-.5)*dx,
                    ncols=nx, nrows=ny, cellsize=dx, nodata_value=nodata if np.isfinite(nodata) else -9999.)
    return AvacRaster(x, y, z, metadata, '', 1)


def _xyz(lines):
    def limited():
        count = 0
        for line in lines:
            if line.split('#', 1)[0].strip():
                count += 1
                if count > MAX_CELLS:
                    raise ValueError('DEM exceeds the current 100 million cell memory limit.')
            yield line.replace('D', 'e').replace('d', 'e')
    points = np.loadtxt(limited(), ndmin=2)
    if points.shape[1] != 3 or not np.all(np.isfinite(points[:, :2])):
        raise ValueError('GeoClaw XYZ terrain requires three columns with finite X/Y coordinates.')
    x, y = np.unique(points[:, 0]), np.unique(points[:, 1])
    if min(len(x), len(y)) < 2:
        raise ValueError('XYZ terrain needs at least two rows and columns to determine spacing.')
    if len(x)*len(y) != len(points):
        raise ValueError('XYZ terrain must be a complete regular grid, without duplicate or missing points.')
    dx, dy = x[1]-x[0], y[1]-y[0]
    _square_spacing(dx, dy)
    if not all(np.allclose(np.diff(axis), dx, rtol=0, atol=max(dx, 1)*1e-8) for axis in (x, y)):
        raise ValueError('XYZ terrain points must have uniform spacing.')
    i, j = np.searchsorted(x, points[:, 0]), np.searchsorted(y, points[:, 1])
    if len(np.unique(j*len(x)+i)) != len(points):
        raise ValueError('XYZ terrain contains duplicate points.')
    z = np.empty((len(y), len(x)))
    z[j, i] = points[:, 2]
    # XYZ has no header defining a NoData sentinel: retain finite elevations.
    return _raster(x[0], y[0], dx, z, nodata=float('nan'))


def read_ascii_terrain(path: Path):
    """Return None for unrecognized files; report malformed recognized grids."""
    with path.open('rb') as stream:
        prefix = stream.read(4096)
    try:
        sample = prefix.decode('utf-8-sig')
    except UnicodeDecodeError:
        return None
    if '\0' in sample:
        return None
    first = next((line.split('#', 1)[0].strip() for line in sample.splitlines()
                  if line.split('#', 1)[0].strip()), '')
    if not first:
        return None
    header = _header(first)
    if header is None:
        try:
            if len(first.split()) != 3:
                return None
            [_number(value) for value in first.split()]
        except ValueError:
            return None
        with path.open(encoding='utf-8-sig') as stream:
            return _xyz(stream)
    headers = {}
    with path.open(encoding='utf-8-sig') as stream:
        for line in stream:
            clean = line.split('#', 1)[0].strip()
            if not clean:
                continue
            item = _header(clean)
            if item is None:
                break
            key, values = item
            if key in headers:
                raise ValueError(f'Duplicate ASCII terrain header: {key}')
            headers[key] = values
        else:
            raise ValueError('ASCII terrain contains no elevation values.')
        nx, ny = _dimensions(headers)
        if all(key in headers for key in ('north', 'south', 'east', 'west')):
            west, east, south, north = (headers[key][0] for key in ('west', 'east', 'south', 'north'))
            dx, dy = (east-west)/nx, (north-south)/ny
            x0, y0 = west+dx/2, south+dy/2
        else:
            spacing = headers.get('spacing')
            if spacing:
                dx, dy = spacing[0], spacing[-1]
            elif 'dx' in headers and 'dy' in headers:
                dx, dy = headers['dx'][0], headers['dy'][0]
            else:
                raise ValueError('ASCII terrain header is missing cell spacing.')
            def origin(axis, step):
                if axis+'lower' in headers and axis+'corner' in headers:
                    raise ValueError('ASCII terrain header has conflicting centre/corner coordinates.')
                if axis+'lower' in headers:
                    return headers[axis+'lower'][0]
                if axis+'corner' in headers:
                    return headers[axis+'corner'][0]+step/2
                raise ValueError('ASCII terrain header is missing its origin.')
            x0, y0 = origin('x', dx), origin('y', dy)
        _square_spacing(dx, dy)
        nodata = headers.get('nodata', [-9999.])[0]
        lines = (row.replace('*', str(nodata)).replace('D', 'e').replace('d', 'e') for row in chain([line], stream))
        values = np.loadtxt(lines, ndmin=1)
        if values.size != nx*ny:
            raise ValueError(f'ASCII terrain has {values.size} elevations; its header requires {nx*ny}.')
    return _raster(x0, y0, dx, values.reshape(ny, nx)[::-1], nodata)
