# CPU optimization implementation summary

Reference: Desktop 1.0.1, commit `786b8b2`. The reference checkout and managed
runtimes remain separate. See [results and raw evidence](CPU_OPTIMIZATION_RESULTS.md)
for the measurements, limits and reproduction commands.

| Plan stage | Accepted outcome | Evidence |
| --- | --- | --- |
| 0. Equivalence/timing harness | Implemented | Binary64 state/auxiliary values, step/CFL history, AMR coverage, maximum/arrival diagnostics, gauges and boundary/source budgets; source/input/executable hashes; frozen compile inputs; separate uninstrumented timings and verified lossless archives. |
| 1. Patch/thread policy | Enabled for eligible automatic runs | Legacy manual counts preserved. Conservative exact-coordinate check; AMR/custom/small/narrow/manual patch settings retained. Five-repeat Windows and Ubuntu representative comparisons pass. |
| 2. Exact-empty slices | Enabled | Full-state matrix and directional ghost/residual-momentum/tiny-depth tests pass. No representative slowdown over 5%. |
| 3. Maximum-map reuse | Scratch enabled; mappings disabled | Incremental state checks, worker ownership, bounds and invalidation tests pass. Mapping reuse is slower on both platforms and remains opt-in for reproduction. |
| 4. Initialization | Single-pass XYZ reader enabled | Stage timing isolates initial-depth parsing; ten measured paired startup trials support a modest gain. Exact values, changed contents, malformed files and growth tested. No disk cache. |
| 5. Compiler/OpenMP | Existing O2 and waiting/placement retained | Five-repeat independent alternatives overlap the reference ranges. Lower CPU usage is distinguished from lower elapsed time. |
| Coupled and UI | Production runtime/source checks passed | Identical transfer geometry/table/ledger and AVAC/WAVE outputs; lake-rest displacement 8.88e-16 m. All 33 unit tests per platform; result views, profiles, gauges, CSV, GeoTIFF, image and MP4 exports pass. |
| Packaging/installation/publication | Final release gate | Installer, installed payload and launch evidence is provided with release 1.0.2 in AVACDesktop-1.0.2-Verification.json. Publication requires these checks. |

There are 108 Windows incremental native comparisons (empty slices; empty
plus buffers; those plus mappings; reader alone), another 27 for the final
Windows combination, and 27 for the Ubuntu combination. Five additional
cases on each platform compare actual native gauges, two monitoring grids
and exact boundary/source budgets. The selected parallel stress counts are
32 on Windows and 16 on Ubuntu: each compares 1,297 native snapshots and
66,406,400 cell states across 128 patches, including diagnostic state.

Coverage correction: the first matrix requested gauges through configuration,
but normal Desktop preprocessing disables imported native gauges. Its evidence
therefore establishes state/maxima equivalence, not native-gauge coverage. The
additional five cases explicitly restore gauges and shifted bilinear monitoring.

The new native routines are AVAC-specific overrides. Shared Clawpack sources
and WAVE scientific sources are unchanged. Shipped real-terrain builds are
validated on both platforms; unshipped SGN/PETSc/MPI modes are not enabled.
Scientific instrumentation is confined to audit builds and is absent from
production executables. The deferred Kerswell benchmark remains separate.
