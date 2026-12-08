from pathlib import Path
import sys,os,json,copy,numpy as np,yaml
SOURCE_ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(SOURCE_ROOT))
if os.environ.get('AVAC_ACCEPTANCE_CWD'):
 os.chdir(os.environ['AVAC_ACCEPTANCE_CWD'])
from osgeo import gdal,osr
from PySide6.QtCore import QCoreApplication,QEventLoop,QTimer
from avac_desktop.project import ProjectSession,save_project,load_project
from avac_desktop.geo import read_terrain,read_polygons,sha256_file
from avac_desktop.core.configuration import load_complete_configuration
from avac_desktop import simulation,wave
from avac_desktop.execution import NativeJob
from avac_desktop.core.runtime_execution import runtime_solver
app=QCoreApplication([])
from datetime import datetime
root=SOURCE_ROOT.parent/('acceptance-'+datetime.now().strftime('%Y%m%d-%H%M%S'));root.mkdir(parents=True,exist_ok=True)
x=np.arange(80)*1.+.5;y=np.arange(40)*1.+.5
xx,yy=np.meshgrid(x,y);bed=np.maximum(0,35-xx)*.6+np.maximum(0,xx-70)*2+np.maximum(0,abs(yy-20)-14)*2
path=root/'terrain.tif';ds=gdal.GetDriverByName('GTiff').Create(str(path),80,40,1,gdal.GDT_Float64);ds.SetGeoTransform((0,1,0,40,0,-1));srs=osr.SpatialReference();srs.ImportFromEPSG(2056);ds.SetProjection(srs.ExportToWkt());ds.GetRasterBand(1).WriteArray(bed[::-1]);ds=None
if os.environ.get('AVAC_ACCEPTANCE_DEM_FORMAT') == 'geoclaw':
 path=root/'topography.asc'
 with path.open('w',encoding='ascii') as stream:
  stream.write('80 ncols\n40 nrows\n0.5 xlower\n0.5 ylower\n1 cellsize\n-9999 nodata_value\n')
  np.savetxt(stream,bed[::-1],fmt='%.12g')
 path.with_suffix('.prj').write_text(srs.ExportToWkt(),encoding='ascii')
from avac_desktop.geometry import release_geojson
release=root/'release.geojson';release.write_text(release_geojson([(np.array([[5,15],[12,15],[12,25],[5,25],[5,15]],float),[])],'EPSG:2056'))
s=ProjectSession(configuration=load_complete_configuration(SOURCE_ROOT/'avac_desktop/resources/AVAC_configuration100.yaml'))
s.terrain=read_terrain(path);s.release_path=release;s.release_hash=sha256_file(release);s.rings=read_polygons(release,s.terrain.wkt)
s.configuration['computation'].update(t_max=8,cell_size=1,refinement=int(os.environ.get('AVAC_ACCEPTANCE_LEVELS','1')),cell_size_reference='finest');s.configuration['animation']['n_out']=41;s.configuration['computation']['nb_simul']=40;s.configuration['output'].update(delta_t=.2,output_directory='_output');s.configuration['release'].update(d0=2.,correction_slope=False,correction_elevation=False);s.configuration['rheology'].update(mu=.1,xi=1000,model=os.environ.get('AVAC_ACCEPTANCE_MODEL','Voellmy'))
s.wave_enabled=True;s.wave_setup.update(duration=12,water_level=3.,cell_size=1.,damping=.3)
s.workspace=root;s.lake_path=wave.derive_lake(s,60,20)
save_project(s,root/'Synthetic-tsunami.avacproj');print('Saved',s.project_path,flush=True)
# Load via the public project link and verify exact parameters.
loaded,_,_=load_project(root/'Synthetic-tsunami.avacproj');assert loaded.configuration==s.configuration and loaded.wave_setup==s.wave_setup
job=NativeJob()
def run(r,solver,kind):
 loop=QEventLoop();job.state_changed.connect(lambda state: loop.quit() if state in ('completed','failed','cancelled') else None);job.start(r,solver,2,kind=kind);QTimer.singleShot(120000,loop.quit);loop.exec();print(kind,job.state,r,flush=True)
 if job.state!='completed':
  if job.running:job.stop()
  raise RuntimeError('Failed '+kind)
p=simulation.prepare(s);s.selected_run=p['prepared'].run_root
s.prepared_run=s.selected_run;s.prepared_signature=p['signature']
from avac_desktop.mesh import inspect_initial_mesh
mesh=inspect_initial_mesh(s);assert mesh.layers and len(mesh.layers[0].patches)
simulation.verify_ready(s)  # Preview must not mutate prepared controls.
assert not list((s.selected_run/'AVAC/_output').glob('fort.q*'))
print('Initial mesh inspected without advancing the prepared run.',flush=True)
run(s.selected_run,runtime_solver(p['runtime']),'AVAC')
r,solver=wave.prepare(s);run(r,solver,'WAVE');s.selected_wave=r;s.analysis_kind='combined';s.mode='analyze';save_project(s,s.project_path)
(root/'result.json').write_text(json.dumps({'project':str(s.project_path),'avac':str(s.selected_run),'wave':str(r)},indent=2));print('ACCEPTANCE COMPLETE',flush=True)
