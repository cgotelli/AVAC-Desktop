import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from types import SimpleNamespace

from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication, QFileDialog

from avac_desktop import preferences
from avac_desktop.core import workspace
from avac_desktop.project import ProjectSession, save_project, load_project
from avac_desktop.dialog_paths import suggested_file, remember_directory


class SaveLocationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.install = self.root/'program'
        self.data = self.root/'data'
        self.install.mkdir()
        self.data.mkdir()
        self.store = QSettings(str(self.root/'settings.ini'), QSettings.IniFormat)
        for mock in (patch.object(preferences, 'settings', return_value=self.store),
                     patch.object(workspace, 'protected_directories', return_value=(self.install,))):
            mock.start()
            self.addCleanup(mock.stop)

    def test_import_folder_and_project_folder_override_installation_cwd(self):
        session = ProjectSession(terrain=SimpleNamespace(source=self.data/'topography.asc'))
        previous = Path.cwd()
        try:
            os.chdir(self.install)
            self.assertEqual(suggested_file(session, 'Case.avacproj', 'project'), self.data/'Case.avacproj')
            folder = self.data/'Case.files'
            folder.mkdir()
            session.project_path = folder/'Case.avacproj'
            self.assertEqual(suggested_file(session, 'Case.avacproj', 'project'), self.data/'Case.avacproj')
            alternate = self.root/'exports'
            alternate.mkdir()
            remember_directory(session, 'export', alternate/'map.png')
            self.assertEqual(suggested_file(session, 'profile.png'), alternate/'profile.png')
        finally:
            os.chdir(previous)

    def test_save_rejects_installation_before_creating_any_project_files(self):
        session = ProjectSession(configuration=preferences.default_configuration())
        with self.assertRaisesRegex(ValueError, 'Save the project in your data folder'):
            save_project(session, self.install/'Bad.avacproj')
        self.assertEqual(list(self.install.iterdir()), [])

    def test_frozen_guard_includes_siblings_of_internal_directory(self):
        import sys
        # Use the actual function, not the location patch from setUp.
        with patch.object(workspace, 'APPLICATION_ROOT', self.install/'_internal'), \
             patch.object(sys, 'frozen', True, create=True), \
             patch.object(sys, 'executable', str(self.install/'AVACDesktop.exe')):
            self.assertIn(self.install, self._real_protected())

    _real_protected = staticmethod(workspace.protected_directories)

    def test_preparation_relocates_an_existing_project_from_installation(self):
        from avac_desktop.shell import MainWindow
        session = ProjectSession(configuration=preferences.default_configuration())
        with patch.object(workspace, 'protected_directories', return_value=()):
            save_project(session, self.install/'Old.avacproj')
        original = session.project_path.read_bytes()
        window = MainWindow(session)
        try:
            with patch.object(QFileDialog, 'getSaveFileName', return_value=(str(self.data/'Recovered.avacproj'), '')):
                self.assertTrue(window._require_saved_project())
            self.assertEqual(session.workspace, self.data/'Recovered.files')
            self.assertEqual((self.install/'Old.files/Old.avacproj').read_bytes(), original)
            self.assertTrue((self.data/'Recovered.avacproj').is_file())
            workspace.validate_workspace(session.workspace)
        finally:
            window.session.dirty = False
            window.close()


if __name__ == '__main__':
    unittest.main()
