from pathlib import Path
import tempfile
import gzip
import unittest

import numpy as np

from tools.native_audit import compare, snapshots, compare_budgets


def write_fixture(path, patches, *, perturb=0., time=.125, truncate=False, nan=False):
    with path.open('wb') as stream:
        stream.write(b'AVACAUD1')
        np.array([1,1,3,1,len(patches),1],dtype='<i4').tofile(stream)
        np.array([time,.125,.45,0.,0.,4.,2.],dtype='<f8').tofile(stream)
        np.array([1.,1.],dtype='<f8').tofile(stream)
        for i0,j0,nx,ny in patches:
            np.array([1,i0,j0,nx,ny],dtype='<i4').tofile(stream)
            np.array([time],dtype='<f8').tofile(stream)
            x,y=np.meshgrid(np.arange(i0,i0+nx),np.arange(j0,j0+ny))
            q=np.stack([x+y*4+1.,x*.25,y*.5],axis=-1).reshape(-1,3)
            q[0,0]+=perturb
            if nan:q[0,0]=np.nan
            q.astype('<f8').tofile(stream)
            np.full(nx*ny,12.,dtype='<f8').tofile(stream)
    if truncate:
        path.write_bytes(path.read_bytes()[:-1])


class NativeAuditTests(unittest.TestCase):
    def setUp(self):
        temporary=tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root=Path(temporary.name)
        self.reference=self.root/'reference.bin'
        self.candidate=self.root/'candidate.bin'
        write_fixture(self.reference,[(0,0,4,2)])

    def test_partition_and_serialization_order_do_not_change_cell_comparison(self):
        write_fixture(self.candidate,[(2,0,2,2),(0,0,2,2)])
        self.assertEqual(compare(self.reference,self.candidate),
                         dict(bitwise_equal=True,snapshots=1,compared_cell_states=8,compared_diagnostic_grids=0))

    def test_change_hidden_by_binary32_rounding_is_rejected(self):
        perturb=np.spacing(1.)
        self.assertEqual(np.float32(1.),np.float32(1.+perturb))
        write_fixture(self.candidate,[(0,0,4,2)],perturb=perturb)
        with self.assertRaisesRegex(ValueError,'Native cells differs'):
            compare(self.reference,self.candidate)

    def test_missing_cells_time_changes_and_extra_records_are_rejected(self):
        for patches,time in (([(0,0,3,2)],.125), ([(0,0,4,2)],.126)):
            with self.subTest(patches=patches,time=time):
                write_fixture(self.candidate,patches,time=time)
                with self.assertRaises(ValueError):compare(self.reference,self.candidate)
        self.candidate.write_bytes(self.reference.read_bytes()+self.reference.read_bytes()[8:])
        with self.assertRaisesRegex(ValueError,'count differs'):
            compare(self.reference,self.candidate)

    def test_nonfinite_truncated_overlapping_and_empty_records_are_rejected(self):
        for options in (dict(nan=True),dict(truncate=True)):
            write_fixture(self.candidate,[(0,0,4,2)],**options)
            with self.assertRaises(ValueError):list(snapshots(self.candidate))
        write_fixture(self.candidate,[(0,0,4,2),(0,0,4,2)])
        with self.assertRaisesRegex(ValueError,'Overlapping'):list(snapshots(self.candidate))
        self.candidate.write_bytes(b'AVACAUD1')
        with self.assertRaises(ValueError):compare(self.candidate,self.candidate)

    def test_double_precision_maxima_and_arrival_times_are_compared(self):
        payload = self.reference.read_bytes()
        diagnostic = (np.array([1],dtype='<i4').tobytes()+
                      np.array([1,2,2,1,1],dtype='<i4').tobytes()+
                      np.arange(17,dtype='<f8').tobytes()+
                      np.ones(2,dtype='<i4').tobytes())
        self.reference.write_bytes(b'AVACAUD2'+payload[8:]+diagnostic)
        self.candidate.write_bytes(self.reference.read_bytes())
        self.assertEqual(compare(self.reference,self.candidate)['compared_diagnostic_grids'],1)
        changed=bytearray(self.candidate.read_bytes())
        changed[-9]^=1  # One bit of the final binary64 diagnostic value.
        self.candidate.write_bytes(changed)
        with self.assertRaisesRegex(ValueError,'maximum/arrival'):
            compare(self.reference,self.candidate)

    def test_verified_archive_can_be_compared_without_materializing_raw_file(self):
        compressed=self.candidate.with_suffix('.bin.gz')
        with gzip.open(compressed,'wb') as stream:stream.write(self.reference.read_bytes())
        self.assertTrue(compare(self.reference,self.candidate)['bitwise_equal'])

    def test_budget_records_ignore_worker_order_but_reject_changed_source(self):
        def record(i,value):
            return (np.array([1,i,0,2,2],dtype='<i4').tobytes()+
                    np.array([.1,.01,1.,1.,*([value]*12),0.,0.,0.,0.,0.,0.],dtype='<f8').tobytes())
        first,second=record(0,1.),record(2,2.)
        self.reference.write_bytes(b'AVACBUD1'+first+second)
        self.candidate.write_bytes(b'AVACBUD1'+second+first)
        self.assertEqual(compare_budgets(self.reference,self.candidate)['patch_steps'],2)
        self.candidate.write_bytes(b'AVACBUD1'+record(2,np.nextafter(2.,3.))+first)
        with self.assertRaisesRegex(ValueError,'budgets differ'):
            compare_budgets(self.reference,self.candidate)


if __name__ == '__main__':
    unittest.main()
