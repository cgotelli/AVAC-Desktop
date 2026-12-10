from pathlib import Path
import os
import shutil
import subprocess
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]


class FluxGuardTests(unittest.TestCase):
    def test_actual_flux_routine_checks_ghosts_all_components_and_exact_zero(self):
        compiler=shutil.which(os.environ.get('FC','gfortran'))
        if not compiler:self.skipTest('GFortran required for native guard test')
        with tempfile.TemporaryDirectory() as directory:
            folder=Path(directory)
            executable=folder/('guard.exe' if os.name=='nt' else 'guard')
            result=subprocess.run([compiler,'-O2','-g','-fcheck=all','-ffree-line-length-none',
                str(ROOT/'tests/fortran/flux_guard.f90'),str(ROOT/'native/src/AVAC/flux2fw.f'),
                '-o',str(executable)],cwd=folder,capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stderr)
            result=subprocess.run([str(executable)],cwd=folder,capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            self.assertIn('12 directional',result.stdout)


if __name__=='__main__':unittest.main()
