import os
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
import unittest,json,tempfile,shutil
from pathlib import Path
from unittest.mock import patch
from copy import deepcopy
import numpy as np
from PySide6.QtCore import QSettings, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from avac_desktop.project import ProjectSession,save_project,load_project
from avac_desktop.core.configuration import load_complete_configuration
from avac_desktop import preferences

class ProjectTests(unittest.TestCase):
 def test_bundle_roundtrip_move_and_resave(self):
  with tempfile.TemporaryDirectory() as d:
   base=Path(d);folder=base/'before';folder.mkdir();entry=folder/'My project.avacproj'
   cfg=load_complete_configuration(Path('avac_desktop/resources/AVAC_configuration100.yaml'))
   cfg['computation'].update(friction_static_increase=.27,regrid_steps=7)
   s=ProjectSession(configuration=cfg,wave_enabled=True);s.wave_setup['water_level']=123.45
   save_project(s,entry);self.assertEqual(sorted(p.name for p in folder.iterdir()),['My project.avacproj','My project.files'])
   s.wave_setup['water_level']=127.;save_project(s,entry)
   moved=base/'after';shutil.move(folder,moved)
   loaded,_,_=load_project(moved/entry.name)
   self.assertEqual(loaded.wave_setup['water_level'],127.)
   self.assertEqual(loaded.configuration['computation']['friction_static_increase'],.27)
   self.assertEqual(loaded.configuration['computation']['regrid_steps'],7)
   self.assertTrue(loaded.workspace.is_relative_to(moved))
 def test_recent_dedup_and_persistence(self):
  with tempfile.TemporaryDirectory() as d:
   store=QSettings(str(Path(d)/'settings.ini'),QSettings.IniFormat)
   with patch.object(preferences,'settings',return_value=store):
    for i in range(12):preferences.remember_project(Path(d)/f'{i}.avacproj')
    preferences.remember_project(Path(d)/'4.avacproj')
    self.assertEqual(len(preferences.recent_projects()),10)
    self.assertEqual(preferences.recent_projects()[0].name,'4.avacproj')

class UITests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):cls.app=QApplication.instance() or QApplication([])
 def setUp(self):
  self.folder=tempfile.TemporaryDirectory()
  self.addCleanup(self.folder.cleanup)
  self.store=QSettings(str(Path(self.folder.name)/'settings.ini'),QSettings.IniFormat)
  self.settings_patch=patch.object(preferences,'settings',return_value=self.store)
  self.settings_patch.start();self.addCleanup(self.settings_patch.stop)
 def test_window_controls_and_geometry_undo(self):
  from avac_desktop.shell import MainWindow
  from avac_desktop.geo import Terrain
  from avac_desktop.core.preprocessing import AvacRaster
  from avac_desktop.map_view import terrain_display
  w=MainWindow();w.show();self.app.processEvents()
  self.assertEqual(w.cpu.value(),0)
  w.cpu.setValue(3)
  self.assertEqual((w.session.thread_mode,w.session.threads),('manual',3))
  w.cpu.setValue(0)
  self.assertEqual((w.session.thread_mode,w.session.threads),('auto',3))
  saved=ProjectSession(threads=6,thread_mode='manual')
  w._adopt(saved)
  self.assertEqual(w.cpu.value(),6)
  self.assertFalse(saved.dirty)
  r=AvacRaster(np.arange(20)+.5,np.arange(20)+.5,np.zeros((20,20)),dict(xmin=0,xmax=20,ymin=0,ymax=20,cellsize=1,ncols=20,nrows=20),'EPSG:2056',1)
  terrain=Terrain(Path('unused'),r,'','')
  w.session.terrain=terrain;w.map.set_terrain(terrain,[],*terrain_display(terrain))
  w._geometry_changed([(np.array([[1,1],[5,1],[5,5],[1,1]],float),[])],[])
  self.assertEqual(len(w.session.rings),1);self.assertTrue(w.undo_action.isEnabled())
  with patch.object(w,'_geometry_changed',return_value=False):
   w._undo_geometry();self.assertEqual(len(w._geometry_history),1)
  w.activateWindow();w.map.setFocus();self.app.processEvents()
  QTest.keyClick(w.map,Qt.Key_Z,Qt.ControlModifier);self.app.processEvents()
  self.assertFalse(w.session.rings)
  self.assertFalse(w.undo_action.isEnabled())
  self.assertIn('computation.friction_static_increase',w.panels.controls)
  self.assertIn('computation.regrid_steps',w.panels.controls)
  self.assertIsNotNone(w.recent_menu)
  w.session.dirty=False;w.close();self.app.processEvents()
if __name__=='__main__':unittest.main()
