# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_submodules
from pathlib import Path
from PySide6.QtCore import QLibraryInfo
import sys
import json
import runpy
import os
import subprocess

# Resolve GDAL and its transitive DLLs from this Python environment even when
# the builder is invoked with -Python rather than through conda activation.
is_windows = sys.platform == 'win32'
if is_windows:
    conda_bin = Path(sys.prefix)/'Library/bin'
    os.environ['PATH'] = str(conda_bin) + os.pathsep + os.environ.get('PATH', '')
    gdal_dll = conda_bin/'gdal.dll'
    if not gdal_dll.is_file():
        raise RuntimeError('Build with the documented conda GDAL environment.')
    gis_binaries = [(str(gdal_dll), '.')]
    data_prefix = Path(sys.prefix)/'Library/share'
    data_destination = 'Library/share'
else:
    # Conda's transitive ELF dependencies are not all in the host ldconfig
    # cache (for example libnsl.so.3). Ship their complete shared-library set.
    gis_binaries = [(str(path), '.') for path in (Path(sys.prefix)/'lib').glob('*.so*') if path.is_file()]
    data_prefix = Path(sys.prefix)/'share'
    data_destination = 'share'

hiddenimports = []
hiddenimports += collect_submodules('osgeo')
translations = [(str(Path(QLibraryInfo.path(QLibraryInfo.TranslationsPath))/f'qtbase_{code}.qm'),
                 'avac_desktop/resources/translations') for code in ('fr', 'es', 'it', 'de')]
runtime_data = []
tutorial = runpy.run_path(str(Path(SPECPATH)/'tools/fetch_tutorial.py'))
tutorial_data = [(str(path), 'tutorial') for path in tutorial['verify_tutorial'](Path(SPECPATH)/'tutorial')]
for kind in ('avac','wave'):
    descriptor = Path('avac_desktop/resources')/(f'{kind}-runtime.json' if is_windows else f'{kind}-runtime-linux-x86_64.json')
    identity = json.loads(descriptor.read_text(encoding='utf-8'))
    runtime_data.extend([(str(descriptor),'avac_desktop/resources'),
                         (str(descriptor.parent/identity['archive']),'avac_desktop/resources')])


a = Analysis(
    ['desktop_launcher.py'],
    pathex=['.'],
    binaries=gis_binaries,
    datas=[('avac_desktop/resources/AVAC_configuration100.yaml', 'avac_desktop/resources'),
           ('avac_desktop/resources/engines.json', 'avac_desktop/resources'),
           ('avac_desktop/resources/AVAC_app_icon.png', 'avac_desktop/resources'),
           ('avac_desktop/resources/spin-*.svg', 'avac_desktop/resources'),
           ('avac_desktop/resources/translations/*.json', 'avac_desktop/resources/translations'),
           ('avac_desktop/resources/legal/*.txt', 'avac_desktop/resources/legal'),
           (str(data_prefix/'proj'), data_destination+'/proj'),
           (str(data_prefix/'gdal'), data_destination+'/gdal'), ('LICENSE', '.'),
           ('DISCLAIMER.txt', '.'), ('THIRD_PARTY_NOTICES.md', '.')]+runtime_data+tutorial_data+translations,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={'matplotlib': {'backends': ['Agg']}},
    runtime_hooks=[],
    excludes=['PySide6.QtWebEngine', 'PySide6.QtQml', 'PySide6.QtQuick', 'PySide6.QtQuickWidgets',
              'PySide6.QtPdf', 'PySide6.QtPdfWidgets', 'PySide6.QtTest', 'tkinter', 'qgis'],
    noarchive=False,
    optimize=0,
)
# PyInstaller's broad Qt plugin collection includes optional PDF/virtual-keyboard
# engines that this Widgets application never loads. Keep the deployed surface
# limited to the application's actual components and matching Qt version.
unused_qt = ('qt6qml', 'qt6quick', 'qt6pdf', 'qt6virtualkeyboard', 'qt6test', 'qtvirtualkeyboardplugin', 'qpdf.')
a.binaries = [entry for entry in a.binaries if not Path(entry[0]).name.lower().startswith(unused_qt)]
if not is_windows:
    # Host desktop libraries belong to Ubuntu, with security updates and
    # notices managed by apt. Declare dependencies instead of redistributing
    # arbitrary libraries from the build machine inside the frozen program.
    system_dependencies = set()
    retained = []
    for entry in a.binaries:
        origin = str(entry[1])
        if origin.startswith(('/lib/', '/usr/lib/')):
            matches = []
            for candidate in dict.fromkeys((origin, str(Path(origin).resolve()))):
                result = subprocess.run(['dpkg-query', '-S', candidate], capture_output=True, text=True)
                if result.returncode == 0:
                    matches = result.stdout.strip().splitlines()
                    break
            if not matches:
                raise RuntimeError('Unowned system library: '+origin)
            owner = matches[0].split(': ', 1)[0]
            version = subprocess.check_output(['dpkg-query', '-W', '-f=${Version}', owner], text=True).strip()
            system_dependencies.add(owner.split(':')[0]+' (>= '+version+')')
        else:
            retained.append(entry)
    a.binaries = retained
    dependency_file = Path(SPECPATH)/'build/linux-system-dependencies.json'
    dependency_file.parent.mkdir(parents=True, exist_ok=True)
    dependency_file.write_text(json.dumps(sorted(system_dependencies), indent=2)+'\n')
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='AVACDesktop',
    icon='packaging/windows/assets/AVACDesktop.ico',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='AVACDesktop',
)
