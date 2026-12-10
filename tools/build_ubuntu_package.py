"""Package the frozen desktop and offline source as an Ubuntu 24.04 .deb."""
from pathlib import Path
import json
import os
import shutil
import subprocess
import sys
import tempfile

from desktop_distribution import ROOT, STAGE, sha, write_json

sys.path.insert(0,str(ROOT))
from avac_desktop import __version__ as VERSION


def main():
    if sys.platform != 'linux' or os.uname().machine != 'x86_64':
        raise SystemExit('Build on Ubuntu 24.04 x86_64.')
    bundle = ROOT/'dist/AVACDesktop'
    dependency_file = ROOT/'build/linux-system-dependencies.json'
    for required in (bundle/'AVACDesktop', STAGE/'Licenses/COMPONENTS.json',
                     STAGE/'Source/third-party/SOURCES.json', STAGE/'Source/avac-desktop-source.zip', dependency_file):
        if not required.is_file():
            raise SystemExit(f'Missing release input: {required}')
    output = ROOT/f'dist/AVACDesktop-{VERSION}-Ubuntu-24.04-amd64.deb'
    with tempfile.TemporaryDirectory(prefix='ubuntu-package-', dir=ROOT/'build') as temporary:
        package = Path(temporary)
        payload = package/'opt/avac-desktop'
        shutil.copytree(bundle, payload, symlinks=True)
        for name in ('Licenses', 'Source'):
            shutil.copytree(STAGE/name, payload/name)
        for name in ('LICENSE', 'DISCLAIMER.txt', 'THIRD_PARTY_NOTICES.md'):
            shutil.copy2(ROOT/name, payload/name)
        shutil.copy2(ROOT/'packaging/ubuntu/INSTALL.txt', payload/'INSTALL.txt')
        shutil.copy2(dependency_file, payload/'SYSTEM_DEPENDENCIES.json')
        records = [dict(path=p.relative_to(payload).as_posix(), bytes=p.stat().st_size, sha256=sha(p))
                   for p in sorted(payload.rglob('*')) if p.is_file()]
        # Split conda packages often share a large upstream source archive.
        # Debian's tar payload preserves hard links, avoiding repeated copies.
        seen = {}
        for record in records:
            path = payload/record['path']
            if path.is_symlink() or record['bytes'] < 1024*1024:
                continue
            digest = record['sha256']
            if digest in seen:
                path.unlink()
                os.link(seen[digest], path)
            else:
                seen[digest] = path
        write_json(payload/'INSTALLATION_FILES.json', dict(format=1, version=VERSION, files=records))
        links = {
            'usr/share/applications/avac-desktop.desktop': ROOT/'packaging/ubuntu/avac-desktop.desktop',
            'usr/share/mime/packages/avac-project.xml': ROOT/'packaging/ubuntu/avac-project.xml',
            'usr/share/icons/hicolor/256x256/apps/avac-desktop.png': ROOT/'avac_desktop/resources/AVAC_app_icon.png',
        }
        for relative, source in links.items():
            target = package/relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
        launcher = package/'usr/bin/avac-desktop'
        launcher.parent.mkdir(parents=True, exist_ok=True)
        launcher.write_text('#!/bin/sh\nexec /opt/avac-desktop/AVACDesktop "$@"\n')
        launcher.chmod(0o755)
        control = package/'DEBIAN'
        control.mkdir()
        size = sum(p.stat().st_size for p in package.rglob('*') if p.is_file())//1024
        dependencies = ['libc6 (>= 2.39)', 'libgl1', 'libegl1', 'libwayland-client0',
                        'libwayland-cursor0', 'libwayland-egl1', 'shared-mime-info']
        dependencies.extend(json.loads(dependency_file.read_text()))
        (control/'control').write_text(
            f'Package: avac-desktop\nVersion: {VERSION}\nArchitecture: amd64\n'
            'Maintainer: AVAC Desktop contributors <noreply@github.com>\n'
            'Section: science\nPriority: optional\n'
            f'Installed-Size: {size}\n'
            'Depends: '+', '.join(sorted(set(dependencies)))+'\n'
            'Recommends: desktop-file-utils\n'
            'Homepage: https://github.com/cgotelli/AVAC-Desktop\n'
            'Description: Avalanche and impulse-wave simulation desktop\n'
            ' Includes native AVAC/WAVE solvers, GIS and visualization libraries,\n'
            ' tutorials, license notices and matching source archives.\n')
        for name in ('postinst', 'postrm'):
            script = control/name
            script.write_text('#!/bin/sh\nset -e\n'
                'if command -v update-desktop-database >/dev/null 2>&1; then update-desktop-database -q; fi\n'
                'if command -v update-mime-database >/dev/null 2>&1; then update-mime-database /usr/share/mime; fi\n'
                'if command -v gtk-update-icon-cache >/dev/null 2>&1; then gtk-update-icon-cache -q -t -f /usr/share/icons/hicolor || true; fi\n'
                'exit 0\n')
            script.chmod(0o755)
        subprocess.run(['dpkg-deb', '--root-owner-group', '--threads-max=2', '-Zxz', '-z6', '--build', str(package), str(output)], check=True)
    digest = sha(output)
    output.with_suffix('.deb.sha256').write_text(digest+'  '+output.name+'\n')
    print(json.dumps(dict(package=str(output), bytes=output.stat().st_size, sha256=digest)), flush=True)


if __name__ == '__main__':
    main()
