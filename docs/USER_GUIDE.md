# Using AVAC Desktop

The application has two main modes: **Model & Run** for preparing a simulation,
and **Analyze** for exploring its results. **Edit > Settings** changes defaults
for future projects and switches between light and dark appearance. Each saved
project retains its own configuration.

**Edit > Settings > Language** selects English, French, Spanish, Italian or
German. English is the initial default. Select **Save** and restart the app to
apply a new language. **Decimal separator** independently selects a point or
comma and applies immediately after Save. Both choices are remembered for
future sessions and do not depend on the Windows regional settings.
Numeric input does not use thousands separators. Scientific YAML, solver
inputs, project files and CSV exports retain their existing machine-readable
formats. Native solver output and detailed backend diagnostics retain their
original English text.

The offline installer also offers all five languages. Its explicit language
choice initializes a first installation; upgrading preserves an existing app
language preference. The license information and scientific-use notice appear
in the chosen language, followed by the complete official English AGPL text.
The translated information is a summary, not a replacement license. These
notices are also available from **Help > License and scientific-use notice**.

## Tutorial

Choose **Help > Load tutorial** to load the included Alpine terrain and snow
release polygons. This works offline in the Windows installation. Review the
parameters, then save the project in a writable folder of your own before
preparing and running. Save copies the tutorial inputs into your project;
edits and results stay there. You can load the tutorial again for a fresh case.
For source checkouts, run `python tools/fetch_tutorial.py` once first.

## Prepare and run

1. Import a terrain DEM in **Terrain & release**. It must be north-up and have
   square cells. A projected metre CRS is supported, and a DEM without a CRS
   is treated as local XY coordinates with coordinates/elevations assumed to
   be metres. The Console warns and backgrounds are disabled in that case.
   Fill/remove NoData before computation. Desktop does not automatically
   reproject or resample the terrain.
2. Import release polygons from GeoJSON, a single-layer GeoPackage or a complete
   shapefile, or draw releases on the map. Importing preserves the original
   source. Edited geometry is saved separately in the project.
3. Set release conditions, material/rheology, numerics, duration and output
   interval. Complete native YAML configurations can also be imported/exported
   through **File**.
4. Save an `.avacproj` shortcut beside its new `.files` data folder. **Prepare** offers Save As
   if the project has not yet been saved.
5. Choose **Prepare**, then **Run**. The console reports progress and errors;
   **Stop** requests cancellation. A source checkout requires the native
   runtimes to have been built first, as explained in [building](BUILDING.md).

Click to add drawing vertices, then double-click, press Enter or use the finish
control. Escape cancels an unfinished shape. Select the pencil to move vertices
or the bin to delete the selected feature. Ctrl+Z undoes the last release or
sketch geometry edit (up to 20 edits per open project). Sketch lines are annotations, not
solver boundaries or analysis profiles. Use scroll to zoom, drag to pan and
Fit domain to return to the terrain.

**Extensions > Activate Impulse Wave** adds lake/wave setup to the same project.
The coupled workflow runs AVAC first, then prepares and runs WAVE. A completed
avalanche with exactly matching inputs/configuration can be reused. Otherwise,
it is recalculated. Avalanche and wave durations are independent and must each
be divisible by the selected uniform output interval. WAVE uses its own timeline;
the combined animation spans that timeline.

GeoTIFF, ESRI/GRASS ASCII, and native GeoClaw ASCII terrain are supported.
GeoClaw types 1 (regular XYZ), 2 (one elevation per line) and 3 (rows of
elevations) may use value-first or label-first headers. `xlower`/`ylower` and
`xllcenter`/`yllcenter` are sample centres; `xllcorner`/`yllcorner` are cell
edges. Their positions are preserved on import. A `.prj` sidecar supplies the
CRS when present; otherwise the grid remains in local metres. Rectangular cells
and incomplete/irregular XYZ grids must be explicitly resampled before import.

**Material > Friction slope correction (experimental)** is disabled in new
projects, following Ancey's recommendation concerning the Hergarten–Robl
correction. When enabled, a warning appears in Material and the Console.
Existing project choices remain unchanged; older projects that omitted the
switch retain the historical enabled value and display a migration notice.
Review it before a new run: disabling it can change results and require
recalibration. **Adjust initial snow depth by slope** affects release thickness
and is a different setting. The curvature correction is also separate.

## Save and reopen

New projects use **Automatic CPU threads** in Run. Desktop selects a bounded
thread count from the computational grid and available processors. Large
uniform AVAC grids can be divided into smaller work patches at the same cell
size when cell coordinates remain exactly representable during repartitioning.
Decimal spacings such as 0.2 m retain their original patches to avoid changed
rounding in terrain and initial-depth interpolation. Adaptive refinement and
WAVE keep their established patch settings.
Automatic selection requires no calibration simulation.

Enter a positive thread count to choose it manually. Existing saved projects
retain their manual count. Switching between Automatic and manual selection
requires preparing a new run; changing one manual count to another does not
change its prepared numerical inputs. The run marker records the selected
policy, resolved thread count, patch cap, OpenMP environment and executable
hash. More threads do not necessarily finish a small simulation sooner.

Save As starts in the terrain's data folder for a new project, or beside the
current project when it already has a location. Export dialogs remember the
last chosen export folder for that project. The application installation folder
is never a default save location. Projects cannot be saved inside the application
or managed runtime; preparing an older project there opens Save As so it can be
copied to a suitable location before running.

The solver executable belongs to the managed runtime, not to the project.
Desktop launches that versioned solver with the project's run directory as its
working directory. Input controls and simulation outputs stay in that run.

A new save creates `Name.avacproj` and `Name.files` beside it. The shortcut
opens the manifest inside the data folder, restoring saved parameters and
selected results. The data folder contains copied inputs, shapefile sidecars,
configuration snapshots, run folders and sampling files. Double-click the
shortcut after installing the application, or use **File > Open project**.
Parameter/geometry edits still need Save. Existing standalone manifests save
in place.

**File > Open recent** lists the ten most recently opened or saved projects,
newest first, and remembers them between sessions. Hover over an entry to see
its complete path. **Clear list** removes the history without deleting projects.
If a project has moved or been deleted, selecting its old entry removes that
entry and reports the missing path in the Console. Use **Open project** to find
it in its new location. Opening a recent project uses the usual unsaved-changes
prompt and cannot replace a project while a task or simulation is active.

Move or back up the shortcut and its `.files` folder together. Moving only
the shortcut does not move its data. Save As to another folder copies project-owned inputs and results. Older
projects that still refer to external inputs need one Save while those inputs
remain available. See [project format](PROJECT_FORMAT.md) for details.

**Layers > Initial mesh** is available only in Preparation & Run and is off
by default. Enable it and select **Prepare** (or enable it after preparation).
The application asks the native AVAC solver to initialize its grids in a
temporary directory, stops before any time steps, and displays the actual
patches. Check that the finer patches cover the snow releases. Each level has
a different colour. The map shows only mesh lines, without a mesh annotation.
With one AMR level selected, the mesh is uniform. Under Numerics, choose the
smallest cell size, the number of AVAC AMR levels and the update interval in
solver steps (default: 3). New projects start with one level (a uniform
mesh); choose more levels to enable AMR. Older saved defaults also start at one
level unless you explicitly save another level in Settings. Existing project
and imported configuration levels are retained. Adjacent levels always have a 1:2 ratio; WAVE
uses a uniform mesh at the smallest requested size. Mesh spacing need not be an
exact multiple of DEM resolution; whole base cells are fitted inside the DEM,
cropping less than one base cell of total border width per axis.

AVAC 4.5 uses upstream refinement criteria. The former Desktop-specific
initial release-refinement rule and seconds-based scheduler are no longer
used. Inspect the actual mesh before running; changing physics and AMR logic
can change results from earlier versions. Old mesh configurations are migrated
to preserve their previous finest cell size. Completed results keep their
recorded grids. WAVE always uses one uniform level.

Mesh lines appear only when cells are large enough on screen. Zooming out hides
both cell lines and patch boundaries. Drawing is clipped and bounded. The initial geometry is
cached at `runs/<run>/AVAC/initial_mesh.txt`. Changing scientific inputs hides
the stale snapshot until preparation is repeated. The inspection is optional,
does not start or complete a simulation, and never writes to its result folder.
Analyze has no mesh overlay or mesh reads during frame loading or playback.

## Analyze

Select the result variable and frame/time. The map palette, opacity, limits and
zero transparency affect display only. The lower-left layer list controls map
visibility, including profiles and gauges. Online backgrounds require internet
access and a geographic CRS and carry provider attribution; numerical terrain
stays unchanged. Without a CRS, releases, lakes, profiles and gauges are read in
their existing XY coordinates without transformation. Ensure they align with
the DEM. Unreferenced saved inputs and exported results retain an absent CRS.

Create/import profile lines and point gauges from their analysis panels.
Geometry is stored in shapefiles; keep all sidecars together. A `.prj` is not
required for an unreferenced project. Profiles sample a
line through the current result. Gauges show time-dependent results at a point;
a maximum-over-time product does not provide a gauge time series. Sampling
geometry persists and can be reused with another valid result variable.

The application supports raster, CSV, geometry and figure exports. Map and
profile animations can be exported to MP4 using available Windows multimedia
components. There is no gauge MP4 export. Combined views distinguish snow from
water rather than summing their physical values.

Read [limitations](LIMITATIONS.md) and the [scientific-use notice](../DISCLAIMER.txt)
when interpreting results.

## Uninstall

Automatic updates keep preferences and reusable caches. A normal uninstall
removes the complete application folder, including additional files inside it,
plus Desktop caches, drafts and saved preferences. Projects in other folders
remain available. Keep your projects in dedicated folders outside the installed
application. Close AVAC Desktop before uninstalling; if a file is locked,
cleanup reports failure and preserves the uninstaller for a retry.
