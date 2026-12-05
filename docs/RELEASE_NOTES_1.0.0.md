# AVAC Desktop 1.0.0

Stable Windows 11 x64 and Ubuntu 24.04 x86_64 packages, including native
AVAC and WAVE solvers, offline tutorials, dependency notices and matching source.

## Scientific engines

- AVAC 4.5, upstream commit `28809da54e94169260e6df7ce6c10fa39df565bc`.
- WAVE Saint-Venant, upstream 4 December 2026 commit
  `10417fe9a3e9d147d082f954f7aa4fe564bcfb67` (no numbered upstream WAVE tag).
- Clawpack/GeoClaw 5.14.0. See [engine comparison](ENGINE_UPGRADE.md).

## Desktop and installation

- Project shortcuts open the saved parameters and completed results from their
  matching `.files` folder. Move both together.
- Recent projects, Ctrl+Z for geometry edits, live drawing, corrected map zoom
  and hand navigation, separate profiles, gauges and map/profile video export.
- Ubuntu package includes a native window frame, application-menu entry and
  `.avacproj` association. Native solvers use Linux executables and libraries.
- Windows installer upgrades the existing per-user installation while retaining
  projects and preferences. Stable releases keep the earlier installer identity
  for upgrade compatibility.

## Verification

Seven regression tests cover project portability, restored parameters, recent
projects, geometry undo, force-dry alignment and map navigation on both systems.
Ubuntu 24.04.4 in WSL2 also completes the coupled synthetic avalanche–wave run,
initial-mesh inspection and all three result modes with profiles, gauges,
playback, image export and map/profile MP4 export. The 12-second lake-at-rest
check produces a maximum displacement of about `8.9e-16 m`.

Short numerical tests establish software operation, not physical calibration
or complete scientific validation. The SGN/PETSc/MPI workflow is not included.
