# AVAC Desktop 1.0.2

AVAC spends less CPU time on redundant solver work and selects work partitions
and thread counts for eligible grids. The equations, rheology, resolution, CFL
rules, refinement criteria, output schedule and avalanche-to-wave coupling
are unchanged.

- New projects use **Automatic CPU threads**. Existing projects retain their
  saved manual count; a positive count remains available in Run. Actual thread
  and patch settings, OpenMP environment and executable hash are recorded.
- Large uniform grids can use smaller work patches at the same resolution.
  A conservative coordinate check rejects repartitioning that could change
  floating-point initial conditions. Small, narrow, AMR, custom and manual
  configurations keep their established patch policy.
- Exactly empty grid slices avoid unnecessary flux work. Wet ghost cells,
  residual momentum and arbitrarily small positive depths retain the normal
  solver path.
- Maximum-map scratch arrays are reused per worker, with their required
  initialization preserved. Diagnostic values are still checked every native
  step. The experimental point-mapping cache proved slower and stays disabled.
- Initial XYZ depth files are parsed once instead of twice, retaining binary64
  values and coordinate interpretation. No stale-data disk cache is introduced.
- Conservative `-O2` compilation and default OpenMP waiting/placement remain.
  Compiler and placement trials did not establish a sufficiently consistent
  improvement to change those defaults.

On this test PC (Ryzen 9 9950X3D, 16 cores / 32 logical processors), five warm
repetitions of the 1,157 by 726 cell Alpine case gave:

| Platform | 1.0.1 default median | Optimized median | Less elapsed time |
| --- | ---: | ---: | ---: |
| Windows 11 | 15.127 s | 10.381 s | 31.4% |
| Ubuntu 24.04 in WSL2 | 12.105 s | 7.823 s | 35.4% |

These results include automatic thread/patch selection and are workload- and
hardware-dependent. Existing manual projects receive the solver improvements;
select Automatic and prepare a new run to use automatic scheduling. More
threads can consume more total CPU time even when they finish sooner.

The validation harness compares binary64 native states, step/CFL history, AMR
coverage, maxima/arrival values and boundary/source budgets, in addition to
saved frames and gauges. It covers all three rheologies, zones/corrections,
wet/dry fronts, narrow and late-flow cases, and parallel patch crossings.
The rebuilt Windows and Ubuntu runtimes also match the reference's coupled
transfer geometry, volume/momentum ledger and wave outputs. The lake-at-rest
maximum displacement remains `8.88e-16 m`, below the existing `1e-10 m` gate.
All 33 regression tests and result-view, CSV, GeoTIFF and video-export checks
passed on both platforms.

See the [measurements, rejected experiments and reproduction tools](performance/CPU_OPTIMIZATION_RESULTS.md).
Installer, installation and launch checks are recorded in the release's
`AVACDesktop-1.0.2-Verification.json` after those gates pass.

Engine baselines remain **AVAC 4.5** (`28809da`) and **WAVE, 4 December 2026**
(`10417fe`), with Clawpack 5.14.0. These equivalence checks establish preservation
of the reference calculation, not independent physical validation. The
Kerswell analytical comparison remains deferred. The 1.0.1 reference runtimes
remain separate for comparison and rollback.
