# AVAC Desktop 0.2.0 preview 1

## Engine update

- AVAC 4.5, upstream commit `28809da54e94169260e6df7ce6c10fa39df565bc`.
- WAVE, upstream commit `10417fe9a3e9d147d082f954f7aa4fe564bcfb67` (4 December 2026; no numbered upstream tag), Saint-Venant build.
- Official Clawpack/GeoClaw 5.14.0 shared Fortran sources.
- Updated control-file adapters, shoreline inflow format and force-dry indexing. Density scaling is applied once.
- New slope/curvature friction switches and static friction increase control. AMR cadence now uses solver steps.

See [the comparison](ENGINE_UPGRADE.md) for retained Desktop adapters and changes from previous physics. Upstream SGN/PETSc/MPI and outer-boundary `bc` mode are not exposed in this release.

## Projects and interface

- New saves produce an openable `Name.avacproj` shortcut and one sibling `Name.files` folder containing project inputs, parameters and results. Move both together.
- Saved parameters and selected results restore through the shortcut; existing standalone manifests remain supported.
- File > Open recent retains ten projects. Ctrl+Z undoes up to twenty release-polygon/sketch-line edits in the current session.
- Font-independent map icons include the BRAIDS hand and pointer.
- Toolbar zoom holds the map centre, wheel zoom holds the pointer location, and hand/middle-button dragging follows the pointer. North arrow aligns with the navigation controls.
- Polygons, sketch lines and profiles preview the next segment while drawing.
- Initial mesh preview works with the upstream solver without advancing the prepared simulation.
- README includes an animation generated from the upgraded coupled solvers and reproduction scripts.
- Corrected pinned tutorial download handling for the verified GitHub LF/Windows CRLF difference.
- Packaging explicitly resolves GDAL and its DLL dependencies from the selected build environment.

## Verification

- Both native Windows engines compiled with GCC 13.2.0.
- Complete coupled runs: Voellmy on a uniform grid; Coulomb and cohesive Voellmy with two AMR levels.
- Lake-at-rest test: maximum surface displacement below 9e-16 m over 12 seconds with inflow disabled.
- Seven regression tests cover project save/reopen/relocation/resave, recent history, Ctrl+Z, zoom/drag/drawing previews, numeric controls and force-dry registration.
- Avalanche, WAVE and combined views; profiles, gauges, playback, map images, GeoTIFF/CSV and map/profile MP4 export exercised.

This remains an unsigned Windows 11 x64 preview. These checks do not replace independent physical validation or clean-machine acceptance. Existing completed results are preserved; prepare a new run to use the new physics.
