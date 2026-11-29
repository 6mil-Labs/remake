"""Production revisions use real Git and never stamp the editable sources."""

import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
import zipfile


ROOT = Path(__file__).resolve().parents[1]


def builder():
    path = ROOT / 'scripts/build-production.py'
    if not path.is_file():
        raise AssertionError('production builder is not implemented')
    spec = importlib.util.spec_from_file_location('production_builder', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class ProductionRevisionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / 'source'
        self.root.mkdir()
        self.git('init', '-q')
        self.git('config', 'user.email', 'test@example.com')
        self.git('config', 'user.name', 'Test')
        (self.root / 'tracked').write_text('initial')
        self.git('add', '.')
        self.git('commit', '-qm', 'initial')
        self.git('tag', 'v0.3')

    def git(self, *args):
        return subprocess.check_output(['git', *args], cwd=self.root, text=True).strip()

    def test_exact_tag_and_commits_since_tag_strip_only_initial_v(self):
        module = builder()
        self.assertEqual(module.describe_revision(self.root), '0.3')
        (self.root / 'tracked').write_text('next')
        self.git('commit', '-qam', 'next')
        description = self.git('describe', '--tags', '--dirty')
        self.assertEqual(module.describe_revision(self.root), description[1:])
        self.assertRegex(module.describe_revision(self.root), r'^0\.3-1-g[0-9a-f]+$')
        self.git('tag', 'preview')
        self.assertEqual(module.describe_revision(self.root), 'preview')

    def test_dirty_worktree_is_identified_and_release_mode_rejects_it(self):
        module = builder()
        (self.root / 'tracked').write_text('one-off change')
        self.assertEqual(module.describe_revision(self.root), '0.3-dirty')
        with self.assertRaises(ValueError):
            module.describe_revision(self.root, require_clean=True)

    def test_missing_tags_fail_instead_of_silently_using_stale_revision(self):
        module = builder()
        self.git('tag', '-d', 'v0.3')
        with self.assertRaises(subprocess.CalledProcessError):
            module.describe_revision(self.root)

    def test_staging_stamps_project_and_board_and_keeps_sources_unchanged(self):
        module = builder()
        shutil.copytree(ROOT / 'hw/lib', self.root / 'hw/lib')
        for name in ['remake.kicad_pro', 'remake.kicad_pcb', 'remake.kicad_sch',
                     'fp-lib-table', 'sym-lib-table']:
            shutil.copy2(ROOT / 'hw' / name, self.root / 'hw' / name)
        shutil.copytree(ROOT / 'cad/components', self.root / 'cad/components')
        before = {p.relative_to(self.root): p.read_bytes()
                  for p in (self.root / 'hw').rglob('*') if p.is_file()}
        stage = Path(self.temp.name) / 'stage'
        module.stage_project(self.root, stage, '0.3-10-g50687e0530bb-dirty')
        project = json.loads((stage / 'hw/remake.kicad_pro').read_text())
        self.assertEqual(project['text_variables']['REVISION'], '0.3-10-g50687e0530bb-dirty')
        self.assertIn('(property "REVISION" "0.3-10-g50687e0530bb-dirty")',
                      (stage / 'hw/remake.kicad_pcb').read_text())
        self.assertEqual((stage / 'hw/remake.kicad_sch').read_bytes(),
                         before[Path('hw/remake.kicad_sch')])
        for name, data in before.items():
            self.assertEqual((self.root / name).read_bytes(), data, str(name))
        self.assertTrue((stage / 'hw/lib').is_dir())
        self.assertTrue((stage / 'cad/components/sources.json').is_file())

    @unittest.skipUnless(importlib.util.find_spec('pcbnew'), 'requires pcbnew')
    def test_stamping_preserves_user_label_placement_and_font_on_both_faces(self):
        import pcbnew
        module = builder()
        stage = Path(self.temp.name) / 'stage'
        module.stage_project(ROOT, stage, '0.3-10-g50687e0530bb-dirty')
        board_path = stage / 'hw/remake.kicad_pcb'
        source = (ROOT / 'hw/remake.kicad_pcb').read_bytes()
        original = pcbnew.LoadBoard(str(ROOT / 'hw/remake.kicad_pcb'))
        originals = {t.GetLayer(): t for t in original.Drawings()
                     if isinstance(t, pcbnew.PCB_TEXT) and t.GetText() == 'REV ${REVISION}'}
        board = pcbnew.LoadBoard(str(board_path))
        labels = [t for t in board.Drawings() if isinstance(t, pcbnew.PCB_TEXT)
                  and t.GetText() == 'REV ${REVISION}']
        self.assertEqual(len(labels), 2)
        for label in labels:
            previous = originals[label.GetLayer()]
            self.assertEqual(label.GetPosition(), previous.GetPosition())
            self.assertEqual(label.GetTextSize(), previous.GetTextSize())
            self.assertEqual(label.GetTextAngleDegrees(), previous.GetTextAngleDegrees())
        self.assertEqual((ROOT / 'hw/remake.kicad_pcb').read_bytes(), source)


class ProductionBundleTests(unittest.TestCase):
    def test_case_selection_and_checksums_cover_exact_release_payload(self):
        module = builder()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            output, cases = root / 'release', root / 'cases'
            output.mkdir(); cases.mkdir()
            payload = ['remake-jlcpcb.zip', 'remake-schematic.pdf', 'remake-left.png',
                       'remake-right.png', 'remake-left.step', 'remake-right.step',
                       'remake-model-coverage.json', 'case-v1.0-left.step', 'case-v1.0-right.step']
            for name in payload[:7]:
                (output / name).write_bytes(b'export')
            for version in ['v0.2', 'v1.0']:
                for side in ['left', 'right']:
                    (cases / f'case-{version}-{side}.step').write_bytes(b'ISO-10303-21; geometry')
            module.finish_bundle(output, cases)
            self.assertEqual({p.name for p in output.iterdir()}, {*payload, 'SHA256SUMS'})
            lines = (output / 'SHA256SUMS').read_text().splitlines()
            self.assertEqual({line.split('  ')[1] for line in lines}, set(payload))
            for line in lines:
                digest, name = line.split('  ')
                self.assertEqual(digest, hashlib.sha256((output / name).read_bytes()).hexdigest())

    def test_existing_output_is_never_overwritten(self):
        module = builder()
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / 'release'
            output.mkdir()
            (output / 'keep').write_text('user output')
            with self.assertRaises(FileExistsError):
                module.build(ROOT, output)
            self.assertEqual((output / 'keep').read_text(), 'user output')


@unittest.skipUnless(shutil.which('kicad-cli') and importlib.util.find_spec('pcbnew'),
                     'requires real KiCad')
class ProductionPipelineTests(unittest.TestCase):
    def test_make_builds_checked_stamped_payload_without_modifying_sources(self):
        import pcbnew
        from test_release_workflow import run_step
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'hw/lib').mkdir(parents=True)
            (root / 'cad/components').mkdir(parents=True)
            (root / 'cad/components/sources.json').write_text('[]')
            shutil.copytree(ROOT / 'scripts', root / 'scripts')
            shutil.copy2(ROOT / 'Makefile', root / 'Makefile')
            for name in ['remake.kicad_pro', 'fp-lib-table', 'sym-lib-table']:
                shutil.copy2(ROOT / 'hw' / name, root / 'hw' / name)
            board = pcbnew.BOARD()
            title = pcbnew.TITLE_BLOCK()
            title.SetRevision('${REVISION}')
            board.SetTitleBlock(title)
            for start, end in [((0, 0), (100, 0)), ((100, 0), (100, 50)),
                               ((100, 50), (0, 50)), ((0, 50), (0, 0))]:
                edge = pcbnew.PCB_SHAPE()
                edge.SetShape(pcbnew.SHAPE_T_SEGMENT)
                edge.SetStart(pcbnew.VECTOR2I(*(pcbnew.FromMM(v) for v in start)))
                edge.SetEnd(pcbnew.VECTOR2I(*(pcbnew.FromMM(v) for v in end)))
                edge.SetWidth(pcbnew.FromMM(.05))
                edge.SetLayer(pcbnew.Edge_Cuts)
                board.Add(edge)
            for layer in [pcbnew.F_SilkS, pcbnew.B_SilkS]:
                text = pcbnew.PCB_TEXT(board)
                text.SetText('REV ${REVISION}')
                text.SetLayer(layer)
                text.SetMirrored(layer == pcbnew.B_SilkS)
                text.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(50), pcbnew.FromMM(5)))
                text.SetTextSize(pcbnew.VECTOR2I(pcbnew.FromMM(1), pcbnew.FromMM(1)))
                board.Add(text)
            pcbnew.SaveBoard(str(root / 'hw/remake.kicad_pcb'), board)
            path = root / 'hw/remake.kicad_pcb'
            path.write_text(path.read_text().replace('(general', '(property "REVISION" "0.3")\n\t(general', 1))
            (root / 'hw/remake.kicad_sch').write_text(
                '(kicad_sch (version 20250114) (generator "eeschema") '
                '(uuid 11111111-1111-4111-8111-111111111111) (paper "A4") '
                '(title_block (rev "${REVISION}")) '
                '(lib_symbols) (sheet_instances (path "/" (page "1"))))\n')
            (root / '.gitignore').write_text('/build/\n__pycache__/\n')
            for args in [('init', '-q'), ('config', 'user.email', 'test@example.com'),
                         ('config', 'user.name', 'Test'), ('add', '.'),
                         ('commit', '-qm', 'fixture'), ('tag', 'v0.3')]:
                subprocess.run(['git', *args], cwd=root, check=True, capture_output=True)
            before = {p: p.read_bytes() for p in (root / 'hw').rglob('*') if p.is_file()}
            cases = root / 'build/cases'
            cases.mkdir(parents=True)
            for side in ['left', 'right']:
                (cases / f'case-v1.0-{side}.step').write_bytes(b'ISO-10303-21;\nchecked case fixture')
            env = os.environ.copy()
            env.pop('DISPLAY', None)
            env.pop('WAYLAND_DISPLAY', None)
            # Replace only Docker: execute the workflow's actual Make command
            # and the full production pipeline with native KiCad.
            runtime = root / 'build/bin'
            runtime.mkdir()
            docker = runtime / 'docker'
            docker.write_text('#!/usr/bin/env python3\nimport subprocess,sys\n'
                              'start=sys.argv.index("kicad/kicad:10.0")+1\n'
                              'sys.exit(subprocess.run(sys.argv[start:]).returncode)\n')
            docker.chmod(0o755)
            env['PATH'] = str(runtime) + os.pathsep + env['PATH']
            result = subprocess.run(['bash', '-ec', run_step('Build revision-stamped production files')],
                                    cwd=root, env=env,
                                    capture_output=True, text=True)
            report = root / 'build/kicad/release-drc.rpt'
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr
                             + (report.read_text() if report.exists() else ''))
            self.assertIn('Building REMAKE REV 0.3', result.stdout)
            output = root / 'build/release'
            self.assertEqual(len(list(output.iterdir())), 10)
            with zipfile.ZipFile(output / 'remake-jlcpcb.zip') as archive:
                self.assertEqual(len(archive.namelist()), 11)
                self.assertIn(b'%FSLAX46Y46*%', archive.read('remake-F_Cu.gtl'))
                self.assertIn(b'%MOMM*%', archive.read('remake-F_Cu.gtl'))
                self.assertIn(b'METRIC', archive.read('remake-PTH.drl'))
            checked = subprocess.run(['sha256sum', '--strict', '--check', 'SHA256SUMS'],
                                     cwd=output, capture_output=True, text=True)
            self.assertEqual(checked.returncode, 0, checked.stderr)
            if shutil.which('pdftotext'):
                pdf = subprocess.check_output(['pdftotext', str(output / 'remake-schematic.pdf'), '-'], text=True)
                self.assertIn('0.3', pdf)
            for path, data in before.items():
                self.assertEqual(path.read_bytes(), data, str(path))
