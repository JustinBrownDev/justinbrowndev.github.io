"""A bake's ecology (ecology.npz at 15 m, evolution.npz at 30 m) as WorldCover-like classes by height band and side
(sides against the model's own windFromDegrees, 270): tree if tree cover >= 0.3, else shrub >= 0.3, else grass >= 0.2, else bare.
usage: modelcover.py BAKE_DIR [windFromDegrees]"""
import os
import sys, numpy as np
from realcover import side, table
B=sys.argv[1]
z=np.load(B+'/ecology.npz'); e=np.load(B+'/evolution.npz'); h=e['height'].astype(float); c=float(e['cellMeters'])
f=lambda a: a[:2*h.shape[0],:2*h.shape[1]].reshape(h.shape[0],2,h.shape[1],2).astype(np.float32).mean(axis=(1,3))/255
T,S,G=f(z['tree_cover']),f(z['shrub_cover']),f(z['ground_cover'])
rain=z['field_rain'][::2,::2].astype(float)
cls=np.where(T>=0.3,10,np.where(S>=0.3,20,np.where(G>=0.2,30,60)))
land=h>2; s=side(h,c,float(sys.argv[2]) if len(sys.argv)>2 else 270)
print(f'model {B}: land {land.sum()*c*c/1e6:.0f} km2, top {h.max():.0f} m; treeline = top of the highest band with tree share >= 0.3')
for sd in 'WL':
    print(f' {"windward" if sd=="W" else "lee":8s} band   km2  tree shrub grass bare | mean tree cover, rain mm')
    tl=0
    for zb in np.arange(0,h.max(),250):
        m=land&(s==sd)&(h>=zb)&(h<zb+250); N=m.sum()
        if N*c*c/1e6<1: continue
        fr={k:(cls[m]==k).mean() for k in (10,20,30,60)}
        if fr[10]>=0.3: tl=zb+250
        print(f'          {zb:5.0f} {N*c*c/1e6:5.0f}  {fr[10]:4.2f} {fr[20]:4.2f} {fr[30]:4.2f} {fr[60]:4.2f} | {T[m].mean():4.2f} {np.median(rain[m]):6.0f}')
    print(f'   treeline {tl:.0f} m')
