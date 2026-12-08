# AVAC Desktop 1.0.1

This patch addresses installation-folder defaults, GeoClaw terrain imports,
and the recommended default for the experimental friction slope correction.

- Project Save As starts beside the imported terrain, or beside the current
  project. Exports remember the selected folder for that project. Neither uses
  the executable's working directory as its default.
- Saving inside the application or its managed solver runtime is rejected
  before copying files. Preparing an older project stored there offers Save As
  to relocate it. The original project remains available.
- Native GeoClaw ASCII terrain is accepted: regular XYZ (topotype 1),
  scalar/row grids (2/3), value-first and label-first headers, and GRASS grids.
  Sample-centre and cell-corner coordinates retain their different meanings;
  no half-cell shift or automatic resampling is introduced. Square cells are
  still required. Optional `.prj` files travel with portable projects.
- New projects disable the experimental Hergarten–Robl friction slope
  correction, following Ancey's recommendation. The Material panel and Console
  warn when it is enabled. Existing project choices are preserved; old projects
  without an explicit switch retain their historical enabled setting with a
  migration notice. Initial snow-depth slope adjustment and terrain curvature
  are separate controls and are unchanged.
- Windows and Ubuntu downloads are linked directly near the top of the README.

The solver executable remains in the versioned managed runtime. Generated
controls, inputs and outputs belong to the project's run directory; copying an
executable into every project is unnecessary.

Engine baselines remain **AVAC 4.5** (28809da) and **WAVE, 4 December 2026**
(10417fe), with Clawpack 5.14.0. This patch changes the fallback slope-switch
default, not its equations. The Kerswell analytical comparison is deferred;
these corrections do not establish validation of that experimental option.

Regression checks on Windows and Ubuntu 24.04 in WSL cover 17 tests, including
save-location recovery, movable GeoClaw projects, legacy parameter preservation,
map navigation and undo. A coupled native GeoClaw-terrain simulation completed
on both platforms; all three result views, profiles, gauges, playback, image
export and map/profile MP4 export passed the UI integration checks.
