# Current limitations

AVAC Desktop 1.0.1 is distributed for Windows 11 x64 and Ubuntu 24.04 x86_64.
The Ubuntu package is tested in WSL2 with WSLg; a graphical desktop is required.
macOS, ARM, older Linux distributions, remote execution and integrated
CLI/HPC/MPI workflows are not supported. Microsoft Store certification is
not provided.

Terrain must be north-up and square-cell, with no NoData in the computational
DEM. A CRS may be absent: coordinates/elevations are then assumed metres and
imported geometry must already align in the same XY plane. Online backgrounds
are disabled with a Console warning. Defined CRSs must still be projected or
local in metres. Automatic clipping, reprojection and resampling are
not provided. The exact raster reader has a 100-million-cell allocation guard;
it is not a tiled/out-of-core numerical reader. Multilayer vector containers
should be exported to a selected single layer before import.

Profile and gauge files support single-line and single-point features. Split
multipart features first and retain all shapefile sidecars. A known source CRS
is needed for transformation into a georeferenced project; unreferenced projects
read the existing XY coordinates directly.
Derived sampling caches may regenerate after a project is moved. Native solver
restart/resume and single-file project archives are not implemented.

Output uses uniform time intervals. Avalanche and wave durations must each be
divisible by that interval. The combined animation uses the WAVE duration;
avalanche frames beyond it remain available in the avalanche view. Display
overviews and combined maps do not change the numerical grids or add snow and
water quantities.

Extended GPU/high-DPI/codec coverage, independent clean-machine installation
acceptance and complete scientific benchmark equivalence remain outstanding.
Short successful runs are not proof of scientific accuracy. Deep Windows paths
and some Unicode/locale combinations can exceed native toolchain constraints.
Keep compiler/runtime paths short. Windows N requires the Media Feature Pack
for multimedia export.

The experimental Hergarten–Robl friction slope correction is not recommended
and defaults to off for new projects. The Kerswell analytical comparison remains
outstanding. Existing enabled configurations are retained for reproducibility,
with a warning; their preservation is not an endorsement of the formulation.

Volume-history/coupling-ledger panels, two-run comparison, integrated 3D views
and high-resolution print layouts are not implemented. Online background
providers require network access and may change availability or terms; there
is no offline-area download.

Read [DISCLAIMER.txt](../DISCLAIMER.txt) before relying on model outputs.
