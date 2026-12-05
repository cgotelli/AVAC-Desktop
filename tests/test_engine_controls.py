import tempfile
import unittest
from pathlib import Path

import numpy as np

from avac_desktop.core.configuration import (
    controlled_values, load_complete_configuration, validate_controlled_values,
)
from avac_desktop.core.wave_project import _write_force_dry_mask


class EngineControlTests(unittest.TestCase):
    def test_new_controls_reject_invalid_native_values(self):
        values = controlled_values(load_complete_configuration(
            Path("avac_desktop/resources/AVAC_configuration100.yaml")))
        self.assertEqual(validate_controlled_values(values), [])
        for key, value in (("regrid_steps", 1.5), ("regrid_steps", 0),
                           ("friction_static_increase", float("nan")),
                           ("friction_static_increase", -1),
                           ("friction_curvature_correction", "false")):
            with self.subTest(key=key, value=value):
                changed = dict(values, **{"computation." + key: value})
                self.assertTrue(validate_controlled_values(changed))

    def test_mask_maps_asymmetric_cells_to_upstream_qinit(self):
        wet = np.array([[True, False, True, True], [False, True, False, True],
                        [False, False, True, False]])
        domain = dict(xmin=2600000., xmax=2600008., ymin=1200000., ymax=1200006.)
        with tempfile.TemporaryDirectory() as d:
            target = Path(d) / "mask.asc"
            _write_force_dry_mask(target, wet, domain, 2.)
            lines = target.read_text().splitlines()
            x0, y0 = float(lines[2].split()[0]), float(lines[3].split()[0])
            mask = np.loadtxt(target, skiprows=6, dtype=int)
            # Native WAVE qinit.f90 uses nint(x offset)+1 and ny-nint(y offset).
            for j in range(3):
                for i in range(4):
                    x, y = domain["xmin"] + (i + .5)*2, domain["ymin"] + (j + .5)*2
                    ii = round((x-x0)/2) + 1
                    jj = 3 - round((y-y0)/2)
                    self.assertEqual(mask[jj-1, ii-1], 0 if wet[j, i] else 1)


if __name__ == "__main__":
    unittest.main()
