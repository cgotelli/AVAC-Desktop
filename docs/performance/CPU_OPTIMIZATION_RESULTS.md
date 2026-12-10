# Physics-preserving CPU optimization evidence

This records the implementation and release gates for the 1.0.2 candidate.
Packaging and installed-application acceptance remain pending. The reference
is Desktop 1.0.1, commit `786b8b2`, with the same AVAC 4.5, WAVE and Clawpack
versions. The Kerswell analytical benchmark remains deferred.

## Windows controlled measurements

Ryzen 9 9950X3D, 16 physical cores / 32 logical processors; native Windows;
GFortran 13.2.0. The Alpine case has 1,157 by 726 cells at 5 m, 20 simulated
seconds and five saved frames. Runs used warm filesystem caches, one excluded
warm-up and five measured repetitions per variant, alternating forward/reverse
variant order. No compilation or competing validation solver ran during timing.
Scientific instrumentation was absent from these executables.

| Variant | Threads | Patch cap | Median process seconds | Min–max |
| --- | ---: | ---: | ---: | ---: |
| Reference, current Desktop default | 8 | 250 | 15.127 | 14.974–15.453 |
| Reference | 16 | 250 | 13.477 | 13.094–13.749 |
| Reference | 32 | 250 | 14.372 | 14.031–14.522 |
| Empty-slice shortcut | 16 | 250 | 12.637 | 12.465–12.955 |
| Empty slices + scratch reuse | 16 | 250 | 12.202 | 12.025–12.432 |
| Above + experimental mapping cache | 16 | 250 | 13.279 | 12.849–13.976 |
| Single-pass input reader alone | 16 | 250 | 13.265 | 12.826–13.579 |
| Reference, smaller patches | 16 | 125 | 11.863 | 11.737–12.323 |
| Reference, smaller patches | 32 | 125 | 11.228 | 11.124–11.634 |
| Empty slices + buffers + input reader | 32 | 125 | 10.381 | 10.327–10.610 |

The combined candidate took **31.4% less elapsed time** than the eight-thread
reference, or **27.8% less** than the reference at the same 32 threads. Every
saved fixed-grid field and maximum map was byte-identical. These are measured
results for this workload and machine, not a universal speed guarantee.

Median peak resident memory was 284.0 MiB for the eight-thread reference,
368.8 MiB for the 32-thread reference and 318.7 MiB for the combined candidate.
Native summed integration CPU time was respectively 64.766, 157.438 and
97.547 CPU seconds. Faster elapsed time therefore does not imply less CPU
consumption than the eight-thread default.

Independent compiler/runtime trials gave medians of 13.200 s for `-O3`,
13.003 s for `-O2 -flto`, 13.683 s for passive OpenMP waiting and 13.295 s for
core placement/spread. Their timing ranges overlap the reference; no Windows
speed gain is established for these settings. Production retains `-O2`, portable
CPU requirements and normal waiting/placement. No fast-math option was used.

The mapping cache was **8.8% slower than scratch reuse alone**. Its bounded,
thread-local implementation remains reproducible with `-DAVAC_FGMAX_MAPPING`,
but is disabled in normal builds. Dynamic patch scheduling and the memory
budget limit reuse; adding a cache is not automatically an optimization.

Raw repetitions: [Windows controlled measurements](implementation-evidence/windows-alpine-controlled.json).
The representative Windows series also used five measured repetitions:

| Case | Reference setting | Reference median (s) | Candidate setting | Candidate median (s) |
| --- | --- | ---: | --- | ---: |
| Small, 400 by 200 cells, 0.2 m, 8 s | Default 8 threads / cap 250 | 11.043 | Automatic 2 threads / cap 250 | 10.039 |
| Mostly wet, same grid and duration | Default 8 threads / cap 250 | 29.938 | Automatic 2 threads / cap 250 | 29.185 |
| Narrow, 1,600 by 60 cells, 0.2 m, 12 s | Default 8 threads / cap 250 | 6.219 | Automatic 4 threads / cap 250 | 5.871 |
| Alpine, extended to 60 s | 32 threads / cap 250 | 32.223 | 32 threads / cap 125 | 21.774 |
| Alpine, startup-focused, two frames | Reader reference, 16 threads | 5.393 | Single-pass reader, 16 threads | 5.170 |

The small, wet and narrow reference at the *same selected thread count* took
10.847, 29.721 and 6.157 s respectively. Thus the combined solver also improved
these cases independently of the thread-count adjustment. No measured
representative case showed a repeatable slowdown over 5%. A second balanced series confirmed the startup trend: 6.436 s reference versus
6.097 s with the reader. Eight of the ten paired measured trials were faster.
Ranges overlap, so the modest startup benefit is reported separately from the
larger combined gain, without a universal startup-speed claim.

Raw repetitions: [Windows representative measurements](implementation-evidence/windows-representative.json).

## Ubuntu 24.04 / WSL2 controlled measurements

The same host and Alpine workload used GFortran 13.3 and the Linux filesystem.
Again, each row excludes a warm-up and includes five measured repetitions.

| Variant | Threads | Patch cap | Median process seconds | Min-max |
| --- | ---: | ---: | ---: | ---: |
| Reference, current default | 8 | 250 | 12.105 | 11.910-12.397 |
| Reference | 16 | 250 | 9.888 | 9.524-10.038 |
| Reference | 32 | 250 | 10.446 | 10.293-10.685 |
| Empty slices | 16 | 250 | 8.697 | 8.510-9.082 |
| Empty slices + scratch reuse | 16 | 250 | 8.931 | 8.684-9.143 |
| Above + experimental mappings | 16 | 250 | 9.732 | 9.504-10.198 |
| Reader alone | 16 | 250 | 10.050 | 9.316-10.208 |
| Reference, smaller patches | 16 | 125 | 8.289 | 8.193-8.819 |
| Combined, selected policy | 16 | 125 | 7.823 | 7.740-7.972 |
| Combined, extra logical threads | 32 | 125 | 7.674 | 7.580-7.879 |

The selected 16-thread combination took **35.4% less elapsed time** than the
reference default, and **20.9% less** than the reference at 16 threads. The
32-thread range overlaps the 16-thread range, while its native CPU time rises
from 79.986 to 151.171 CPU seconds. The Linux policy therefore retains the
16-physical-core bound. Peak resident memory medians were 274.55 MiB for the
reference default and 280.17 MiB for the selected combination.

Scratch reuse alone did not establish an additional Linux gain over the empty
shortcut: those ranges overlap. The mapping cache was about 9% slower than
scratch reuse. Compiler/runtime medians were 9.170 s for O3, 9.656 s for LTO,
9.650 s for passive waiting and 9.751 s for core/spread placement. All overlap
the reference range; no alternative is promoted. Passive waiting reduced
native CPU time from 111.565 to 77.835 CPU seconds, without an established
elapsed-time gain. This distinction is retained in the evidence.

Raw repetitions: [Ubuntu controlled measurements](implementation-evidence/ubuntu-alpine-controlled.json).
The Windows startup confirmation is [recorded separately](implementation-evidence/windows-startup-confirmation.json).
A missing Windows two-thread scaling point was filled at 38.029 s, with
identical saved fields; that single observation is not a release-speed claim.

The representative Ubuntu series also passed five repetitions with identical
saved fields and no repeatable slowdown above 5%:

| Case | Reference setting | Reference median (s) | Candidate setting | Candidate median (s) |
| --- | --- | ---: | --- | ---: |
| Small, 0.2 m, 8 s | Default 8 threads / cap 250 | 9.653 | Automatic 2 threads / cap 250 | 8.053 |
| Mostly wet, 0.2 m, 8 s | Default 8 threads / cap 250 | 26.398 | Automatic 2 threads / cap 250 | 24.545 |
| Narrow, 0.2 m, 12 s | Default 8 threads / cap 250 | 4.749 | Automatic 4 threads / cap 250 | 4.476 |
| Alpine, extended to 60 s | 16 threads / cap 250 | 24.928 | 16 threads / cap 125 | 19.403 |

At the same selected thread count, small/wet/narrow reference medians were
9.546, 25.743 and 4.775 s. Raw repetitions are in the
[Ubuntu representative measurements](implementation-evidence/ubuntu-representative.json).
The two-thread small-grid measurements also fill that missing scaling point
from the initial investigation. Timing series ran sequentially; compilation,
numerical stress tests and export tests were paused throughout them.

## Numerical checks and rejected partition change

The audit captures binary64 depth/momenta, auxiliary values, each level's
time/CFL, synchronized AMR coverage and full-precision maxima/arrival times.
It reads native state without calling the output writer or changing output
times. Cells are sorted by level and integer spatial index; changed refinement
coverage cannot be hidden by resampling. Separate flux/source budget hooks
compare boundary fluctuations, internal Riemann contributions, dry corrections
and split friction/source terms, rather than imposing incorrect momentum
conservation on dissipative flows.

The original ten-case matrix passed 27 Windows comparisons for each of four
source candidates (empty slices; empty slices plus scratch reuse; those plus
mapping reuse; and the reader alone), then 27 for the final combination. The combined build
also passed 27 Ubuntu/WSL comparisons. Coverage includes all three rheologies,
uniform/two-level AMR, altitude zones, slope/curvature/static corrections,
wet/dry fronts, narrow geometry and late spreading. Additional cases with two
monitoring grids (constant and shifted bilinear interpolation), native gauges
and exact budget comparisons passed for all three rheologies, AMR and zones
on both platforms.

An explicitly forced 125-cell cap on the 0.2 m synthetic grid was **rejected**.
The initial depth already differs by up to `3.5749181392930041e-14` m; the
maximum difference across saved binary32 field components grows to about
0.211 by eight seconds. This occurs in the unchanged reference solver: patch
origins change floating-point coordinate arithmetic in initial-depth overlap
integration. It is not a cache or dry-slice error. The optimized solver with
the original partition passes the full-precision comparison.

Automatic partitioning consequently requires a conservative exact-coordinate
check. Using exact rational representations of the input doubles, it verifies
that domain endpoints, cell-centre offsets, bisections and ghost-cell offsets
fit an exactly representable lattice. Common decimal spacings such as 0.2 m
fall back to the original cap. A 0.25 m counterexample passes the same forced
partition comparison. The implementation changes no coordinates or spacing
to obtain eligibility. AMR, narrow/small domains, manual projects and custom
backend caps retain their established partition settings.

## Reproduction

Use `tools/profile_avac.py build --audit` for validation-only executables and
`tools/validate_avac_optimization.py` for the small-case matrix. `--gauges` on
preparation explicitly restores in-domain native gauges after normal Desktop
preprocessing; the first matrix otherwise intentionally inherits Desktop's
disabled imported gauges. `--extra-monitor` adds shifted bilinear coverage.
`run --audit --budget` records patch budgets for identical-partition comparisons.

Use independently compiled uninstrumented executables and
`tools/benchmark_cpu_candidates.py` for timing. The explicit schedule records
solver, case, reference, threads, patch cap and OpenMP overrides. Native and
process timings, peak memory, source/input/executable hashes and all scientific
output hashes are retained. Optional scientific-output archives are lossless
and verified before removing their raw timing copies.

The 32-thread Windows and 16-thread Ubuntu stress checks each compared 1,297
native snapshots, 66,406,400 cell states and 2,594 diagnostic-grid states across
128 work patches. Native gauges and saved fields also matched exactly.

Freshly built production runtimes pass the Alpine and AMR saved-field checks on
both platforms. Explicit reference/candidate coupled runs match AVAC/WAVE output
files, transfer faces/source tables, volume/momentum ledgers and surface histories.
The zero-inflow basin remains within 8.88e-16 m of rest (existing limit 1e-10 m).
All 33 unit regressions pass on each platform, along with source-UI result views,
profiles, gauges, CSV, GeoTIFF, image and map/profile MP4 exports.

The baseline managed runtimes remain separate. Installer/installed-application
gates must pass before publication; their final record accompanies release 1.0.2.
