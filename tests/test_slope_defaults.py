import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from pathlib import Path
import tempfile
import unittest
import json
from unittest.mock import patch
import yaml

from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication

from avac_desktop import preferences
from avac_desktop.core.configuration import load_complete_configuration
from avac_desktop.forms import ConfigurationPanels
from avac_desktop.project import ProjectSession, save_project, load_project


class SlopeDefaultTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.store = QSettings(str(self.root/'settings.ini'), QSettings.IniFormat)
        settings = patch.object(preferences, 'settings', return_value=self.store)
        settings.start()
        self.addCleanup(settings.stop)

    def test_new_and_migrated_defaults_are_off_until_explicitly_reviewed(self):
        config = preferences.default_configuration()
        self.assertFalse(config['computation']['friction_slope_correction'])
        config['computation']['friction_slope_correction'] = True
        config['rheology']['mu'] = .37
        self.store.setValue('defaults/avac_yaml', yaml.safe_dump(config))
        migrated = preferences.default_configuration()
        self.assertFalse(migrated['computation']['friction_slope_correction'])
        self.assertEqual(migrated['rheology']['mu'], .37)
        preferences.save_defaults(config, 'light')
        self.assertTrue(preferences.default_configuration()['computation']['friction_slope_correction'])

    def test_legacy_implicit_setting_is_preserved_but_new_yaml_uses_off(self):
        config = preferences.default_configuration()
        config['computation'].pop('friction_slope_correction')
        session = ProjectSession(configuration=config)
        save_project(session, self.root/'Legacy.avacproj')
        manifest = json.loads(session.project_path.read_text(encoding='utf-8'))
        config_path = session.project_path.parent/manifest['configuration']['avac_yaml']
        # Reproduce a pre-switch configuration on disk; current saves always
        # materialize the new default explicitly.
        legacy = yaml.safe_load(config_path.read_text(encoding='utf-8'))
        legacy['computation'].pop('friction_slope_correction')
        config_path.write_text(yaml.safe_dump(legacy), encoding='utf-8')
        loaded, _, _ = load_project(self.root/'Legacy.avacproj')
        self.assertTrue(loaded.configuration['computation']['friction_slope_correction'])
        self.assertIn('retained for reproducibility', loaded.configuration_notice)
        imported = load_complete_configuration(config_path)
        self.assertFalse(imported['computation']['friction_slope_correction'])
        save_project(loaded, loaded.project_path)
        reopened, _, _ = load_project(self.root/'Legacy.avacproj')
        self.assertTrue(reopened.configuration['computation']['friction_slope_correction'])
        self.assertFalse(reopened.configuration_notice)

    def test_explicit_choices_and_distinct_initial_depth_control_are_preserved(self):
        for enabled in (False, True):
            config = preferences.default_configuration()
            config['computation']['friction_slope_correction'] = enabled
            config['release']['correction_slope'] = True
            session = ProjectSession(configuration=config)
            save_project(session, self.root/f'Explicit-{enabled}.avacproj')
            loaded, _, _ = load_project(self.root/f'Explicit-{enabled}.avacproj')
            self.assertEqual(loaded.configuration, config)
            self.assertFalse(loaded.configuration_notice)
            panel = ConfigurationPanels(loaded)
            try:
                self.assertEqual(panel.slope_warning.isHidden(), not enabled)
                panel.controls['computation.friction_slope_correction'].setChecked(not enabled)
                self.assertEqual(panel.slope_warning.isHidden(), enabled)
                self.assertTrue(loaded.configuration['release']['correction_slope'])
            finally:
                panel.close()


if __name__ == '__main__':
    unittest.main()
