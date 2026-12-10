"""Run an explicit, sequential CPU experiment schedule, with balanced repeats.

Each schedule entry names a prepared case, label, solver, threads, optional
max1d/environment and reference output. Keep numerical instrumentation off.
Round zero is a warm-up; subsequent rounds alternate forward/reverse order.
Existing successful runs may be resumed, but inputs/executables cannot change.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import statistics
import subprocess
import sys
import tarfile

ROOT = Path(__file__).resolve().parents[1]


def archive_outputs(measurement: Path, record: dict) -> None:
    """Losslessly archive owned timing outputs after all comparisons finish."""
    if record.get('scientific_archive'):
        archive=measurement.parent/record['scientific_archive']['path']
        if not archive.is_file() or hashlib.sha256(archive.read_bytes()).hexdigest()!=record['scientific_archive']['sha256']:
            raise ValueError('Recorded scientific output archive is missing or changed')
        return
    output=measurement.parent/'AVAC/_output'
    archive=measurement.parent/'scientific-output.tar.gz'
    with tarfile.open(archive,'x:gz',compresslevel=1) as target:
        for name in record['outputs']:
            if Path(name).name!=name:raise ValueError('Unexpected output path')
            target.add(output/name,arcname=name,recursive=False)
    with tarfile.open(archive,'r:gz') as source:
        for name,expected in record['outputs'].items():
            with source.extractfile(name) as stream:
                actual=hashlib.file_digest(stream,'sha256').hexdigest()
            if actual!=expected['sha256']:
                raise ValueError('Archive differs; original outputs retained')
    record['scientific_archive']=dict(path=archive.name,bytes=archive.stat().st_size,
        sha256=hashlib.sha256(archive.read_bytes()).hexdigest())
    measurement.write_text(json.dumps(record,indent=2)+'\n')
    for name in record['outputs']:
        (output/name).unlink()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, required=True)
    parser.add_argument('--schedule', type=Path, required=True)
    parser.add_argument('--name', required=True)
    parser.add_argument('--repeats', type=int, default=5)
    parser.add_argument('--archive-outputs',action='store_true',help='Verify and losslessly archive scientific timing outputs after comparison')
    args = parser.parse_args()
    if args.repeats < 5:
        parser.error('Release candidates require at least five repetitions')
    schedule = json.loads(args.schedule.read_text())
    workspace = args.workspace.resolve()
    results = []
    for round_number in range(args.repeats + 1):
        entries = schedule if round_number % 2 == 0 else list(reversed(schedule))
        for entry in entries:
            case, label = entry['case'], entry['label']
            name = f'{args.name}-{label}-r{round_number}'
            path = workspace / case / 'experiments' / name / 'measurement.json'
            solver = Path(entry['solver']).resolve(strict=True)
            expected_hash = hashlib.sha256(solver.read_bytes()).hexdigest()
            if not path.is_file():
                command = [sys.executable, str(ROOT/'tools/profile_avac.py'),
                    '--workspace', str(workspace), 'run', '--case', case,
                    '--name', name, '--solver', str(solver),
                    '--threads', str(entry['threads']), '--require-equal',
                    '--reference', entry['reference'], '--cache-state', 'warm']
                if entry.get('max1d'):
                    command += ['--max1d', str(entry['max1d'])]
                for variable in entry.get('environment', []):
                    command += ['--env', variable]
                with (workspace/f'{name}-{case}.log').open('wb') as log:
                    subprocess.run(command, cwd=ROOT, stdout=log,
                                   stderr=subprocess.STDOUT, check=True)
            record = json.loads(path.read_text())
            if (not record['success'] or record['audit'] or record['profiling']
                    or record['solver_sha256'] != expected_hash
                    or record['threads'] != entry['threads']
                    or record['max1d'] != entry.get('max1d')
                    or record['environment'] != entry.get('environment', [])
                    or not record['byte_identical_fixed_grid_outputs']):
                raise ValueError(f'Unusable performance experiment: {path}')
            if args.archive_outputs:
                archive_outputs(path,record)
            if round_number:
                results.append(dict(case=case, label=label, round=round_number,
                    wall=record['elapsed'], native=record['timing'],
                    peak_resident_bytes=record['peak_resident_bytes'],
                    process_cpu_seconds=record.get('process_cpu_seconds'),
                    measurement=str(path)))
            print(case, label, round_number, f"{record['elapsed']:.3f}s", flush=True)
            groups = {}
            for row in results:
                groups.setdefault((row['case'], row['label']), []).append(row['wall'])
            summary = [dict(case=key[0], label=key[1], repeats=len(values),
                median=statistics.median(values), minimum=min(values), maximum=max(values))
                for key, values in groups.items()]
            (workspace/f'benchmark-{args.name}.json').write_text(json.dumps(dict(
                schedule=schedule, results=results, summary=summary), indent=2)+'\n')


if __name__ == '__main__':
    main()
