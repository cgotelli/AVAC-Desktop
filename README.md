# AVAC Desktop

**Download AVAC Desktop 1.0.2:**
[Windows installer (.exe)](https://github.com/cgotelli/AVAC-Desktop/releases/download/v1.0.2/AVACDesktop-1.0.2-Setup-x64.exe) ·
[Ubuntu 24.04 installer (.deb)](https://github.com/cgotelli/AVAC-Desktop/releases/download/v1.0.2/AVACDesktop-1.0.2-Ubuntu-24.04-amd64.deb) ·
[Release notes and checksums](https://github.com/cgotelli/AVAC-Desktop/releases/tag/v1.0.2)

AVAC Desktop is a free, open-source application for preparing, running and
exploring avalanche and avalanche-generated lake-wave simulations. Its native
Windows and Ubuntu interface brings terrain, release areas, model parameters and results
into a single project.

The application runs independently of QGIS. For the QGIS plugin, see
[AVAC-QGIS](https://github.com/cgotelli/AVAC-QGIS), from which the shared
scientific services and solver sources originated.

## Engines in Desktop 1.0.2

- **AVAC 4.5**, Christophe Ancey's [4 December 2026 source](https://github.com/cancey/avac/tree/28809da54e94169260e6df7ce6c10fa39df565bc).
- **WAVE, 4 December 2026**, [commit 10417fe](https://github.com/cancey/WAVE/tree/10417fe9a3e9d147d082f954f7aa4fe564bcfb67), using Saint-Venant equations. Upstream provides no numbered WAVE tag.
- Clawpack/GeoClaw 5.14.0. Desktop retains its project/control-file adapters; see [engine comparison and compatibility](docs/ENGINE_UPGRADE.md).

New projects leave the experimental Hergarten–Robl friction slope correction
disabled, following Ancey's recommendation. Existing project settings are
preserved and flagged when enabled. See [the user guide](docs/USER_GUIDE.md).

The optional upstream SGN/PETSc/MPI solver and outer-boundary `bc` workflow are not exposed in Desktop.

## Avalanche-generated lake wave

![Calculated avalanche entering a lake and generating a wave](docs/media/avalanche-tsunami.gif)

Orange shows the avalanche on land; blue/red shows lake surface displacement.
This is a synthetic numerical demonstration from the new solvers, not a measured or calibrated hazard scenario. Reproduce it with `python tools/acceptance_synthetic.py --output ../acceptance-current`, then `python tools/check_results_animation.py --result ../acceptance-current/result.json`.
The existing Alpine terrain tutorial remains available from Help.

## What it does

- Import GeoTIFF, native GeoClaw ASCII terrain (types 1–3), and release polygons, or draw and edit releases.
- Configure avalanche rheology, numerical settings and simulation output.
- Run the native AVAC solver and optionally its coupled WAVE solver.
- Select CPU threads automatically for new projects, or retain a manual count. See the [CPU measurements and numerical checks](docs/performance/CPU_OPTIMIZATION_RESULTS.md).
- View results on a map, step through time, and sample profiles and gauges.
- Inspect the actual initial AVAC mesh before running. Cell lines appear as you zoom in.
- Export result rasters, figures, sample data and map/profile videos.
- Open recent projects from File > Open recent; undo release-polygon and sketch-line edits with Ctrl+Z.
- Save a project shortcut (`Name.avacproj`) beside one data folder (`Name.files`). Move both together.
- Keep inputs, configuration, sampling geometry and results together in a
  project folder. Completed results reopen automatically with the project.
- Use light or dark appearance, hillshade and optional online map backgrounds.
- Choose English, French, Spanish, Italian or German and a decimal point or
  comma in Settings; both choices are remembered.
- Set the smallest mesh size, AVAC AMR levels and refinement update interval.
  WAVE uses a uniform mesh at the smallest size.

Version **1.0.2** is available for **Windows 11 x64** and **Ubuntu 24.04 x86_64**,
including Ubuntu in WSL2 with WSLg. Scientific results need independent
validation. Read [limitations](docs/LIMITATIONS.md) and the
[scientific-use and warranty notice](DISCLAIMER.txt) before using model output.

## Windows installer

Download the setup EXE and its SHA-256 checksum from
[the stable 1.0.2 release](https://github.com/cgotelli/AVAC-Desktop/releases/tag/v1.0.2).
The offline installer includes Python, GIS/UI libraries and both native solvers.
It is unsigned; Windows may show an unknown-publisher notice.

## Ubuntu installer

Download `AVACDesktop-1.0.2-Ubuntu-24.04-amd64.deb` and its checksum from
[the same release](https://github.com/cgotelli/AVAC-Desktop/releases/tag/v1.0.2), then run:

```bash
sudo apt install ./AVACDesktop-1.0.2-Ubuntu-24.04-amd64.deb
avac-desktop
```

The package includes Python, GIS/UI libraries, tutorials and both native solvers.
It adds an application-menu entry and `.avacproj` file association. Ubuntu 24.04
in WSL2 uses WSLg for the window. Both installers include matching source and
dependency notices. See the [1.0.2 release notes](docs/RELEASE_NOTES_1.0.2.md).

DEMs without a CRS are supported as local XY grids with metres assumed. The
Console reports a warning and turns off online backgrounds for those grids.
Imported geometries must already use the same coordinates; no CRS is invented
and no reprojection is performed in an unreferenced project.

## Run from source

Install [Miniforge](https://github.com/conda-forge/miniforge) or
[micromamba](https://mamba.readthedocs.io/en/latest/installation/micromamba-installation.html),
then use a Windows PowerShell terminal with conda/micromamba initialized:

```powershell
git clone https://github.com/cgotelli/AVAC-Desktop.git
cd AVAC-Desktop
micromamba create -f packaging/windows/environment.yml
micromamba activate avac-desktop
python -m pip install -e . --no-deps
python -m avac_desktop
```

With conda, replace the creation/activation commands with
`conda env create -f packaging/windows/environment.yml` and
`conda activate avac-desktop`. GDAL and PROJ come from conda-forge; do not try
to build GDAL with pip on Windows. Keep the environment activated when running
the application.

On Ubuntu, use `packaging/ubuntu/environment.yml` instead, and follow the
Ubuntu native build steps in [building](docs/BUILDING.md).

The interface can open before native solvers are built. **Prepare** and **Run**
require the AVAC/WAVE runtime archives: follow [building](docs/BUILDING.md) to
compile and package the included native source. These archives and installers
are build outputs, not tracked repository files. Setup binaries are distributed
through GitHub Releases separately from the source tree.

Both installers include the terrain and release tutorial for offline use:
choose **Help > Load tutorial**, then save a project in your own folder.
For a source checkout, fetch the same pinned inputs separately:

```powershell
python tools/fetch_tutorial.py
python -m avac_desktop --tutorial
```

The downloader retrieves the pinned terrain and release inputs from AVAC-QGIS
and verifies their SHA-256 hashes. You can also import your own data. See the
[user guide](docs/USER_GUIDE.md).

## Source layout

| Location | Purpose |
| --- | --- |
| `avac_desktop/` | PySide6 interface, maps, execution, projects and analysis |
| `avac_desktop/core/` | GUI-independent configuration, preparation and result services |
| `avac_desktop/resources/` | Icons, control artwork, defaults and runtime descriptors |
| `native/src/AVAC/` | Avalanche solver and native run-control writer |
| `native/src/WAVE/` | Impulse-wave solver and native run-control writer |
| `native/clawpack-v5.14.0/` | Required Clawpack numerical/Python source subset and licenses |
| `packaging/windows/` | Dependency environment, application assets and installer recipe |
| `packaging/ubuntu/` | Ubuntu environment, application/MIME integration and package recipe |
| `tools/` | Native runtime, application distribution and tutorial build helpers |
| `docs/` | Usage, architecture, project format and build documentation |

Start with [architecture](docs/ARCHITECTURE.md) to understand the code and
[contributing](CONTRIBUTING.md) to modify it. The repository is a fresh source
snapshot. Regression tests are in `tests/`; reproducible integration checks are
in `tools/acceptance_synthetic.py` and `tools/smoke_ui.py`. Generated results and
build artifacts are excluded.

## License

Project-owned code is licensed under **AGPL-3.0-or-later**; see [LICENSE](LICENSE).
Third-party components retain their own licenses and attribution in
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). AVAC Desktop is provided
without warranty to the extent permitted by applicable law. The
[scientific-use notice](DISCLAIMER.txt) explains modelling uncertainty and
the warranty/liability provisions; it does not restrict free-software rights.
