"""Rebuild the four plots from observed data. Python, numpy, matplotlib.
Run from the extracted evidence tree. Optional alignment audit uses the
nature-figure audit_panel_alignment module if available on PYTHONPATH.
"""
from pathlib import Path
import csv
import sys
import json
import matplotlib as mpl
mpl.use('Agg')
from matplotlib import pyplot as plt
from matplotlib.lines import Line2D
import numpy as np

HERE=Path(__file__).resolve().parent
OUT=Path(sys.argv[1]) if len(sys.argv)>1 else HERE/'output'
OUT.mkdir(exist_ok=True,parents=True)
mpl.rcParams.update({'font.family':'sans-serif','font.sans-serif':['Arial','Liberation Sans','DejaVu Sans'],
 'font.size':10,'svg.fonttype':'none','pdf.fonttype':42,'ps.fonttype':42,
 'axes.linewidth':.75,'axes.edgecolor':'#496277','axes.spines.top':False,
 'axes.spines.right':False,'text.color':'#172f45','axes.labelcolor':'#172f45',
 'xtick.color':'#223d50','ytick.color':'#223d50','xtick.labelsize':9.5,
 'ytick.labelsize':9.5,'xtick.major.size':3,'ytick.major.size':3,'axes.labelsize':10,
 'axes.axisbelow':True,'grid.color':'#d8e2e9','grid.linewidth':.55,
 'axes.unicode_minus':False})
basic,mid,third,hqc='#4d6576','#1e69a6','#127968','#bc4b0c'
def read(f):
 with f.open('r',encoding='utf-8-sig') as stream:return list(csv.DictReader(stream))
def finish(fig,name):
 fig.canvas.draw()
 if len(fig.axes)>1:
  try:
   from audit_panel_alignment import require_matplotlib_panel_alignment
  except ImportError:
   w,h=fig.get_size_inches()*72
   boxes=np.array([a.get_position().bounds for a in fig.axes])*[w,h,w,h]
   assert max(np.ptp(boxes[:,2:],axis=0))<1.5
   assert abs(boxes[0,0]-boxes[2,0])<1.5 and abs(boxes[1,0]-boxes[3,0])<1.5
   assert abs(boxes[0,1]-boxes[1,1])<1.5 and abs(boxes[2,1]-boxes[3,1])<1.5
  else:
   require_matplotlib_panel_alignment(fig,panel_ids=list('abcd'),json_out=OUT/(name+'_alignment.json'))
 fig.savefig(OUT/(name+'.pdf'),format='pdf',facecolor='white',dpi=600)
 fig.savefig(OUT/(name+'.svg'),format='svg',facecolor='white',dpi=600)
 fig.savefig(OUT/(name+'.png'),format='png',facecolor='white',dpi=600)
 plt.close(fig)
def operation():
 z={r['condition']:r for r in read(HERE/'data/operations.csv')}
 keys=['hqc_keygen','hqc_encaps','hqc_decaps','x25519_keygen_single','x25519_shared_secret_single','v2_client_envelope_encode','v2_client_envelope_decode','v2_server_envelope_encode','v2_server_envelope_decode','v2_request_sha256','v2_transcript_sha256','v2_master_secret','v2_kdf_c2s_124B_to_80B','v2_kdf_s2c_124B_to_80B','v2_confirmation_hmac_only','v2_serverproof_kconf_and_hmac','aes256cbc_encrypt_1024B','aes256cbc_decrypt_1040B','hmac_sha256_sign_1024B','hmac_sha256_verify_1024B','shake256_64B_to_32B','timer_pair_overhead']
 labels=['HQC-128 key generation','HQC-128 encapsulation','HQC-128 decapsulation','X25519 key generation','X25519 agreement','Encode client envelope','Decode client envelope','Encode server envelope','Decode server envelope','Request digest','Transcript digest','Master secret','Client-to-server keys','Server-to-client keys','Confirmation MAC','Confirmation key and MAC','AES-256-CBC encryption','AES-256-CBC decryption','HMAC generation','HMAC verification','SHAKE256 expansion','Timer pair']
 assert set(keys)==set(z) and all(int(r['n'])==200 for r in z.values())
 fig,ax=plt.subplots(figsize=(6.555556,5.45))
 fig.subplots_adjust(left=.328,right=.95,bottom=.137,top=.986)
 y=np.arange(len(keys),dtype=float);y[5:]+=.57;y[16:]+=.57
 assert all(float(r['minimum'])>0 for r in z.values())
 ax.set_xscale('log');ax.set_ylim(y[-1]+.7,-.7);ax.set_xlim(.008,12200)
 ax.set_xticks([.01,.1,1,10,100,1000,10000],['0.01','0.1','1','10','100','1,000','10,000'])
 ax.set_yticks(y,labels);ax.tick_params(axis='y',length=0,pad=7)
 ax.set_xlabel('Operation time (µs, log scale)',labelpad=6)
 ax.grid(axis='x');ax.minorticks_off()
 for v in [4.78,16.35]:ax.axhline(v,color='#adbfca',lw=.75)
 for i,k in enumerate(keys):
  row=z[k];lo,m,hi=[float(row[c]) for c in ['minimum','mean','maximum']]
  col=hqc if i<3 else mid if i<5 else basic
  ax.hlines(y[i],lo,hi,color=col,lw=1.2)
  ax.scatter([m],[y[i]],s=17,color=col,edgecolors='white',linewidths=.4,zorder=3)
 finish(fig,'Fig06_microbenchmark')
def costs():
 rows=read(HERE.parent/'parameter_sweep/samples.csv')
 order=['ML-KEM-512','ML-KEM-768','ML-KEM-1024','HQC-1']
 fig,ax=plt.subplots(figsize=(6.555556,3.26))
 fig.subplots_adjust(left=.213,right=.962,bottom=.219,top=.91)
 ax.set_xlim(0,16);ax.set_ylim(-.5,3.6)
 ax.set_yticks([3,2,1,0],order[:-1]+['HQC-128'])
 ax.set_xticks(range(0,17,2));ax.grid(axis='x')
 ax.tick_params(axis='y',length=0,pad=8);ax.set_xlabel('Explicit renewal (ms)',labelpad=6)
 for i,alg in enumerate(order):
  r=[t for t in rows if t['algorithm']==alg]
  assert len(r)==24
  xs=sorted(float(s['renew_ms'])for s in r);m=np.mean(xs)
  cc=[mid,third,basic,hqc][i];y=3-i
  lanes=[-5.]*9
  for a in xs:
   for lane,k in enumerate([0,1,-1,2,-2,3,-3,4,-4]):
    if a-lanes[lane]>.157:break
   else:raise ValueError('insufficient lanes')
   lanes[lane]=a
   ax.scatter(a,y+k*.094,s=10.7,color=cc,edgecolors='#ffffff',linewidths=.33,zorder=3)
  ax.vlines(m,y-.375,y+.375,color='#112939',lw=1.35,zorder=5)
  ax.text(max(xs)+.43 if i<3 else min(xs)-1.09,y,f'{m:.3f}',va='center',ha='left' if i<3 else 'right',color=cc,weight='bold')
 fig.legend([Line2D([],[],ls='',color=basic,marker='o',ms=4),Line2D([],[],ls='',color='#112939',marker='|',ms=10,mew=1.5)],['Individual run','Mean of 24 runs'],ncols=2,loc='upper center',bbox_to_anchor=(.57,1.01),frameon=False,handlelength=1.2)
 finish(fig,'Fig07_parameter_sweep')
def automatic():
 rows=read(HERE/'data/short.csv')
 fig,axs=plt.subplots(2,2,figsize=(6.555556,5.64))
 fig.subplots_adjust(left=.113,right=.969,bottom=.202,top=.961,wspace=.24,hspace=.63)
 for i,(ax,policy,lab,c)in enumerate(zip(axs.flat,['Basic','Aes128','Aes256','Hybrid'],['Basic','AES-128','AES-256','Repair'],[basic,mid,third,hqc])):
  for flag in ('0','1'):
   pts=[(float(r['timestamp_s']),float(r['latency_us'])/1000)for r in rows if r['policy']==policy and r['token_changed']==flag]
   x,y=zip(*pts)
   ax.scatter(x,y,color=c,s=3.2 if flag=='0'else 10,marker='.' if flag=='0' else '^',edgecolors='none')
  ax.set_xlim(-.45,30.5);ax.set_xticks([0,10,20,30]);ax.set_ylim(-.55,21.25);ax.set_yticks([0,5,10,15,20])
  ax.grid(axis='y')
  ax.text(.5,-.247,'('+chr(97+i)+') '+lab,ha='center',va='top',weight='bold',transform=ax.transAxes)
  print(policy,max(float(r['latency_us']) for r in rows if r['policy']==policy)/1000)
 fig.text(.51,.077,'Elapsed time in each run (s)',ha='center')
 fig.text(.02,.57,'Read latency (ms)',rotation=90,rotation_mode='anchor',ha='center',va='center')
 fig.legend([Line2D([],[],marker='o',ms=3,ls='',color=basic),Line2D([],[],marker='^',ms=4,ls='',color=basic)],['No token switch','Token switch'],loc='lower center',ncols=2,bbox_to_anchor=(.53,.0),frameon=False)
 finish(fig,'Fig12_automatic_renewal')
def switches():
 rows=read(HERE/'data/onehour.csv')
 fig,ax=plt.subplots(figsize=(6.555556,3.8))
 fig.subplots_adjust(left=.34,right=.96,bottom=.193,top=.87)
 assert all(float(r['latency_us'])>0 for r in rows)
 ax.set_xscale('log');ax.set_xlim(.064,46);ax.set_ylim(-.65,8.2)
 ax.set_xticks([.1,.2,.5,1,2,5,10,20,40],['0.1','0.2','0.5','1','2','5','10','20','40']);ax.minorticks_off()
 ax.grid(axis='x');ax.axvline(10,color='#423854',ls='--',lw=1.05)
 ax.set_xlabel('Read latency (ms, log scale)',labelpad=7)
 yy=[];labels=[]
 for i,(p,sw)in enumerate([('Basic256Sha256',0),('Hybrid',0),('Basic256Sha256',1),('Hybrid',1)]):
  c=basic if p!='Hybrid'else hqc
  for r in [1,2]:
   y=7.55-2.06*i-.85*(r-1);yy.append(y)
   labels.append(('Basic'if p!='Hybrid'else 'Repair')+'   /   '+('switch' if sw else 'no switch')+f'   /   run {r}')
   l=sorted(float(x['latency_us'])/1000 for x in rows if int(x['run'])==r and int(x['token_changed'])==sw and x['policy']==p)
   assert len(l)==(78 if sw else 3525)
   q1,q2,q3=np.percentile(l,[25,50,75])
   ax.hlines(y,min(l),max(l),color=c,lw=1.15);ax.vlines([min(l),max(l)],y-.14,y+.14,color=c,lw=1.05)
   ax.hlines(y,q1,q3,color=c,lw=6)
   ax.scatter(q2,y,s=19,color='white',edgecolor=c,linewidth=1.15,zorder=4)
 ax.set_yticks(yy,labels);ax.tick_params(axis='y',length=0,pad=6)
 ax.axhline((yy[3]+yy[4])/2,color='#9db1bf',lw=.85)
 leg=[Line2D([],[],c=basic,lw=1.15),Line2D([],[],c=basic,lw=5),Line2D([],[],marker='o',ms=4.5,mfc='white',c=basic,ls=''),Line2D([],[],ls='--',c='#423854',lw=1)]
 fig.legend(leg,['Range','Middle 50%','Median','10 ms budget'],ncols=4,loc='upper center',bbox_to_anchor=(.51,.998),frameon=False,columnspacing=1.7,handlelength=1.55)
 finish(fig,'Fig13_switch_contrast')
if __name__=='__main__':
 operation();costs();automatic();switches()
