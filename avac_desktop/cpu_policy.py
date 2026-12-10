"""Bounded scheduling choices; no physical or numerical resolution controls."""
from __future__ import annotations

from functools import lru_cache
from fractions import Fraction
import os
from pathlib import Path
import re
import sys

POLICY_VERSION = 'cpu-1'


def cpu_resources() -> tuple[int, int]:
    """Available logical processors and physical cores, with a safe fallback."""
    logical = max(1, os.cpu_count() or 1)
    physical = min(8, logical)
    if sys.platform == 'win32':
        import ctypes
        from ctypes import wintypes
        kernel = ctypes.WinDLL('kernel32', use_last_error=True)
        process_mask, system_mask = ctypes.c_size_t(), ctypes.c_size_t()
        kernel.GetCurrentProcess.restype = wintypes.HANDLE
        kernel.GetProcessAffinityMask.argtypes = [wintypes.HANDLE,
            ctypes.POINTER(ctypes.c_size_t), ctypes.POINTER(ctypes.c_size_t)]
        if kernel.GetProcessAffinityMask(kernel.GetCurrentProcess(),
                ctypes.byref(process_mask), ctypes.byref(system_mask)):
            logical = max(1, process_mask.value.bit_count())
        size = wintypes.DWORD()
        function = kernel.GetLogicalProcessorInformationEx
        function.argtypes = [wintypes.DWORD, ctypes.c_void_p, ctypes.POINTER(wintypes.DWORD)]
        function(0, None, ctypes.byref(size))
        if 0 < size.value < 16*1024*1024:
            data = ctypes.create_string_buffer(size.value)
            if function(0, data, ctypes.byref(size)):
                offset = count = 0
                while offset + 8 <= size.value:
                    relationship = int.from_bytes(data.raw[offset:offset+4], 'little')
                    length = int.from_bytes(data.raw[offset+4:offset+8], 'little')
                    if length < 8 or offset + length > size.value:
                        break
                    count += relationship == 0
                    offset += length
                if offset == size.value and count:
                    physical = min(logical, count)
    elif hasattr(os, 'sched_getaffinity'):
        available = os.sched_getaffinity(0)
        logical = max(1, len(available))
        try:
            cores = {(Path(f'/sys/devices/system/cpu/cpu{cpu}/topology/physical_package_id').read_text().strip(),
                      Path(f'/sys/devices/system/cpu/cpu{cpu}/topology/core_id').read_text().strip())
                     for cpu in available}
            physical = min(logical, len(cores))
        except (OSError, ValueError):
            physical = min(8, logical)
    return logical, min(logical, max(1, physical))


def control_values(path: Path, name: str, *, numeric=int, positive=True) -> list:
    matches = re.findall(r'(?m)^\s*([^#\n]+?)\s*=:\s*'+re.escape(name)+r'\b', path.read_text())
    if len(matches) != 1:
        raise ValueError(f'Missing or ambiguous {name} in {path.name}')
    values = [numeric(value) for value in matches[0].split()]
    if not values or (positive and min(values) < 1):
        raise ValueError(f'Invalid {name} in {path.name}')
    return values


def exact_patch_coordinates(lower: list[float], upper: list[float], shape: list[int]) -> bool:
    """Conservative proof that bisection/ghost/cell-centre additions are exact.

    Non-dyadic practical spacings (e.g. 0.2 m) can round differently when a
    cell is located relative to a different patch origin. That changes qinit
    overlaps and terrain interpolation. Retain the baseline partition there.
    Fractions here inspect the actual binary64 controls; they do not alter them.
    """
    if len(lower)!=2 or len(upper)!=2 or len(shape)!=2:
        raise ValueError('Expected a two-dimensional Cartesian grid.')
    for lo,hi,count in zip(lower,upper,shape):
        start,end=Fraction(lo),Fraction(hi)
        step=Fraction((hi-lo)/count)
        if step<=0 or start+count*step!=end:
            return False
        quantum_denominator=max(start.denominator,end.denominator,(step/2).denominator)
        bound=max(abs(start),abs(end),abs(end-start))+8*step
        if bound*quantum_denominator > 2**52:
            return False
    return True


def initial_patch_count(nx: int, ny: int, cap: int, ghosts: int=2) -> int:
    """Match birect's ghost-inclusive cap and even level-one split points."""
    @lru_cache(maxsize=None)
    def axis(length):
        if length+2*ghosts<=cap:return 1
        left=2*(length//4)
        if left<=0:raise ValueError('Patch cap is too small for native ghost cells.')
        return axis(left)+axis(length-left)
    return axis(nx)*axis(ny)


def patch_cap(nx: int, ny: int, levels: int, automatic: bool) -> int:
    if levels > 1:
        return 60
    if automatic and nx*ny >= 262144 and min(nx, ny) >= 125 and max(nx,ny) <= 4*min(nx,ny):
        return 125
    return 250


def prepare_policy(output: Path, automatic: bool) -> dict:
    nx, ny = control_values(output/'claw.data', 'num_cells')
    levels, = control_values(output/'amr.data', 'amr_levels_max')
    original, = control_values(output/'amr.data', 'max1d')
    selected = patch_cap(nx, ny, levels, automatic)
    lower=control_values(output/'claw.data','lower',numeric=float,positive=False)
    upper=control_values(output/'claw.data','upper',numeric=float,positive=False)
    coordinate_safe=exact_patch_coordinates(lower,upper,[nx,ny])
    if not coordinate_safe:selected=original
    # Preserve unknown/custom backend choices. Only established defaults are
    # eligible for the measured policy; never change AMR clustering.
    if original == (250 if levels == 1 else 60) and selected != original:
        for path in (output/'amr.data', output.parent/'amr.data'):
            text, count = re.subn(r'(?m)^.*(?= =: max1d\b)',
                str(selected).ljust(20), path.read_text())
            if count != 1:
                raise ValueError('Could not identify native patch cap')
            path.write_text(text)
    else:
        selected = original
    return dict(policy=POLICY_VERSION, automatic=automatic,
                num_cells=[nx, ny], levels=levels, max1d=selected,
                exact_patch_coordinate_arithmetic=coordinate_safe)


def resolve_threads(requested: int, output: Path, kind: str, *,
                    resources: tuple[int, int] | None = None, platform: str | None = None) -> dict:
    logical, physical = resources or cpu_resources()
    if requested < 0 or requested > 1024:
        raise ValueError('CPU threads must be Automatic or between 1 and 1024.')
    nx, ny = control_values(output/'claw.data', 'num_cells')
    cap, = control_values(output/'amr.data', 'max1d')
    levels, = control_values(output/'amr.data', 'amr_levels_max')
    if requested:
        count, reason = requested, 'saved/manual selection'
    elif kind == 'WAVE':
        count, reason = min(8, logical), 'WAVE baseline default (separate engine)'
    elif levels > 1:
        count, reason = min(8, logical), 'AMR baseline thread limit'
    else:
        patches = initial_patch_count(nx,ny,cap)
        if nx*ny <= 16384:
            limit = 1
        elif nx*ny < 262144:
            limit = 4
        else:
            # Do not extrapolate tuning beyond the measured CPU range.
            limit = min(32,logical) if (platform or sys.platform) == 'win32' else min(16,physical)
        count = max(1, min(logical, patches, limit))
        reason = 'bounded uniform-grid scheduling'
    return dict(policy=POLICY_VERSION, mode='manual' if requested else 'auto',
                requested_threads=requested, resolved_threads=count, reason=reason,
                logical_processors=logical, physical_cores=physical,
                num_cells=[nx, ny], levels=levels, max1d=cap)
