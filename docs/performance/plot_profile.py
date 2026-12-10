"""Regenerate the benchmark figure from the adjacent measurement JSON files."""
from pathlib import Path
import json
import statistics

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

folder = Path(__file__).resolve().parent
wsl = json.loads((folder/'measurements-wsl-2026-12-10.json').read_text())['measurements']
windows = json.loads((folder/'measurements-windows-2026-12-10.json').read_text())['measurements']

def runs(data, case, name):
    return [m['elapsed'] for m in data if m['case'] == case and m['name'].startswith(name+'-r')]

plt.rcParams.update({'font.size': 10, 'axes.spines.top': False, 'axes.spines.right': False,
                     'svg.fonttype': 'none', 'savefig.facecolor': 'white'})
fig, axes = plt.subplots(1, 2, figsize=(12.8, 5.2), layout='constrained')
for data, case, label, color in (
    (windows,'alpine-uniform','Windows · Alpine uniform','#1b69a5'),
    (wsl,'alpine-uniform','WSL · Alpine uniform','#e87d24'),
    (wsl,'alpine-amr','WSL · Alpine AMR','#26816c'),
    (wsl,'small','WSL · Small synthetic','#78549c'),
):
    threads = [t for t in (1,2,4,8,16,32) if runs(data,case,f'baseline-t{t}')]
    values = [statistics.median(runs(data,case,f'baseline-t{t}')) for t in threads]
    axes[0].plot(threads,values,'o-',label=label,color=color,lw=2,ms=5)
axes[0].set_xscale('log',base=2)
axes[0].set_xticks([1,2,4,8,16,32],labels=['1','2','4','8','16','32'])
axes[0].set(xlabel='OpenMP threads',ylabel='Native process elapsed time (s)',title='Thread scaling · current release')
axes[0].grid(alpha=.18)
axes[0].legend(frameon=False,fontsize=8.5)

variants = [('baseline-t8','Release · 8 threads'), ('baseline-t16','Release · 16 threads'),
            ('baseline-t32','Release · 32 threads'), ('tile125-t16','Smaller patches · 16 threads'),
            ('combined-t16','Combined prototype · 16 threads'),
            ('combined-t32','Combined prototype · 32 threads')]
samples = [runs(windows,'alpine-uniform',key) for key,_ in variants]
medians = np.array([statistics.median(s) for s in samples])
errors = np.array([[m-min(s) for m,s in zip(medians,samples)],
                   [max(s)-m for m,s in zip(medians,samples)]])
y = np.arange(len(variants))
axes[1].barh(y,medians,xerr=errors,color=['#8a9caa']*3+['#378aba','#26816c','#26816c'],
             height=.62,capsize=3,error_kw={'lw':1})
axes[1].set_yticks(y,labels=[label for _,label in variants],fontsize=9)
axes[1].invert_yaxis()
axes[1].set(xlabel='Native process elapsed time (s)',title='Windows · Alpine uniform')
axes[1].set_xlim(0,max(medians)*1.23)
axes[1].xaxis.grid(alpha=.15)
axes[1].set_axisbelow(True)
for index,median in enumerate(medians):
    axes[1].text(max(samples[index])+.25,index,f'{median:.2f}',va='center',fontsize=9)
fig.suptitle('AVAC Desktop 1.0.1 · Ryzen 9 9950X3D · 10 December 2026',fontsize=14)
fig.supxlabel('Lower elapsed time is better. Right: three-run medians with min–max ranges.\n'
              '20 s Alpine simulations; unchanged resolution and saved fixed-grid results.',fontsize=9)
fig.savefig(folder/'cpu-performance.png',dpi=170)
fig.savefig(folder/'cpu-performance.svg')
print('Wrote cpu-performance.png and cpu-performance.svg')
