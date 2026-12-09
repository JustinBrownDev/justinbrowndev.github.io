"""Valleys on real islands and the bakes, counted along traced contour lines (resolution-robust: 30/60/120 m agree;
the one-cell band count of valleycount.py is not: steep upper slopes fragment the band). Depth = 750 m grey closing
minus height; a valley = a run of samples deeper than 30 m along the line.
usage: realvalleys.py NAME [NAME ...]   (DEMs from realdem.py / realgrid.py in $ISLAND_DEM, at 60 m)
       realvalleys.py bake BAKE [...]   ($ISLAND_WORK/exp/BAKE/evolution.npz, old ground >= 100 kyr)
Real old islands (2026-12-08): valleys/10 km at 200 m 1.8-5.2, 700/200 ratio 1.4-2.1, spacing CV 0.65-0.95,
depth p90/p50 2.4-5.2; quick bakes 5.8-8.2, 1.0-1.2, 0.43-0.57, 1.5-2.1."""
import sys

import os
import json, os, sys, numpy as np
from scipy import ndimage as nd
from skimage.measure import find_contours
D=os.environ.get('ISLAND_DEM') or os.path.join(os.environ.get('ISLAND_WORK','work'),'dem'); E=os.path.join(os.environ.get('ISLAND_WORK','work'),'exp')
def count(h,c,mask,zs=(200,400,700),thr=30):
    hz=np.where(np.isfinite(h),h,-50.)
    k=int(round(375/c))*2+1
    dep=nd.grey_closing(hz,size=(k,k))-hz
    out=[]
    for z in zs:
        n=0; L=0.
        for line in find_contours(hz,z):
            seg=np.hypot(*np.diff(line,axis=0).T)*c
            # resample at ~c/2
            s=np.r_[0,np.cumsum(seg)]
            if s[-1]<2*c: continue
            t=np.arange(0,s[-1],c/2); p=np.c_[np.interp(t,s,line[:,0]),np.interp(t,s,line[:,1])].T
            inm=nd.map_coordinates(mask.astype(float),p,order=0)>0.5
            d=nd.map_coordinates(dep,p,order=1)
            L+=inm.sum()*c/2
            v=(d>thr)&inm
            n+=np.count_nonzero(v[1:]&~v[:-1])+int(v[0])
        out.append(n/(L/1e4) if L>5e3 else np.nan)
    return out
def coarsen(h,f):
    H,W=(h.shape[0]//f)*f,(h.shape[1]//f)*f
    with np.errstate(all='ignore'): return np.nanmean(h[:H,:W].reshape(H//f,f,W//f,f),axis=(1,3))
def realmask(n,h):
    m=np.isfinite(h)&(h>20)
    if n=='kohala':
        H,W=h.shape; Y,X=np.mgrid[0:H,0:W]; m&=(X>0.45*W)&(Y<0.75*H)
    return m

def oldmask(age,h,c,steps=100):
    """A bake's old ground (no lava for >= steps steps), closed over 375 m: late flows run down the old valleys'
    floors (intracanyon lava), and an open mask cuts every valley at its floor into two walls draining nothing."""
    r=int(round(375/c)); st=nd.generate_binary_structure(2,1)
    o=nd.binary_closing(np.pad(age>=steps,r,mode='edge'),st,iterations=r)[r:-r,r:-r]
    return o&(h>20)

def crossings(h,c,mask,z,thr=30):
    hz=np.where(np.isfinite(h),h,-50.); k=int(round(375/c))*2+1
    dep=nd.grey_closing(hz,size=(k,k))-hz
    gaps=[];depths=[];widths=[]
    for line in find_contours(hz,z):
        seg=np.hypot(*np.diff(line,axis=0).T)*c; s=np.r_[0,np.cumsum(seg)]
        if s[-1]<2e3: continue
        t=np.arange(0,s[-1],c/2); p=np.c_[np.interp(t,s,line[:,0]),np.interp(t,s,line[:,1])].T
        inm=nd.map_coordinates(mask.astype(float),p,order=0)>0.5; d=nd.map_coordinates(dep,p,order=1)
        v=(d>thr)&inm; lab,n=nd.label(v)
        if n==0: continue
        idx=nd.labeled_comprehension(t,lab,np.arange(1,n+1),np.mean,float,0)
        depths+=list(nd.maximum(d,lab,np.arange(1,n+1))); widths+=list(nd.sum(np.ones_like(t),lab,np.arange(1,n+1))*c/2)
        # gaps between consecutive valleys only where the line stays in the mask between them
        for a,b in zip(idx[:-1],idx[1:]):
            if inm[(t>=a)&(t<=b)].all(): gaps.append(b-a)
    g=np.array(gaps); dd=np.array(depths); w=np.array(widths)
    return len(dd), (g.std()/g.mean() if len(g)>3 else np.nan), np.percentile(g,50) if len(g) else np.nan, np.percentile(dd,[50,90]) if len(dd) else [np.nan]*2, np.percentile(w,50) if len(w) else np.nan, (dd>100).mean() if len(dd) else np.nan

if __name__=='__main__':
    print('name            valleys/10 km @200/400/700 (700/200) | @400 m: n, spacing CV, depth p50/p90, p90/p50, share >100 m')
    args=sys.argv[1:]; bakes=args[0]=='bake'
    for n in (args[1:] if bakes else args):
        if bakes:
            d=np.load(os.path.join(E,n,'evolution.npz')); h=d['height'].astype(float); c=float(d['cellMeters']); m=oldmask(d['surfaceAge'],h,c)
        else:
            h=coarsen(np.load(f'{D}/{n}.npy').astype(float),2); c=2*json.load(open(f'{D}/{n}.json'))['res']; m=realmask(n.split('.')[0],h)
        r=count(h,c,m); k=crossings(h,c,m,400)
        print(f'{n:15s} '+' '.join(f'{v:5.1f}' for v in r)+f' ({r[2]/r[0] if r[0] else np.nan:3.1f}) | n={k[0]:4d} CV {k[1]:4.2f} depth {k[3][0]:4.0f}/{k[3][1]:4.0f} {k[3][1]/k[3][0]:3.1f}  {k[5]:4.2f}')
