from pathlib import Path
import argparse,sys,json,numpy as np,contextlib,io
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from avac_desktop.analysis import Results,export_geotiff
from avac_desktop.wave import WaveResults
from avac_desktop.core.profiles import extract_profile,write_profile_csv
from avac_desktop.project import load_project
parser=argparse.ArgumentParser(description='Check explicit coupled results and export their scientific animation')
parser.add_argument('--result',type=Path,required=True)
parser.add_argument('--animation',type=Path,default=Path('docs/media/avalanche-tsunami.gif'))
args=parser.parse_args()
r=args.result.resolve(strict=True);p=json.loads(r.read_text());out=r.parent
if p.get('runtimes',{}).get('WAVE'):
 from avac_desktop import wave
 wave.ensure_runtime=lambda kind='WAVE':Path(p['runtimes']['WAVE'])
with contextlib.redirect_stdout(io.StringIO()):
 a=Results(Path(p['avac']));w=WaveResults(Path(p['wave']))
 checks={}
 for key in ['depth','velocity','pressure','snow_surface_elevation','max_depth','max_velocity','max_pressure','arrival_time','time_max_depth','time_max_velocity']:
  t,ras=a.raster(key,20);assert np.isfinite(ras.z).any() and not np.isinf(ras.z).any(),key;checks[key]=float(np.nanmax(ras.z))
 for key in ['water_depth','water_elevation','surface_displacement']:
  t,ras=w.raster(key,40);assert np.isfinite(ras.z).any() and not np.isinf(ras.z).any(),key;checks[key]=float(np.nanmax(ras.z))
 _,ras=a.raster('depth',20);export_geotiff(out/'snow.tif',ras);profile=extract_profile([[1,20],[79,20]],ras.x,ras.y,ras.z,'depth',p['avac']);write_profile_csv(out/'profile.csv',profile)
 t,g=w.gauge(50,20,'surface_displacement');assert len(t)>1
# Deterministic scientific animation from actual solver frames, not an illustration.
import matplotlib;matplotlib.use('Agg')
from matplotlib import pyplot as plt
from PIL import Image
fig,(ax,profile_ax)=plt.subplots(2,1,figsize=(9,6),gridspec_kw={'height_ratios':[2,1]});frames=[]
with contextlib.redirect_stdout(io.StringIO()):
 for i in range(len(w.discovery.frames)):
  time,water=w.raster('surface_displacement',i);_,snow=a.raster('depth',min(i,len(a.discovery.frames)-1));_,surface=w.raster('water_elevation',i)
  ax.clear();profile_ax.clear();ax.imshow(water.z,origin='lower',extent=[0,80,0,40],cmap='RdBu_r',vmin=-.3,vmax=.3)
  sn=snow.z.copy();sn[:,snow.x>=30]=np.nan;ax.imshow(np.where(sn>.001,sn,np.nan),origin='lower',extent=[0,80,0,40],cmap='Oranges',vmin=0,vmax=2)
  ax.set(title=f'Synthetic avalanche-generated lake wave | {time:.1f} s',ylabel='y (m)',xlim=(0,80),ylim=(0,40));ax.set_facecolor('#eeeeee')
  _,ss=a.raster('snow_surface_elevation',min(i,len(a.discovery.frames)-1));j=np.argmin(abs(ss.y-20));profile_ax.plot(surface.x,surface.z[j],color='#1976c9',label='Water surface');profile_ax.plot(ss.x,np.where((snow.z[j]>.001)&(ss.x<30),ss.z[j],np.nan),color='#e57820',label='Avalanche surface')
  profile_ax.set(xlim=(0,80),ylim=(0,25),xlabel='x (m)',ylabel='Elevation (m)');profile_ax.legend(loc='upper right',fontsize=8);fig.tight_layout();fig.canvas.draw();frames.append(Image.fromarray(np.array(fig.canvas.buffer_rgba())[:,:,:3]))
args.animation.parent.mkdir(parents=True,exist_ok=True);frames[0].save(args.animation,save_all=True,append_images=frames[1:],duration=100,loop=0)
(out/'result-checks.json').write_text(json.dumps(checks,indent=2));print(json.dumps(checks,indent=2));print('Animation:',args.animation)
