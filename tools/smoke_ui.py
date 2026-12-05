import os,sys,time,json
from pathlib import Path
os.environ['QT_QPA_PLATFORM']='offscreen'
sys.path.insert(0,str(Path.cwd()))
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QSettings
from unittest.mock import patch
from avac_desktop import preferences
app=QApplication([]);app.setApplicationName('AVAC acceptance')
from PySide6.QtGui import QFontDatabase,QFont
if os.name=='nt':QFontDatabase.addApplicationFont('C:/Windows/Fonts/segoeui.ttf')
app.setFont(QFont('Segoe UI' if os.name=='nt' else 'DejaVu Sans',10))
from avac_desktop.theme import apply_theme
apply_theme(app,'light')
store=QSettings(str(Path.cwd()/'build/ui-test-settings.ini'),QSettings.IniFormat)
from avac_desktop.shell import MainWindow
with patch.object(preferences,'settings',return_value=store):
 w=MainWindow();w.resize(1400,900);w.show();errors=[];w._error=errors.append
 result=json.loads(sorted(Path.cwd().parent.glob('acceptance-*/result.json'))[-1].read_text())
 def wait():
  deadline=time.monotonic()+40
  while time.monotonic()<deadline:
   app.processEvents();time.sleep(.03)
   if not w.tasks.active:
    for _ in range(10):app.processEvents();time.sleep(.02)
    if not w.tasks.active:return
  raise RuntimeError('UI task timeout')
 w.open_project_path(Path(result['project']));wait();assert w.results is not None,errors
 for kind in ('avac','wave','combined'):
  w._load_results(kind,Path(result['avac' if kind=='avac' else 'wave']));wait();assert w.results is not None
  w.slider.setValue(min(20,w.slider.maximum()));wait();assert w.current_raster is not None
  w._profile_drawn([[1,20],[79,20]]);wait();assert w.profile is not None,(kind,errors)
  w._gauge_placed(50,20);wait();assert w.gauge is not None,(kind,errors)
  w._play_pause();app.processEvents();w._stop_playback()
  w.map.zoom(1.2);w.map.fit_domain();w.map.export_image().save(str(Path.cwd()/'build'/f'ui-{kind}.png'))
 assert not errors,errors
 if os.environ.get('AVAC_TEST_VIDEO') == '1':
  for page in ('analyze','profiles'):
   w._select_result_page(page);wait()
   output=Path.cwd()/'build'/f'ui-{page}.mp4'
   w.start_video_export(output)
   deadline=time.monotonic()+90
   while w._video_export is not None and time.monotonic()<deadline:
    app.processEvents();time.sleep(.01)
   assert w._video_export is None and output.is_file() and output.stat().st_size>1000,(page,errors)
   wait()
  assert not errors,errors
 w.grab().save(str(Path.cwd()/'build/ui-window.png'))
 w.session.dirty=False;w.close();app.processEvents()
print('UI PASSED: all three datasets, temporal frame, profile, gauge, playback, fit/zoom, image export; MP4 tested if AVAC_TEST_VIDEO=1.')
