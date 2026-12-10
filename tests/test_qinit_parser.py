from pathlib import Path
import os
import shutil
import subprocess
import tempfile
import unittest

import numpy as np

ROOT=Path(__file__).resolve().parents[1]


class QinitParserTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        compiler=shutil.which(os.environ.get('FC','gfortran'))
        if not compiler:raise unittest.SkipTest('GFortran required for native XYZ parser tests')
        cls.temporary=tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temporary.cleanup)
        cls.folder=Path(cls.temporary.name)
        cls.executable=cls.folder/('parser.exe' if os.name=='nt' else 'parser')
        result=subprocess.run([compiler,'-O2','-g','-fcheck=all','-ffree-line-length-none',
            str(ROOT/'tests/fortran/qinit_parser_stubs.f90'),
            str(ROOT/'native/src/AVAC/qinit_module.f90'),
            str(ROOT/'tests/fortran/qinit_parser_driver.f90'),'-o',str(cls.executable)],
            cwd=cls.folder,capture_output=True,text=True)
        if result.returncode:raise RuntimeError(result.stderr)

    def invoke(self,text):
        path=self.folder/'initial.xyz'
        path.write_text(text,encoding='ascii')
        return subprocess.run([str(self.executable),str(path)],cwd=self.folder,capture_output=True,text=True)

    def test_records_comments_long_lines_and_changed_contents(self):
        values=np.array([1.2345678901234567,1.e-299,0.,2.5,9.7,11.])
        for first in (values[0],17.):
            values[0]=first
            text='! XYZ test\n\n'+''.join(
                (' '*300 if index==1 else '')+f'{index%3+.5} {1.5-index//3} {value:.17g}\n'
                for index,value in enumerate(values))
            result=self.invoke(text)
            self.assertEqual(result.returncode,0,result.stderr)
            parsed=np.fromfile(self.folder/'parsed.bin',dtype='<f8')
            np.testing.assert_array_equal(parsed[:6],[.5,.5,2.5,1.5,1.,1.])
            np.testing.assert_array_equal(parsed[6:].reshape(-1,3)[:,2],values)

    def test_growth_preserves_all_records(self):
        nx,ny=127,517
        text=''.join(f'{i+.5} {ny-j-.5} {i+j/8:.17g}\n' for j in range(ny) for i in range(nx))
        result=self.invoke(text)
        self.assertEqual(result.returncode,0,result.stderr)
        parsed=np.fromfile(self.folder/'parsed.bin',dtype='<f8')[6:].reshape(-1,3)
        np.testing.assert_array_equal(parsed[:,2],[i+j/8 for j in range(ny) for i in range(nx)])

    def test_incomplete_rows_and_records_are_rejected(self):
        valid='0.5 1.5 1\n1.5 1.5 2\n0.5 0.5 3\n1.5 0.5 4\n'
        for text in (valid.rsplit('\n',2)[0]+'\n',valid+'2.5 0.5\n','', '0.5 0.5 1\n'):
            with self.subTest(text=text):
                result=self.invoke(text)
                self.assertNotEqual(result.returncode,0,result.stdout)


if __name__=='__main__':unittest.main()
