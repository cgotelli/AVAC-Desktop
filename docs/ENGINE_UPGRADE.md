# Engine upgrade: 2026-12-04

Desktop baseline: cgotelli/AVAC-Desktop d6ac7127e41d62739ce3cafc6b1eea7635c2a6da (0.1.9).
AVAC upstream: 4.5, 28809da54e94169260e6df7ce6c10fa39df565bc.
WAVE upstream: 10417fe9a3e9d147d082f954f7aa4fe564bcfb67; no numbered release tag.

## Comparison

AVAC moves basal Coulomb/cohesive friction into the Riemann problem, adds optional static friction increase and explicit slope/curvature switches, and supplies local AMR transfer/update and positivity-limiter routines. These upstream Fortran sources replace Desktop's earlier curved-correction-flux implementation. Shared Fortran sources match the official Clawpack v5.14.0 tags: GeoClaw 11479f675dd8bb19066a2430c28206999cebf299 and AMRClaw 98ba14a90986943846a1c019f0cbad82765a60f1 (217 files compared, allowing only CRLF/LF differences). Per-file before/upstream hashes are in engine-comparison.json. Old unused Desktop Fortran files are not in the new Makefile source lists.

WAVE supplies shore_inflow_module, revised boundary discharge handling, its corrected force-dry qinit indexing, and standard water source terms. The new Fortran sources are compiled. SGN needs a separate PETSc/MPI build and is not enabled. Desktop exposes shoreline coupling only; upstream's bc mode is not exposed.

## Desktop integration differences

The GUI's configuration/preparation, terrain halo and shoreline guard, geometry handling, fort.q AMR sampling, conservative source ledger, and portable result layout are retained. This is an integration of upstream engines, not execution of the upstream notebooks verbatim. Upstream uses fgout sampling, largest wet-component selection and hole filling; Desktop retains polygon-based face generation and its existing sampling policy. This does not fix general lake re-entry/double injection in the one-way coupling.

AVAC controls now write the 4.5 parameter order and five auxiliary fields. New preparations use ASCII initial-depth and terrain data accepted by upstream, rather than Desktop's custom binary caches. The GUI exposes slope/curvature correction and static friction increase. AMR cadence is now steps, as in official Clawpack; the old seconds value is retained in old YAMLs but does not govern the new solver. Old shallow correction-flux depth values also remain readable but are not passed to 4.5.

WAVE receives the upstream source format (no Desktop version header). Desktop has already applied the density factor to Q, Q*u and Q*v, so the upstream reader is given damping=1 to avoid applying it twice. Its force-dry x anchor is changed to match the upstream corrected qinit. The actual shore source file is included in execution integrity checks.

## Checks and limits

Desktop 1.0.1 changes the fallback `friction_slope_correction` default from true
to false in the configuration adapter, native run-control writer and Fortran
module initialization, following Ancey's recommendation. The correction's
equations are unchanged. Explicit project settings are retained, with a warning
when enabled; legacy project files without this switch retain their earlier
implicit true value. Initial snow-depth slope adjustment is independent. The
Kerswell analytical comparison remains deferred.

Both Windows solvers compile with GCC 13.2.0. Complete synthetic avalanche-to-lake runs complete with Voellmy/uniform mesh and Coulomb/cohesive Voellmy with two AMR levels. Result-field loading, GeoTIFF and profile export, gauges, all three result datasets, playback and map image export are exercised by the checked-in acceptance scripts. Project tests cover parameter restoration, moving a bundle, resaving through the shortcut, recent history and Ctrl+Z geometry undo. New numerical controls and force-dry cell indexing have regression tests.

The synthetic lake-at-rest test (all inflow rates set to zero in an isolated copy) has maximum absolute surface displacement 8.89e-16 m over 12 s / 61 frames. This checks the initialization for this basin; it does not establish accuracy for all topographies or boundary conditions. See `tools/check_lake_rest.py`.

Mesh preview now uses an isolated official-solver run with final time equal to initial time and reads the binary frame's patch headers. The removed Desktop-specific environment-variable hook is no longer needed. The acceptance script verifies that preview preserves prepared input hashes and leaves the real run unstarted.

These are integration tests, not new physical validation. No claim is made that every interactive dialog or every physical configuration is validated. Existing completed results are not recalculated. Old projects use new physics only when a new run is prepared.
