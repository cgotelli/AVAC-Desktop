from pathlib import Path
import os
import shutil
import subprocess
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]


class FgmaxCacheTests(unittest.TestCase):
    def test_mapping_invalidation_scratch_bounds_and_worker_ownership(self):
        compiler=shutil.which(os.environ.get('FC','gfortran'))
        if not compiler:self.skipTest('GFortran required for diagnostic cache test')
        with tempfile.TemporaryDirectory() as directory:
            folder=Path(directory)
            executable=folder/('cache.exe' if os.name=='nt' else 'cache')
            result=subprocess.run([compiler,'-O2','-g','-cpp','-DAVAC_FGMAX_MAPPING','-fopenmp','-fcheck=all',
                '-ffree-line-length-none',str(ROOT/'tests/fortran/fgmax_cache.f90'),
                str(ROOT/'native/src/AVAC/fgmax_cache_module.f90'),
                str(ROOT/'tests/fortran/fgmax_cache_driver.f90'),'-o',str(executable)],
                cwd=folder,capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stderr)
            result=subprocess.run([str(executable)],cwd=folder,capture_output=True,text=True,
                                  env=dict(os.environ,OMP_NUM_THREADS='4'))
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            self.assertIn('four-thread isolation',result.stdout)


if __name__=='__main__':unittest.main()
