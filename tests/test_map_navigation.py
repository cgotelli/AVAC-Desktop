import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import unittest
from pathlib import Path
import numpy as np
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QWheelEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from avac_desktop.core.preprocessing import AvacRaster
from avac_desktop.geo import Terrain
from avac_desktop.map_view import MapView, terrain_display


class MapNavigationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.view = MapView()
        self.view.resize(900, 600)
        r = AvacRaster(np.arange(80)+.5, np.arange(40)+.5, np.zeros((40, 80)),
                       dict(xmin=0, xmax=80, ymin=0, ymax=40, cellsize=1, ncols=80, nrows=40), 'EPSG:2056', 1)
        t = Terrain(Path('unused'), r, '', '')
        self.view.show()
        self.view.set_terrain(t, [], *terrain_display(t))
        self.app.processEvents()
        self.view.fit_domain()

    def tearDown(self):
        self.view.close()

    def test_button_zoom_keeps_center_and_wheel_keeps_pointer(self):
        v = self.view
        center = v.viewport().rect().center()
        before = v.mapToScene(center)
        QTest.mouseMove(v.viewport(), QPoint(120, 400))
        QTest.mouseClick(v.tool_buttons['zoom_in'], Qt.LeftButton)
        self.app.processEvents()
        self.assertLess((v.mapToScene(center)-before).manhattanLength(), 3/v.transform().m11())
        point = QPoint(270, 180)
        before = v.mapToScene(point)
        event = QWheelEvent(point, v.viewport().mapToGlobal(point), QPoint(), QPoint(0, 120),
                            Qt.NoButton, Qt.NoModifier, Qt.NoScrollPhase, False)
        self.app.sendEvent(v.viewport(), event)
        self.assertLess((v.mapToScene(point)-before).manhattanLength(), 3/v.transform().m11())

    def test_hand_drag_tracks_pointer_and_draft_tracks_cursor(self):
        v = self.view
        point, destination = QPoint(300, 250), QPoint(390, 290)
        world = v.mapToScene(point)
        QTest.mousePress(v.viewport(), Qt.LeftButton, pos=point)
        QTest.mouseMove(v.viewport(), destination)
        QTest.mouseRelease(v.viewport(), Qt.LeftButton, pos=destination)
        self.assertLess((v.mapFromScene(world)-destination).manhattanLength(), 3)
        self.assertIsNone(v._pan_position)
        for tool in ('polygon', 'line', 'profile'):
            v.set_tool(tool)
            QTest.mouseMove(v.viewport(), point)
            QTest.mouseClick(v.viewport(), Qt.LeftButton, pos=point)
            QTest.mouseMove(v.viewport(), destination)
            self.assertGreater(v.line_item.path().elementCount(), 1, tool)
            self.assertEqual(len(v.points), 1)  # Preview never commits a vertex.


if __name__ == '__main__':
    unittest.main()
