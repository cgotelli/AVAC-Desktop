from pathlib import Path
import json
import tempfile
import unittest

from avac_desktop.cpu_policy import cpu_resources, prepare_policy, resolve_threads, exact_patch_coordinates, initial_patch_count
from avac_desktop.project import ProjectSession, save_project, load_project


class CpuPolicyTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.output = self.root/'AVAC/_output'
        self.output.mkdir(parents=True)

    def controls(self, nx, ny, levels=1, cap=250, cell=1.):
        (self.output/'claw.data').write_text(f'{nx} {ny} =: num_cells\n0 0 =: lower\n{nx*cell} {ny*cell} =: upper\n')
        text = f'{cap:<20} =: max1d\n{levels} =: amr_levels_max\n'
        (self.output/'amr.data').write_text(text)
        (self.output.parent/'amr.data').write_text(text)

    def test_manual_legacy_and_automatic_project_round_trip(self):
        session = ProjectSession(threads=6)
        save_project(session, self.root/'CPU.avacproj')
        loaded, _, _ = load_project(self.root/'CPU.avacproj')
        self.assertEqual((loaded.thread_mode, loaded.threads), ('auto', 6))
        payload = json.loads(session.project_path.read_text())
        payload['ui'].pop('thread_mode')
        session.project_path.write_text(json.dumps(payload))
        loaded, _, _ = load_project(self.root/'CPU.avacproj')
        self.assertEqual((loaded.thread_mode, loaded.threads), ('manual', 6))
        save_project(loaded, loaded.project_path)
        reopened, _, _ = load_project(self.root/'CPU.avacproj')
        self.assertEqual((reopened.thread_mode, reopened.threads), ('manual', 6))

    def test_selection_preserves_manual_amr_custom_and_wave_choices(self):
        self.controls(1157, 726)
        self.assertEqual(prepare_policy(self.output, False)['max1d'], 250)
        self.assertEqual(prepare_policy(self.output, True)['max1d'], 125)
        for platform, expected in [('win32',32), ('linux',16)]:
            actual = resolve_threads(0,self.output,'AVAC',resources=(32,16),platform=platform)
            self.assertEqual(actual['resolved_threads'],expected)
        self.assertEqual(resolve_threads(3,self.output,'AVAC')['resolved_threads'],3)
        self.assertEqual(resolve_threads(0,self.output,'WAVE',resources=(32,16))['resolved_threads'],8)
        self.controls(600,400,levels=2,cap=60)
        self.assertEqual(prepare_policy(self.output,True)['max1d'],60)
        self.assertEqual(resolve_threads(0,self.output,'AVAC',resources=(32,16))['resolved_threads'],8)
        self.controls(600,400,cap=100)
        self.assertEqual(prepare_policy(self.output,True)['max1d'],100)
        self.controls(4000,125)
        self.assertEqual(prepare_policy(self.output,True)['max1d'],250)

    def test_small_narrow_and_cpu_limits(self):
        for nx,ny,expected in [(80,40,1),(400,200,2),(1600,60,4)]:
            self.controls(nx,ny)
            self.assertEqual(prepare_policy(self.output,True)['max1d'],250)
            self.assertEqual(resolve_threads(0,self.output,'AVAC',resources=(32,16))['resolved_threads'],expected)
        self.controls(1200,800,cap=125)
        self.assertEqual(resolve_threads(0,self.output,'AVAC',resources=(2,1),platform='win32')['resolved_threads'],2)
        logical,physical = cpu_resources()
        self.assertGreaterEqual(logical, physical)
        self.assertGreaterEqual(physical, 1)

    def test_decimal_spacing_falls_back_and_ghost_width_counts_for_partitions(self):
        self.controls(1200,800,cell=.2)
        result=prepare_policy(self.output,True)
        self.assertEqual(result['max1d'],250)
        self.assertFalse(result['exact_patch_coordinate_arithmetic'])
        for cell in (1.,5.,.25):
            self.assertTrue(exact_patch_coordinates([0.,0.],[400*cell,200*cell],[400,200]))
        self.assertFalse(exact_patch_coordinates([0.,0.],[80.,40.],[400,200]))
        self.assertEqual(initial_patch_count(248,200,250),2)
        self.assertEqual(initial_patch_count(1157,726,125),128)


if __name__ == '__main__':
    unittest.main()
