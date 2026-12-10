"""Compile and package both managed Linux x86_64 runtimes on Ubuntu 24.04."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile

from build_windows_solvers import ROOT, CLAWPACK, _consolidated_sources
sys.path.insert(0, str(ROOT))
from avac_desktop.core.runtime import runtime_manifest_sha256
from avac_desktop import __version__

TARGET = 'linux-x86_64'


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def record(root, path):
    return dict(path=path.relative_to(root).as_posix(), sha256=sha(path))


def compact_clawpack(destination):
    package = destination/'clawpack'
    package.mkdir(parents=True)
    shutil.copy2(CLAWPACK/'clawpack/__init__.py', package/'__init__.py')
    layout = dict(clawutil='clawutil/src/python/clawutil', riemann='riemann/riemann',
                  visclaw='visclaw/src/python/visclaw', pyclaw='pyclaw/src/pyclaw',
                  petclaw='pyclaw/src/petclaw', forestclaw='pyclaw/src/forestclaw',
                  classic='classic/src/python/classic', amrclaw='amrclaw/src/python/amrclaw',
                  geoclaw='geoclaw/src/python/geoclaw', dclaw='dclaw/src/python/dclaw')
    for name, relative in layout.items():
        origin = CLAWPACK/relative
        for path in origin.rglob('*'):
            if path.is_file() and '__pycache__' not in path.parts and (path.suffix == '.py' or path.name == 'log.config'):
                target = package/name/path.relative_to(origin)
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(path, target)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--version', default=__version__)
    args = parser.parse_args()
    if sys.platform != 'linux':
        raise SystemExit('Run this builder in Ubuntu, including WSL Ubuntu.')
    build = ROOT/'build/linux-native'
    build.mkdir(parents=True, exist_ok=True)
    compiler = subprocess.check_output(['gfortran', '--version'], text=True).splitlines()[0]
    for kind in ('AVAC', 'WAVE'):
        directory = ROOT/'native/src'/kind
        work = build/kind
        work.mkdir(exist_ok=True)
        executable = work/'xgeoclaw'
        sources, modules = _consolidated_sources(directory, real_world_topo=True)
        command = ['gfortran', '-O2', '-cpp', '-DREAL_WORLD_TOPO=1', '-fopenmp', '-ffree-line-length-none', '-fallow-argument-mismatch',
                   '-J'+str(work), '-I'+str(work), '-Wl,-rpath,$ORIGIN/../lib',
                   *(str(p) for p in [*modules, *sources]), '-o', str(executable)]
        with (work/'compile.log').open('w') as log:
            subprocess.run(command, cwd=work, stdout=log, stderr=subprocess.STDOUT, check=True)
        subprocess.run(['strip', '--strip-unneeded', str(executable)], check=True)
        resources = ROOT/'avac_desktop/resources'
        archive = resources/f'{kind.lower()}-desktop-{TARGET}-{args.version}.tar.gz'
        if archive.exists():
            raise SystemExit(f'Refusing to overwrite runtime: {archive}; use a new runtime version.')
        with tempfile.TemporaryDirectory(prefix='runtime-', dir=build) as temporary:
            root = Path(temporary)/TARGET
            for part in ('bin', 'lib', 'licenses', 'backend/'+kind):
                (root/part).mkdir(parents=True)
            solver = root/'bin/xgeoclaw'
            shutil.copy2(executable, solver)
            solver.chmod(0o755)
            libraries = []
            ldd = subprocess.check_output(['ldd', str(executable)], text=True)
            for line in ldd.splitlines():
                match = re.match(r'\s*(lib(?:gfortran|gomp|quadmath|gcc_s)[^ ]*)\s+=>\s+(\S+)', line)
                if match:
                    target = root/'lib'/match[1]
                    # Use the redistributable conda GCC runtimes whose exact
                    # recipes, notices and sources accompany the installer.
                    library = Path(sys.prefix)/'lib'/match[1]
                    if not library.is_file():
                        raise RuntimeError(f'Missing conda runtime library: {library}')
                    shutil.copy2(library.resolve(), target)
                    libraries.append(record(root, target))
            if not libraries or 'not found' in ldd:
                raise RuntimeError('Unresolved native dependencies: '+ldd)
            for metadata in (Path(sys.prefix)/'conda-meta').glob('*.json'):
                package = json.loads(metadata.read_text())
                if package['name'] not in ('libgcc', 'libgfortran5', 'libgomp'):
                    continue
                notices = Path(package['extracted_package_dir'])/'info/licenses'
                for notice in notices.rglob('*'):
                    if notice.is_file():
                        target = root/'licenses'/package['name']/notice.relative_to(notices)
                        target.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(notice, target)
            shutil.copy2(CLAWPACK/'LICENSE', root/'licenses/Clawpack-LICENSE')
            for path in directory.glob('*.py'):
                shutil.copy2(path, root/'backend'/kind/path.name)
            compact_clawpack(root/'clawpack')
            manifest = dict(format=1, runtime_version=args.version, platform=TARGET, architecture='x86_64',
                solver=record(root, solver), native_libraries=libraries,
                licenses=[record(root, p) for p in sorted((root/'licenses').rglob('*')) if p.is_file()],
                backend=[record(root, p) for p in sorted((root/'backend').rglob('*.py'))],
                clawpack=dict(version='5.14.0', root='clawpack',
                    source_sha256=sha(root/'clawpack/clawpack/__init__.py'),
                    files=[record(root, p) for p in sorted((root/'clawpack').rglob('*')) if p.is_file()]))
            (root/'runtime-manifest.json').write_text(json.dumps(manifest, indent=2)+'\n')
            with tarfile.open(archive, 'w:gz') as bundle:
                bundle.add(root, arcname=TARGET)
            descriptor = dict(kind=kind, platform=TARGET, runtime_version=args.version, archive=archive.name,
                 runtime_manifest_sha256=runtime_manifest_sha256(manifest), build_toolchain=compiler,
                 source_repository='https://github.com/cgotelli/AVAC-Desktop',
                 engines=json.loads((resources/'engines.json').read_text()))
            (resources/f'{kind.lower()}-runtime-{TARGET}.json').write_text(json.dumps(descriptor, indent=2)+'\n')
        print(kind, 'compiled and packaged:', archive, flush=True)


if __name__ == '__main__':
    main()
