# AVAC CPU performance investigation — 10 December 2026

Implementation follow-up: [CPU optimization plan](CPU_OPTIMIZATION_PLAN.md).

AVAC has measurable CPU optimization opportunities. Better partitioning of the
mesh is the most consistent improvement in these experiments. Avoiding redundant
flux calculations in exactly empty grid slices also helped under WSL, but did
not show a clear additional Windows elapsed-time gain over `-O3` alone. The
benefit of increasing the thread count depends on both the mesh and the
operating system.

This report measures the AVAC solver in Desktop 1.0.1. The experimental solver
was built separately; this investigation does not replace the installed runtime
or change a project. WAVE execution, coupling preprocessing, GUI rendering and
the deferred Kerswell analytical benchmark are outside this measurement.

## Measurements on this PC

Hardware: AMD Ryzen 9 9950X3D, 16 physical cores / 32 logical processors, 128 GB
RAM. Tests ran sequentially on native Windows and Ubuntu 24.04 under WSL2.
WSL inputs and results were on its Linux filesystem, not `/mnt/c`. Windows
inputs and results were on the local C: drive. Compiler: GCC/GFortran 13.2 on
Windows and 13.3 on Ubuntu. Release compilation uses `-O2 -fopenmp`.

Sources: AVAC-Desktop commit `786b8b2` (1.0.1), AVAC 4.5 upstream
`28809da54e94169260e6df7ce6c10fa39df565bc`, with Desktop integration changes,
and Clawpack 5.14.0. Executable and source hashes are retained in the measurement
JSON files alongside this report.

Three workloads were prepared:

| Case | Definition | Platform |
| --- | --- | --- |
| Alpine uniform | Pinned Alpine tutorial DEM, explicitly resampled to 5 m; 1,157 × 726 cells; 24 release polygons; Voellmy; 20 s simulated; five saved frames | Windows and WSL |
| Alpine AMR | Same terrain and releases; two levels, 10 m base and 5 m finest spacing; 20 s; five frames | WSL |
| Small synthetic | 80 × 40 m inclined terrain at 0.2 m; 400 × 200 cells; 2 m initial release thickness; 8 s; five frames | WSL |

These are performance workloads, not new physical validation cases. In
particular, the Alpine benchmark measures the first 20 simulated seconds,
including large dry areas. The amount of dry area changes as an avalanche
spreads, so the dry-slice benefit may change later in a run.

Reported elapsed times cover the entire native process: startup, terrain
reading, time integration and final output. They exclude Python preparation,
copying benchmark inputs and subsequent output comparisons. The native
`timing.txt` counters cover a shorter interval, so they are retained separately.
The principal optimization comparisons have three repetitions; most thread
scaling points have one. Repetitions used warm filesystem caches, without
exclusive machine access or controlled CPU clocks. Small differences should
therefore not be interpreted as statistically established improvements.

Native Windows Alpine uniform results, with three repetitions per row:

| Variant | Median seconds | Range | Elapsed reduction vs default |
| --- | ---: | ---: | ---: |
| Release, 8 threads (Desktop default) | 18.88 | 18.63–19.40 | 0.0% |
| Release, 16 threads | 16.67 | 16.32–16.80 | 11.7% |
| Release, 32 threads | 15.14 | 14.92–15.80 | 19.8% |
| `-O3`, 16 threads | 16.30 | 15.98–16.92 | 13.7% |
| `-O3` plus empty-slice shortcut, 16 threads | 16.30 | 16.00–16.41 | 13.6% |
| Release with patch cap 125, 16 threads | 14.13 | 13.71–14.41 | 25.2% |
| Combined prototype, 16 threads | 13.80 | 13.51–13.86 | 26.9% |
| Combined prototype, 32 threads | 12.62 | 12.06–12.80 | 33.2% |

The combined prototype uses `-O3`, the empty-slice shortcut and a maximum patch
dimension of 125. At 32 threads it reduces elapsed time by
33.2% relative to the current eight-thread default,
or 16.6% relative to the release at the **same 32 threads**.
The first comparison includes thread tuning; the second compares solver/patch
changes. The single-thread release took 73.49 s, and four threads
took 25.52 s (one run each).

Unlike WSL, Windows benefited from 32 threads on this case. At 16 threads,
`-O3` and the empty-slice prototype had essentially the same process-time
median, so the isolated shortcut has no clear additional Windows elapsed-time
benefit in these measurements. The patch-size improvement is much clearer.
Only the combined prototype, not the patch-only variant, was tested at 32
threads, so those two contributions cannot be separated there.

The best thread count remains case-dependent: using more threads increased
the release's native summed CPU time even where it reduced wall time.
Windows and WSL also use different compilers, runtimes and filesystems; their
timing difference is not attributed to the operating system alone.

![AVAC CPU scaling and Windows optimization comparison](cpu-performance.png)

The figure can be regenerated with `python docs/performance/plot_profile.py`
in an environment with Matplotlib and NumPy.


WSL thread scaling, in elapsed seconds:

| Threads | Alpine uniform | Alpine AMR | Small synthetic |
| ---: | ---: | ---: | ---: |
| 1 | 49.79 | 50.72 | 14.91 |
| 2 | 28.15 | — | — |
| 4 | 16.77 | 16.06 | 9.74 |
| 8 | 12.18 | 10.57 | 10.11 |
| 16 | 9.88¹ | 8.10 | 10.82 |
| 32 | 10.53 | 8.32 | 12.69 |

¹ Median of three runs; range 9.64–10.41 s. Other entries are one run each.
The small case has only two initial patches; four threads was the fastest
tested setting, but two threads was not measured. This is evidence against a
universal high thread count, not proof of its optimal setting.

## Where CPU time goes

Linux `perf` sampled user-space CPU cycles at 199 Hz, using an `-O2 -g
-fno-omit-frame-pointer` build and DWARF call stacks. Both profiles reported
zero lost samples. The instrumented single-thread run took 49.87 s, compared
with 49.79 s for the release binary, and produced identical saved scientific
outputs. The 16-thread profile also matched the release outputs.

The single-thread profile contained about 9,000 samples. Largest self costs:

| Function / operation | Sampled cycles | Interpretation |
| --- | ---: | --- |
| `flux2` | 13.90% | Flux construction, limiter/transverse-wave preparation |
| `memset` | 13.20% | Array initialization and clearing |
| `rpn2` | 9.80% | Normal Riemann solver |
| `fgmax_interpolate` | 9.53% | Interpolation for maximum-value maps |
| `step2` | 9.00% | Two-dimensional flux sweeps and array handling |
| `memmove` | 5.48% | Array copying |
| `rpt2` | 4.85% | Transverse Riemann solver |
| `limiter_range` | 4.24% | Flux limiting |
| `fgmax_frompatch` | 4.16% | Maximum-value sampling / patch mapping |
| `riemann_aug_JCP` | 3.51% | Augmented Riemann solver |
| `check4nans` | 3.12% | Numerical validity checks |
| `b4step2` | 2.93% | Per-step preparation |

These are self costs, not inclusive call-tree totals. Array clearing and
copying account for roughly 19% together; maximum-value mapping/interpolation
account for about 14%, excluding costs charged to their callees.

At 16 threads, about 24.2% of sampled cycles were in OpenMP barrier waits and
another 1.8% in a mutex wait. These percentages describe CPU activity across
threads, not fractions of elapsed time. They explain why adding more threads
can increase CPU consumption without finishing sooner.

AVAC parallelizes over grid patches in
[`advanc.f`](../../native/clawpack-v5.14.0/geoclaw/src/2d/shallow/advanc.f).
The uniform tutorial starts with only 32 patches under the current
[`max1d=250` setting](../../native/src/AVAC/setrun.py). Some patches are much
more expensive than others. A maximum patch dimension of 125 produces 128
patches at **the same spatial resolution**, giving the scheduler more work
units and changing the amount of dry work and cache behavior. These mechanisms
have not been individually separated by hardware-counter experiments.

Python preparation of the WSL Alpine case took approximately 1.60 s under
`cProfile`; loading/resampling the benchmark inputs took 0.36 s. The native
single-thread integration accounted for about 47 s. Standard frame writing
(`valout`) accounted for only 0.17 s in that run. That output counter does not
include every diagnostic cost: maximum maps are calculated during integration.
Rewriting Python or simply saving fewer frames is therefore not the first
optimization suggested by this workload. The function-level profile is from
Linux; it should not be read as a function-level Windows profile.

## Controlled optimization experiments

WSL Alpine uniform, all with 16 threads; medians and ranges of three runs:

| Variant | Median seconds | Range | Elapsed reduction vs release |
| --- | ---: | ---: | ---: |
| Current release | 9.880 | 9.645–10.412 | — |
| `-O3` | 9.514 | 9.251–9.518 | 3.7% |
| `-O3 -flto` | 9.374 | 9.350–9.733 | 5.1% |
| `OMP_WAIT_POLICY=PASSIVE` | 9.658 | 9.460–10.079 | 2.3% |
| Release solver, maximum patch dimension 125 | 8.288 | 8.035–8.663 | 16.1% |
| `-O3` plus empty-slice shortcut | 8.662 | 8.616–8.707 | 12.3% |
| `-O3`, empty-slice shortcut and patch dimension 125 | 7.948 | 7.809–7.992 | 19.6% |

The combined prototype reduced elapsed time by 34.8% relative to the measured
8-thread release run, or by 19.6% relative to the 16-thread release median.
These are different comparisons; the larger number includes thread tuning.
Relative to `-O3` alone, adding the empty-slice shortcut reduced the median by
8.9%. Thus the entire 12.3% difference cannot be attributed to that shortcut.

`PASSIVE` reduced the native summed CPU-time median from 112.1 to 78.6 CPU
seconds, about 30%, while changing wall time only slightly. This is a promising
way to reduce busy waiting, but the wall-time improvement is within the observed
variation. GCC documents that [the wait policy controls waiting behavior](https://gcc.gnu.org/onlinedocs/libgomp/OMP_005fWAIT_005fPOLICY.html),
and [the corresponding spin count](https://gcc.gnu.org/onlinedocs/libgomp/GOMP_005fSPINCOUNT.html)
differs between passive, active and unset policies.

The compiler-only gains are small and overlap the release run range. They are
secondary candidates, rather than the main result. `-O3` adds optimization
passes; `-Ofast` also relaxes floating-point standards, as described in
[GCC's optimization options](https://gcc.gnu.org/onlinedocs/gcc-13.3.0/gcc/Optimize-Options.html).
Neither `-Ofast`, `-ffast-math` nor machine-specific `-march=native` was used.

The experimental [empty-slice patch](empty-slice.patch) returns from `flux2`
after clearing its output arrays when **every state component, including ghost
cells, is exactly zero**. It sets the slice CFL contribution to zero. It does
not replace a small nonzero depth with zero, skip wet ghost cells, or skip
source-term handling in `stepgrid`. AVAC already has a similar whole-patch
shortcut in [`step2.f90`](../../native/src/AVAC/step2.f90); this extends the
idea to empty rows/columns within a partly wet patch.

At eight threads, the `-O3`/empty-slice prototype also completed the small case
in 8.74 s versus 10.11 s and the AMR case in 10.01 s versus 10.57 s, with
identical saved scientific outputs. These are single-run comparisons.

## Numerical comparisons and limits

Every completed experiment was checked against the single-thread release run
for its own case and platform. All fixed-grid frames **and maximum-map files**
were byte-identical. Where numeric comparisons were performed, the maximum
absolute difference across the saved fixed-grid binary fields was zero.

Thread changes, compiler changes, passive waiting and the empty-slice shortcut
also preserved all native scientific frame files byte-for-byte. Changing patch
size changes the raw AMR patch layout and its files; those raw files are not
byte-identical, but the common fixed-grid fields and maxima are. Diagnostic
logs such as `fort.amr` are intentionally excluded from scientific comparisons.

This checks saved binary32 fields and text maximum maps, not equality of every
internal double-precision intermediate. It does not establish correctness for
other rheologies, multilayer mode, restart files, longer runs or coupled WAVE
scenarios. Before deploying a solver change, extend regression coverage to
those supported modes, particularly wet/dry fronts, wet ghost cells, arrival
times, mass/momentum, and AMR creation/destruction. No physical switch, grid
spacing, CFL target or maximum-map sampling interval was changed between
variants of a case.

## Recommended engineering work

1. **Choose patches and thread count together.** Test an adaptive patch-size
   policy based on domain dimensions, available threads and AMR level. The
   measured 125-cell patch cap is a useful candidate, not a universal constant.
   Under WSL on this PC, 16 threads is a useful setting for the tested large
   cases; 32 did not improve them. Native Windows needs its own tuning, as
   shown above. The current Desktop default caps threads at eight.
2. **Validate and integrate the exact-empty-slice shortcut.** It is a small
   source change with measurable benefit under WSL and unchanged saved outputs
   in these tests. Its Windows elapsed-time benefit needs stronger evidence.
   Keep its exact-zero, all-components and ghost-cell conditions.
3. **Reduce repeated maximum-map setup.** `fgmax_interpolate` allocates and
   initializes scratch arrays and recomputes cell indices/interpolation weights
   on each call. Cache mappings per patch and reuse thread-local buffers, with
   invalidation on regridding and changes to the monitoring grids. This is an
   unimplemented optimization candidate; no speedup is claimed for it.
4. **Measure passive waiting and compiler settings on longer cases.** Their
   current wall-time gains are small; passive waiting does reduce CPU work.
   Investigate thread placement separately before selecting platform defaults.
5. **Instrument startup and finalization on Windows.** About 6–7 s of the
   Windows process time lies outside the native integration timer in this
   workload. Separate terrain/initial-condition reading, allocation and final
   diagnostics before choosing a caching or I/O change. This overhead matters
   particularly for short runs; it is not yet attributed to one function.

Keep maximum-map checks at every native step (`fg.dt_check=0.0`). Sampling less
often could miss peaks and change results. Similarly, do not remove validity
checks, alter the friction model or coarsen a user's mesh as a performance fix.

## Reproducing the investigation

[`tools/profile_avac.py`](../../tools/profile_avac.py) prepares isolated cases,
builds experimental solvers and records timing, hashes and output comparisons.
It requires the repository's working Python/geospatial environment, tutorial
data and managed runtime. A new workspace avoids mixing results from different
preparations. Each run name must be unique.

Example commands, from the repository root with that Python environment active:

```sh
python tools/profile_avac.py --workspace /absolute/path/avac-profile prepare --name alpine-uniform --case tutorial --cell 5 --duration 20 --frames 5
python tools/profile_avac.py --workspace /absolute/path/avac-profile run --case alpine-uniform --name baseline-t1-r1 --threads 1
python tools/profile_avac.py --workspace /absolute/path/avac-profile run --case alpine-uniform --name baseline-t16-r1 --threads 16 --reference baseline-t1-r1
python tools/profile_avac.py --workspace /absolute/path/avac-profile run --case alpine-uniform --name tile125-t16-r1 --threads 16 --max1d 125 --reference baseline-t1-r1
python tools/profile_avac.py --workspace /absolute/path/avac-profile build --name O3 --flags="-O3 -g"
python tools/profile_avac.py --workspace /absolute/path/avac-profile run --case alpine-uniform --name O3-t16-r1 --threads 16 --solver /absolute/path/avac-profile/builds/O3/xgeoclaw --reference baseline-t1-r1
```

On Windows use Windows absolute paths, `xgeoclaw.exe`, and a working `gfortran`
on `PATH` or an explicit `--compiler` path. To test the patch, apply it only in
a disposable source copy, then pass its `flux2fw.f` to `build` using
`--override-source flux2fw.f=/absolute/path/to/copy/flux2fw.f`.

For AMR preparation add `--levels 2`. For the small synthetic case use
`--case synthetic --cell 0.2 --duration 8 --frames 5`. To profile on Linux,
build with `--flags="-O2 -g -fno-omit-frame-pointer"` and pass the executable
and a working `perf` binary using `--solver` and `--perf`. Avoid running another
benchmark or compiler concurrently with a timed solver run.

Evidence files: [WSL measurements](measurements-wsl-2026-12-10.json),
[Windows measurements](measurements-windows-2026-12-10.json),
[single-thread profile](perf-wsl-t1.txt), [16-thread profile](perf-wsl-t16.txt).
Each measurement retains native wall/CPU counters, executable hash, initial
patch count and comparison status. Manifest digests summarize the per-file
hashes retained in the full experiment directories.
