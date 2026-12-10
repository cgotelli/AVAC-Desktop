# CPU optimization plan — 10 December 2026

The objective is to reduce AVAC Desktop calculation time while preserving the
physical model, numerical method and scientific results. This is an
implementation plan, based on the [66-run CPU investigation](CPU_PROFILE_2026-12-10.md).
It does not enable the experimental solver or change existing projects.

Prioritize mesh partitioning and thread selection. Then remove demonstrably
redundant calculations and repeated setup work. Treat every optimization as a
separate change with its own baseline comparison and rollback.

## Constraints that every change must satisfy

Preserve all of the following:

- Equations, friction/rheology and material parameters, gravity, slope and
  curvature switches, initial conditions and boundary conditions.
- Cell sizes, numerical order, Riemann solvers, limiters, wet/dry thresholds,
  momentum regularization, CFL acceptance/target, time-step selection rules,
  AMR refinement criteria, refinement ratios and regridding cadence.
- Avalanche-to-water conversion location, source timing, volume/momentum
  transfer, density scaling, damping and shoreline handling.
- Output times, diagnostic definitions and precision. Maximum maps continue
  to be checked every native step; numerical validity checks remain enabled.

Preserving equations alone is insufficient: an optimization can still change
the numerical solution through altered AMR coverage, stale data, races or
floating-point arithmetic. Those are validation failures to investigate.
Do not use a coarser mesh, reduced precision, larger time steps, less frequent
diagnostics, `-ffast-math` or `-Ofast` to meet performance targets.

The deferred Kerswell analytical comparison remains a separate scientific
task. Existing baseline equivalence demonstrates preservation, not independent
proof that the underlying model is physically correct.

## Implementation sequence

### 0. Establish numerical equivalence and performance gates

Extend [`tools/profile_avac.py`](../../tools/profile_avac.py) before changing
production code. Pin source/input hashes, compiler, executable, resolved thread
count, patch settings and environment for each run. Use the current release
as an immutable reference on each platform.

Add validation-only binary64 snapshots of native state and accepted-step
time/CFL history for small deterministic cases. Compare cell states in a
canonical spatial order, including depth and momentum. For a uniform grid,
exclude duplicated ghost cells when assembling patch interiors. For AMR,
compare the same hierarchy and level coverage; a different refinement history
must not be concealed by resampling both runs onto a coarse output grid.

Retain comparisons of all saved fixed-grid fields, maximum maps, gauges, wet
extent, arrival times and mass/momentum histories. Matching binary32 frames
alone, as in the initial profiling exercise, is not sufficient for accepting
new solver code.

Use bitwise state/output equivalence as the initial target for these
work-avoidance and caching changes, comparing baseline and candidate on the
same platform. Patch-file layouts may differ, so compare their canonical
fields. Investigate any discrepancy before proceeding; do not introduce a
looser tolerance merely to pass an optimization. Analytic/invariant checks
retain their existing justified tolerances, independently of equivalence.

Run numerical instrumentation separately from performance measurements.
For timings, alternate baseline/candidate runs, perform at least five measured
repetitions of a candidate being considered for release, and distinguish warm
cache runs from first-launch behavior. Record complete process time, native
integration time, CPU time and peak memory. Never time competing solver runs
or compile concurrently with them.

Deliverable: repeatable baseline/candidate comparison with explicit failures
for missing outputs, non-finite values, changed refinement history or changed
scientific fields.

### 1. Improve patch sizing and thread selection

Primary locations: [`setrun.py`](../../native/src/AVAC/setrun.py),
[`project.py`](../../avac_desktop/project.py),
[`execution.py`](../../avac_desktop/execution.py).

1. On uniform grids, compare the current maximum patch dimension of 250 with
   125, leaving cell size and domain unchanged. Cover large, small, long/narrow
   and mostly wet domains, including flows crossing internal patch boundaries.
2. Measure thread counts 1, 2, 4, 8, 16 and 32 where the machine supports them.
   Fill the missing patch-only 32-thread comparison before attributing the
   combined prototype's Windows improvement to a particular change.
3. Start with the existing compiler settings. Evaluate patch and thread
   changes independently and together before mixing in code optimizations.
4. Develop a bounded selection policy based on domain dimensions, patch count,
   platform and available CPU resources. Avoid a hard-coded universal choice
   of either 125 cells or 32 threads. Do not run an expensive hidden calibration
   before every simulation.
5. Preserve explicit project thread choices. An automatic choice, if added,
   must record its resolved settings in run metadata and leave the numerical
   configuration unchanged. Tune AVAC and WAVE separately; an AVAC result is
   not evidence for changing WAVE defaults.

Initially retain the current AMR patch cap of 60. AMR patch sizing is a
separate experiment because it can affect clustering and refined coverage.
Do not enable a new AMR policy unless the refinement-history and numerical
equivalence checks pass.

Evidence: at 16 threads, patch sizing alone reduced the measured Windows median
from 16.67 to 14.13 s and the WSL median from 9.88 to 8.29 s, approximately
15–16%, at unchanged resolution. Windows also benefited from thread tuning;
WSL and the small case preferred different thread counts.

Deliverable: validated performance settings with a conservative fallback to
the current policy for unvalidated cases.

### 2. Validate and integrate the exact-empty-slice shortcut

Primary location: [`flux2fw.f`](../../native/src/AVAC/flux2fw.f);
candidate: [experimental patch](empty-slice.patch).

After clearing the flux output arrays, skip a slice's Riemann/limiter work only
when every state component, including ghost cells, is exactly zero. Set its
CFL contribution to zero. Preserve source-term processing and the normal path
for nonzero residual momentum, tiny positive depths and wet ghost cells.

Add focused comparisons for an empty interior with a wet ghost cell, a front
entering a dry patch, nonzero momentum at zero depth, and both sweep directions.
Compare all supported rheologies and time-step acceptance histories. Audit
source lists so this change only reaches intended AVAC builds; do not apply
it blindly to a different multilayer formulation or to WAVE.

Evidence: the shortcut reduced the WSL median by about 9% relative to `-O3`
alone. The Windows elapsed-time comparison showed no clear additional benefit
at 16 threads. Check longer runs and mostly wet cases for scan overhead before
making it the default.

Deliverable: a small, independently reversible solver change, enabled only
after numerical equivalence and representative performance checks pass.

### 3. Reuse maximum-map mappings and scratch memory

Primary locations:
[`fgmax_interp.f90`](../../native/clawpack-v5.14.0/geoclaw/src/2d/shallow/fgmax_interp.f90)
and [`fgmax_frompatch.f90`](../../native/clawpack-v5.14.0/geoclaw/src/2d/shallow/fgmax_frompatch.f90).

First reuse correctly sized scratch buffers per worker, retaining every
necessary initialization. Then, as a separate change, cache the fixed-grid
point indices and interpolation weights associated with a patch. Preserve
the interpolation expression and floating-point evaluation order.

Key mappings by patch geometry, level, patch generation and monitoring-grid
definition/interpolation method. Invalidate them when patches are created,
destroyed, resized or regridded, or monitoring grids change. Avoid assuming
that a reused patch identifier refers to the same geometry. Do not cache
time-dependent state or auxiliary values as if they were static.

Keep caches thread-safe, bounded in memory and owned by a specific run.
Test multiple monitoring grids, points near patch/ghost boundaries, AMR
changes and repeated project runs. Because these routines are shared with
GeoClaw/WAVE, test every affected build or use an explicit AVAC override while
the optimization is being validated.

Evidence: maximum-map mapping/interpolation accounted for about 14% of sampled
single-thread CPU cycles. This is a target for investigation, not a promised
14% reduction in elapsed time. Maximum values must still be updated every step.

Deliverable: buffer reuse and mapping reuse as separate validated changes.

### 4. Measure and reduce Windows startup overhead

Instrument native terrain/initial-condition reading, parsing, allocation,
initialization and finalization. Approximately 6–7 s of the measured Windows
process time was outside the native integration timer; its cause has not yet
been isolated.

Optimize the measured bottleneck only. If repeated parsing is significant,
evaluate a lossless cache of the exact parsed double-precision arrays. The
cache must reproduce the current reader's values, registration, dimensions,
nodata treatment and coordinate interpretation; it must not resample or
requantize data.

Use content hashes plus relevant import options and reader/cache versions for
invalidation. Test changed contents at the same filename, malformed/stale
caches and both supported ASCII header conventions, including native GeoClaw
rasters. On cache failure, fall back to the normal reader. Keep cache files in
the project/workspace cache area and preserve the corrected save-location
behavior. Treat source data as authoritative.

Deliverable: stage timing evidence first; a cache or parser change only if it
has a repeatable benefit. No speedup estimate is assigned yet.

### 5. Tune OpenMP waiting and compiler options

Compare the default waiting behavior with `OMP_WAIT_POLICY=PASSIVE`, and test
thread placement separately on Windows and Ubuntu. Select per-child-process
settings, not persistent global environment changes. Record resolved settings
in each run.

Evaluate `-O3` and link-time optimization independently of source changes.
Retain conservative floating-point semantics and portable CPU requirements.
Inspect any differences in generated arithmetic or results rather than
assuming a compiler optimization is numerically neutral.

Evidence: compiler-only wall-time gains were small. Passive waiting reduced
summed CPU time by about 30% in the WSL case, but its elapsed-time improvement
was inconclusive. Do not promote a CPU-usage reduction as a speed improvement.

Deliverable: platform-specific build/runtime settings only where they pass
the same scientific checks and produce a repeatable benefit.

## Required validation coverage

| Area | Cases and observations |
| --- | --- |
| Constitutive models | Coulomb, Voellmy and cohesive Voellmy; altitude-dependent parameter zones; existing slope/curvature/static-friction settings retained |
| Domain and flow | Small and Alpine domains; long/narrow geometry; mostly dry and mostly wet states; wet/dry fronts and internal patch crossings |
| Time evolution | Initial release, established motion, late spreading/stopping; extend beyond the original 20 s Alpine timing window |
| AMR | Uniform and two-level cases; creation/destruction of refined patches; identical refinement coverage and step history for accepted changes |
| Coupling | Existing synthetic avalanche-to-lake case; identical transfer faces, time series, volume/momentum ledger and generated WAVE source; compare wave fields, gauges and maxima |
| Rest state | Zero-inflow lake using the existing lake-at-rest threshold; detect artificial downstream surface displacement |
| Execution | Windows and Ubuntu/WSL; one thread and selected parallel counts; repeated runs; project save/reopen; correct runtime and workspace selection |
| Other build modes | Inventory affected source reuse; validate any shipped affected modes, or leave them on the baseline implementation |

Extend the existing [`acceptance_synthetic.py`](../../tools/acceptance_synthetic.py)
and [`check_lake_rest.py`](../../tools/check_lake_rest.py) to accept explicit
baseline/candidate runtimes and result directories. Do not rely on whichever
acceptance folder happens to be newest. Reuse the available synthetic basin;
the missing historical flume project is not required.

Mass and momentum comparisons must include boundary fluxes, friction/source
terms and coupling transfer; neither total momentum nor domain mass is
necessarily constant in these open, dissipative simulations. Compare the
appropriate budgets against the baseline instead of imposing an incorrect
conservation test.

Existing project, raster-import, engine-control and visualization tests remain
part of release checks. Profile/gauge exports and combined avalanche/wave
views must continue to load the same results.

## Acceptance and delivery

1. Pass the scientific comparisons for each change independently, then for
   the final combination. No unexplained state, wet-front, peak, arrival-time,
   transfer or refinement-history change is accepted.
2. Demonstrate a repeatable wall-time benefit on representative target cases.
   If a candidate's timing range overlaps the baseline, collect more samples
   before claiming a gain. Investigate a repeatable slowdown over 5% on any
   representative case; restrict the policy or keep that case on the baseline.
3. Recheck memory use, multithreaded determinism and combined behavior. Gains
   from separate changes must not be added together as if independent.
4. Preserve explicit project settings and record the actual executable and
   tuning used. Keep the baseline runtime available for comparison/rollback.
5. Build Windows and Ubuntu packages, test the packaged executables, install
   the Windows update on this PC and test the Ubuntu package in WSL. Complete
   normal release checks before publishing a performance release with measured
   results and stated limits.

The first implementation milestone is stages 0–2: establish stronger
equivalence checks, improve uniform-grid scheduling and validate the dry-slice
shortcut. Use the observed 33% Windows reduction versus the current default
as a result to reproduce under broader validation, not a guaranteed speedup
for every project. Later stages proceed only where profiling justifies them.
