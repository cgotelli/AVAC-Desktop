from pathlib import Path
import argparse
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
parser=argparse.ArgumentParser(description='Explicit-runtime coupled acceptance')
parser.add_argument('--output',type=Path,required=True)
parser.add_argument('--avac-runtime',type=Path)
parser.add_argument('--wave-runtime',type=Path)
parser.add_argument('--resources',type=Path)
parser.add_argument('--threads',type=int,default=2,help='0 selects Automatic')
args=parser.parse_args()
from avac_desktop import runtime as desktop_runtime
from avac_desktop.core.runtime import validate_runtime
if args.resources:
 desktop_runtime.RESOURCES=args.resources.resolve(strict=True)
runtimes={kind:path.resolve(strict=True) if path else desktop_runtime.ensure_runtime(kind)
          for kind,path in [('AVAC',args.avac_runtime),('WAVE',args.wave_runtime)]}
for path in runtimes.values():validate_runtime(path)
simulation.ensure_runtime=lambda kind='AVAC':runtimes[kind]
wave.ensure_runtime=lambda kind='WAVE':runtimes[kind]
app=QCoreApplication([])
from datetime import datetime
root=args.output.resolve();root.mkdir(parents=True,exist_ok=False)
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
s=ProjectSession(configuration=load_complete_configuration(SOURCE_ROOT/'avac_desktop/resources/AVAC_configuration100.yaml'),
                 thread_mode='auto' if args.threads==0 else 'manual',threads=args.threads or 8)
s.terrain=read_terrain(path);s.release_path=release;s.release_hash=sha256_file(release);s.rings=read_polygons(release,s.terrain.wkt)
s.configuration['computation'].update(t_max=8,cell_size=1,refinement=int(os.environ.get('AVAC_ACCEPTANCE_LEVELS','1')),cell_size_reference='finest');s.configuration['animation']['n_out']=41;s.configuration['computation']['nb_simul']=40;s.configuration['output'].update(delta_t=.2,output_directory='_output');s.configuration['release'].update(d0=2.,correction_slope=False,correction_elevation=False);s.configuration['rheology'].update(mu=.1,xi=1000,model=os.environ.get('AVAC_ACCEPTANCE_MODEL','Voellmy'))
s.wave_enabled=True;s.wave_setup.update(duration=12,water_level=3.,cell_size=1.,damping=.3)
s.workspace=root;s.lake_path=wave.derive_lake(s,60,20)
save_project(s,root/'Synthetic-tsunami.avacproj');print('Saved',s.project_path,flush=True)
# Load via the public project link and verify exact parameters.
loaded,_,_=load_project(root/'Synthetic-tsunami.avacproj');assert loaded.configuration==s.configuration and loaded.wave_setup==s.wave_setup
assert (loaded.threads,loaded.thread_mode)==(s.threads,s.thread_mode)
job=NativeJob()
def run(r,solver,kind):
 loop=QEventLoop()
 def changed(state):
  if state in ('completed','failed','cancelled'):loop.quit()
 job.state_changed.connect(changed)
 timer=QTimer();timer.setSingleShot(True);timer.timeout.connect(loop.quit);timer.start(120000)
 job.start(r,solver,args.threads,kind=kind);loop.exec();timer.stop();job.state_changed.disconnect(changed)
 print(kind,job.state,r,flush=True)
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
(root/'result.json').write_text(json.dumps({'project':str(s.project_path),'avac':str(s.selected_run),'wave':str(r),
 'runtimes':{kind:str(path) for kind,path in runtimes.items()},
 'solver_sha256':{kind:sha256_file(runtime_solver(path)) for kind,path in runtimes.items()},
 'requested_threads':args.threads},indent=2));print('ACCEPTANCE COMPLETE',flush=True)
