import tempfile
import unittest
from pathlib import Path
import shutil

import numpy as np
from osgeo import gdal, osr

from avac_desktop.geo import read_terrain
from avac_desktop.ascii_terrain import read_ascii_terrain
from avac_desktop.project import ProjectSession, save_project, load_project
from avac_desktop.core.configuration import load_complete_configuration


class TerrainImportTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.z = np.array([[11., 12., 13.], [21., 22., 23.]])
        self.native = '3 ncols\n2 nrows\n101 xlower\n201 ylower\n2 cellsize\n-9999 nodataval\n21 22 23\n11 12 13\n'
        self.reference = self.root/'reference.tif'
        ds = gdal.GetDriverByName('GTiff').Create(str(self.reference), 3, 2, 1, gdal.GDT_Float64)
        ds.SetGeoTransform((100, 2, 0, 204, 0, -2))
        ds.GetRasterBand(1).WriteArray(self.z[::-1])
        ds = None

    def write(self, name, text):
        p = self.root/name
        p.write_text(text, encoding='utf-8')
        return p

    def test_geoclaw_and_gis_grids_have_identical_coordinates_and_samples(self):
        baseline = read_terrain(self.reference).raster
        forms = [self.native,
                 self.native.replace('ncols', 'mx').replace('nrows', 'my'),
                 self.native.replace('101 xlower', '100 xllcorner').replace('201 ylower', '200 yllcorner'),
                 self.native.replace('xlower', 'xllcenter').replace('ylower', 'yllcenter'),
                 self.native.replace('2 cellsize', '2 2 cellsize'),
                 self.native.replace('21 22 23\n11 12 13', '21\n22\n23\n11\n12\n13'),
                 'mx 3\nmy 2\nxlower 101\nylower 201\ncellsize 2\nnodataval -9999\n21 22 23\n11 12 13\n',
                 'north: 204\nsouth: 200\neast: 106\nwest: 100\nrows: 2\ncols: 3\n21 22 23\n11 12 13\n',
                 '101 203 21\n103 203 22\n105 203 23\n101 201 11\n103 201 12\n105 201 13\n']
        for index, text in enumerate(forms):
            with self.subTest(format=index):
                terrain = read_terrain(self.write(f'grid-{index}.asc', text))
                for key in ('x', 'y', 'z'):
                    np.testing.assert_array_equal(getattr(terrain.raster, key), getattr(baseline, key))
                for key in ('xmin', 'xmax', 'ymin', 'ymax', 'ncols', 'nrows', 'cellsize'):
                    self.assertEqual(terrain.raster.metadata[key], baseline.metadata[key])
                self.assertEqual(terrain.wkt, '')

    def test_nodata_is_exact_and_malformed_native_files_are_rejected(self):
        p = self.write('nodata.asc', self.native.replace('21 22 23', '-9999 -9998.99999 23'))
        z = read_terrain(p).raster.z
        self.assertTrue(np.isnan(z[1, 0]))
        self.assertEqual(z[1, 1], -9998.99999)
        for text in (self.native.replace('2 cellsize', '2 3 cellsize'),
                     self.native.replace('3 ncols', '3.5 ncols'),
                     self.native.replace('101 xlower', 'nan xlower'),
                     self.native.replace('21 22 23\n11 12 13', '21 22 23'),
                     self.native.replace('3 ncols', '3 ncols\n4 ncols')):
            with self.subTest(text=text):
                with self.assertRaises(ValueError):
                    read_ascii_terrain(self.write('bad.asc', text))

    def test_native_raster_and_projection_survive_portable_project_save(self):
        original = self.write('native.asc', self.native)
        reference = osr.SpatialReference()
        reference.ImportFromEPSG(2056)
        original.with_suffix('.prj').write_text(reference.ExportToWkt())
        terrain = read_terrain(original)
        config = load_complete_configuration(Path('avac_desktop/resources/AVAC_configuration100.yaml'))
        session = ProjectSession(terrain=terrain, configuration=config)
        folder = self.root/'project'
        save_project(session, folder/'Case.avacproj')
        original.unlink()
        original.with_suffix('.prj').unlink()
        moved = self.root/'moved'
        shutil.move(folder, moved)
        loaded, dem, _ = load_project(moved/'Case.avacproj')
        reopened = read_terrain(dem)
        self.assertEqual(reopened.raster.crs_authid, 'EPSG:2056')
        np.testing.assert_array_equal(reopened.raster.z, terrain.raster.z)
        np.testing.assert_array_equal(reopened.raster.x, terrain.raster.x)
        self.assertTrue(loaded.workspace.is_relative_to(moved))


if __name__ == '__main__':
    unittest.main()
