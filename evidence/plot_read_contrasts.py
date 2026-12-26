"""Plot paired Read latency contrasts for the graphical abstract.
Run python -B evidence/plot_read_contrasts.py OUTPUT_FOLDER.
Requires Matplotlib. All means are computed from individual observations.
"""
import csv, sys
from pathlib import Path
from collections import defaultdict
from statistics import fmean

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

data = Path(__file__).resolve().parent / "figures" / "data" / "onehour.csv"
out = Path(sys.argv[1]) if len(sys.argv)>1 else Path.cwd()
out.mkdir(parents=True,exist_ok=True)
pairs = defaultdict(dict)
with data.open(encoding='utf-8-sig',newline='') as f:
    for row in csv.DictReader(f):
        pair = pairs[(int(row["run"]), int(row["attempt"]))]
        assert row["policy"] not in pair
        pair[row["policy"]] = (float(row["latency_us"])/1000, int(row["token_changed"]))
strata = defaultdict(list)
for (r,i),p in pairs.items():
    repair,sw=p['Hybrid']
    basic,check=p['Basic256Sha256']
    assert sw==check
    strata[r,sw].append(repair-basic)
    strata[r,2].append(repair-basic)
for r in (1,2):
    assert [len(strata[r,g]) for g in [1,0,2]]==[78,3525,3603]
    for t in (10,15):
        total = sum(p["Hybrid"][0]>t for (n,i),p in pairs.items() if n==r)
        assert total==(78 if t==10 else (35 if r==1 else 54))
        assert all(p["Hybrid"][1]==1 for (n,i),p in pairs.items() if n==r and p["Hybrid"][0]>t)
        print("Run",r,"Repair Reads above",t,"ms",total)
ink='#182e43'
muted='#40586a'
accent='#ac4613'
other='#17649a'
plt.rcParams.update({'font.family':'sans-serif','font.sans-serif':['Arial','Liberation Sans','DejaVu Sans'],'font.size':9,'pdf.fonttype':42,'svg.fonttype':'none','text.color':ink})
w=450
h=180
fig=plt.figure(figsize=(w/72,h/72),facecolor='white')
def txt(x,y,s,sz=9,wt='normal',col=ink,ha='left'):
    return fig.text(x/w,1-y/h,s,fontsize=sz,fontweight=wt,color=col,ha=ha,va='center')
def line(x0,y0,x1,y1,color,lw=.6):
    fig.add_artist(Line2D([x0/w,x1/w],[1-y0/h,1-y1/h],transform=fig.transFigure,color=color,lw=lw,solid_capstyle='butt'))
txt(9,13,'OPC UA Read delays concentrate at token switches',14,'bold')
txt(9,30,'HQC-128 + X25519 (hybrid) and Basic256Sha256 (Basic) on one loopback host',10,'normal',muted)
line(9,42,441,42,'#81929c')
txt(9,52,'Paired Reads per run',9.4,'bold')
txt(121,52,'Mean latency gap, hybrid − Basic (ms)',9.4,'bold')
txt(381,52,'Run 1',9.4,'bold',other,'right')
txt(439,52,'Run 2',9.4,'bold',accent,'right')
x0=142
scale=12.5
for tick in [0,4,8,12]:
    x=x0+scale*tick
    line(x,63,x,139,'#617380' if tick==0 else '#d2dee4',.7)
    txt(x,147,str(tick),8.6,col=muted,ha='center')
for j,(g,name) in enumerate([(1,'Switch'),(0,'No switch'),(2,'All reads')]):
    y=74+27*j
    txt(9,y,name,9.5,'bold' if j==0 else 'normal')
    txt(102,y,f'{len(strata[1,g]):,}',9,col=muted,ha='right')
    for r,x,outcol,c in [(1,381,-3.9,other),(2,439,3.9,accent)]:
        avg=fmean(strata[r,g])
        line(x0,y+outcol,x0+avg*scale,y+outcol,c,5.5)
        txt(x,y,f'{avg:+.3f}'.replace('-','−'),10,'bold' if not j else 'normal',c,'right')
        print(name,r,round(avg,4))
line(9,156,441,156,'#81929c')
txt(9,168,'Each run lasted one hour. The client issued the Basic Read first in every pair.',9.3,col=muted)
fig.savefig(out/'Graphical_Abstract.pdf',metadata={'Title':'Read latency by token switch status in OPC UA'})
fig.savefig(out/'Graphical_Abstract.svg')
plt.close(fig)
