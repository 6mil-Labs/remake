#!/usr/bin/env python3
"""Build a revision-stamped, checked production bundle without editing sources."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import tempfile


PAYLOAD = ('remake-jlcpcb.zip', 'remake-schematic.pdf', 'remake-left.png',
           'remake-right.png', 'remake-left.step', 'remake-right.step',
           'remake-model-coverage.json', 'case-v1.0-left.step', 'case-v1.0-right.step')
LAYERS = 'F.Cu,B.Cu,F.Mask,B.Mask,F.SilkS,B.SilkS,Edge.Cuts,F.Paste,B.Paste'


def describe_revision(root: Path, require_clean=False) -> str:
    if require_clean and subprocess.check_output(
            ['git', 'status', '--porcelain'], cwd=root, text=True).strip():
        raise ValueError('Release builds require a clean working tree')
    description = subprocess.check_output(
        ['git', 'describe', '--tags', '--dirty'], cwd=root, text=True).strip()
    return description.removeprefix('v')


def stage_project(root: Path, stage: Path, revision: str) -> None:
    """Copy the native project and its local libraries/models, then stamp the copy."""
    hw = stage / 'hw'
    hw.mkdir(parents=True)
    for name in ['remake.kicad_pro', 'remake.kicad_pcb', 'remake.kicad_sch',
                 'fp-lib-table', 'sym-lib-table']:
        shutil.copy2(root / 'hw' / name, hw / name)
    shutil.copytree(root / 'hw/lib', hw / 'lib')
    shutil.copytree(root / 'cad/components', stage / 'cad/components')
    project_path = hw / 'remake.kicad_pro'
    project = json.loads(project_path.read_text())
    project['text_variables']['REVISION'] = revision
    project_path.write_text(json.dumps(project, indent=2) + '\n')
    board_path = hw / 'remake.kicad_pcb'
    board, count = re.subn(r'\(property "REVISION" "(?:\\.|[^"\\])*"\)',
                           lambda _: f'(property "REVISION" {json.dumps(revision)})',
                           board_path.read_text())
    if count != 1:
        raise ValueError('Expected exactly one PCB REVISION property')
    board_path.write_text(board)


def check_project(stage: Path, reports: Path) -> None:
    """Export processes must reload precisely the filled copper that passed DRC."""
    reports.mkdir(parents=True, exist_ok=True)
    subprocess.run(['kicad-cli', 'sch', 'erc', '--exit-code-violations',
                    '--output', str(reports / 'release-erc.rpt'),
                    str(stage / 'hw/remake.kicad_sch')], check=True)
    subprocess.run(['kicad-cli', 'pcb', 'drc', '--refill-zones', '--save-board',
                    '--schematic-parity', '--exit-code-violations',
                    '--output', str(reports / 'release-drc.rpt'),
                    str(stage / 'hw/remake.kicad_pcb')], check=True)


def export_fabrication(stage: Path, output: Path) -> None:
    board = str(stage / 'hw/remake.kicad_pcb')
    subprocess.run(['kicad-cli', 'pcb', 'export', 'gerbers', '--layers', LAYERS,
                    '--precision', '6', '--output', str(output), board], check=True)
    subprocess.run(['kicad-cli', 'pcb', 'export', 'drill', '--format', 'excellon',
                    '--drill-origin', 'absolute', '--excellon-units', 'mm',
                    '--excellon-zeros-format', 'decimal', '--excellon-separate-th',
                    '--output', str(output), board], check=True)


def finish_bundle(output: Path, cases: Path) -> None:
    for name in PAYLOAD[-2:]:
        source = cases / name
        if source.is_symlink() or not source.is_file() or not source.read_bytes().startswith(b'ISO-10303-21;'):
            raise ValueError(f'Missing or invalid checked case export: {source}')
        shutil.copy2(source, output / name)
    if {p.name for p in output.iterdir()} != set(PAYLOAD):
        raise ValueError('Incomplete or unexpected production payload')
    lines = []
    for name in PAYLOAD:
        path = output / name
        if path.is_symlink() or not path.is_file() or not path.stat().st_size:
            raise ValueError(f'Missing regular nonempty payload: {path}')
        lines.append(f'{hashlib.sha256(path.read_bytes()).hexdigest()}  {name}\n')
    (output / 'SHA256SUMS').write_text(''.join(lines))


def build(root: Path, output: Path, *, cases=None, freecad_python='python3',
          require_clean=False) -> None:
    """Publish the complete bundle atomically; retain check reports on failure."""
    root, output = root.resolve(), output.absolute()
    if output.exists() or output.is_symlink():
        raise FileExistsError(output)
    revision = describe_revision(root, require_clean)
    print(f'Building REMAKE REV {revision}', flush=True)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.production-', dir=output.parent) as directory:
        work = Path(directory)
        stage = work / 'source'
        stage_project(root, stage, revision)
        check_project(stage, output.parent / 'kicad')
        gerbers, bundle = work / 'jlcpcb', work / 'bundle'
        export_fabrication(stage, gerbers)
        subprocess.run([sys.executable, str(root / 'scripts/export-release.py'),
                        str(bundle), '--root', str(stage)], check=True)
        subprocess.run([sys.executable, str(root / 'scripts/package-jlcpcb.py'),
                        str(gerbers), str(bundle / 'remake-jlcpcb.zip')], check=True)
        if cases is None:
            cases = work / 'cases'
            subprocess.run([*shlex.split(freecad_python), str(root / 'scripts/export-cases.py'),
                            str(cases), '--version', 'v1.0'], check=True)
        finish_bundle(bundle, Path(cases))
        if output.exists() or output.is_symlink():
            raise FileExistsError(output)
        bundle.rename(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path, help='New output directory (must not exist)')
    parser.add_argument('--case-dir', type=Path, help='Reuse case STEP exports already checked by case CI')
    parser.add_argument('--freecad-python', default='python3', help='Python command with FreeCAD modules')
    parser.add_argument('--require-clean', action='store_true', help='Reject modified/untracked release sources')
    args = parser.parse_args()
    try:
        build(Path(__file__).resolve().parents[1], args.output, cases=args.case_dir,
              freecad_python=args.freecad_python, require_clean=args.require_clean)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.exit(1, f'Production build failed: {error}\n')
    print(f'Created production files and SHA256SUMS in {args.output}')


if __name__ == '__main__':
    main()
