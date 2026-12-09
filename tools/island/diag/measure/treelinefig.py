"""Tree share by height and side: real islands (realcover.py) vs a bake's ecology. usage: treelinefig.py BAKE_DIR [out.png]"""
import os
import sys, numpy as np, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from realcover import table, side
REAL='#257de0'; BAKE='#f47230'; INK='#191919'; INK2='#666666'
plt.rcParams.update({'font.size':10,'axes.edgecolor':'#cccccc','xtick.color':INK2,'ytick.color':INK2,'axes.spines.top':False,'axes.spines.right':False})
z=np.load(os.path.join(sys.argv[1],'ecology.npz')); e=np.load(os.path.join(sys.argv[1],'evolution.npz')); h=e['height'].astype(float)
T=z['tree_cover'][:2*h.shape[0],:2*h.shape[1]].reshape(h.shape[0],2,h.shape[1],2).astype(np.float32).mean(axis=(1,3))/255
s=side(h,30.,270); land=h>2; zs=np.arange(0,h.max(),250)
mod={sd:[(T[land&(s==sd)&(h>=q)&(h<q+250)]>=0.3).mean() for q in zs] for sd in 'WL'}
isl=[('mauna_kea','Mauna Kea (Hawaiʻi)',60),('haleakala','Haleakalā (Maui)',60),('kauai','Kauaʻi',60),('tenerife.cop','Tenerife (Canaries)',30),('reunion.cop','Réunion',110),('tahiti.cop','Tahiti (no inversion reached)',90)]
fig,ax=plt.subplots(1,6,figsize=(17,5.4),sharey=True)
for a,(n,title,wf) in zip(ax,isl):
    a.axhspan(1800,2200,color='#eeeeee',zorder=0)
    for sd,ls in (('W','-'),('L','--')):
        a.plot(mod[sd],zs+125,ls,color=BAKE,lw=2)
        r=table(n,show=False,wfrom=wf); q=sorted(zz for (ss,zz) in r if ss==sd)
        if q: a.plot([r[(sd,zz)][10] for zz in q],[zz+125 for zz in q],ls,color=REAL,lw=2)
    a.set_title(title,fontsize=10,color=INK,loc='left'); a.set_xlim(0,1); a.set_ylim(0,4400); a.grid(color='#eeeeee'); a.set_xlabel('share under trees',color=INK2)
ax[0].set_ylabel('height (m)',color=INK2); ax[0].text(0.03,2000,'inversion',va='center',fontsize=8,color=INK2)
for c,l in ((REAL,'real (ESA WorldCover 2021)'),(BAKE,'model: full10 ecology, tree cover ≥ 0.3 (same in every panel)')): ax[0].plot([],[],color=c,lw=2,label=l)
ax[0].plot([],[],'-',color=INK2,label='windward'); ax[0].plot([],[],'--',color=INK2,label='lee')
fig.legend(loc='lower center',ncol=4,frameon=False)
fig.suptitle('Trees by height: real islands stop near the trade-wind inversion (~2000 m) and thin out on dry lees; the model runs to 2500 m on both sides',x=0.01,ha='left',color=INK)
fig.tight_layout(rect=(0,0.07,1,0.94)); fig.savefig(sys.argv[2] if len(sys.argv)>2 else 'fig-treeline.png',dpi=110)
