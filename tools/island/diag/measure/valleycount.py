"""Valleys per 10 km of contour at 200/400/700 m (deeper than 30 / 100 m; agecut's 750 m closing): real islands (realdem.py DEMs in $ISLAND_DEM) and the bakes' old ground ($ISLAND_WORK/exp). Real valleys branch upslope (more higher up); the defect metric for the bakes' parallel gullies (LABS, 2026-12-08)."""
# SUPERSEDED (2026-12-08 late): the one-cell band count is fragile (it swings 2-7x with the band's height and inflates steep upper slopes, where the band fragments); use realvalleys.py (counted along traced contour lines).
import json, os, numpy as np
from scipy import ndimage as nd
D=os.environ.get('ISLAND_DEM') or os.path.join(os.environ.get('ISLAND_WORK','work'),'dem'); E=os.path.join(os.environ.get('ISLAND_WORK','work'),'exp')
def meas(h, c, mask, name):
    k=int(round(375/c))*2+1
    dep=nd.grey_closing(np.where(np.isfinite(h),h,0),size=(k,k))-h
    out=[]
    for z in (200, 400, 700):
        band=mask & (np.abs(h-z)<c*0.6)
        L=band.sum()*c/1e3  # km of contour (one cell wide)
        if L<5: continue
        for thr in (30,100):
            lab,n=nd.label(nd.binary_dilation(band&(dep>thr),iterations=1)&band)
            widths=[ (lab==i).sum()*c for i in range(1,n+1)] if n<400 else []
            out.append(f'{z}m/{thr}:{n/L*10:4.1f}' )
    print(f'{name:28s} valleys per 10 km of contour (contour m / depth >m): '+'  '.join(out))
for n in ('kohala','w_maui','molokai_e','kauai'):
    h=np.load(os.path.join(D,n+'.npy')).astype(float); c=json.load(open(os.path.join(D,n+'.json')))['res']
    m=np.isfinite(h)&(h>20)
    if n=='kohala':   # its windward NE flank only
        H,W=h.shape; Y,X=np.mgrid[0:H,0:W]; m&=(X-0.45*W)>(Y-0.5*H)*0.0; m&=(X>0.45*W)&(Y<0.75*H)
    meas(h,c,m,n)
for b in ('q-base','q-hydro','q-falls'):
    d=np.load(os.path.join(E,b,'evolution.npz')); h=d['height'].astype(float); c=float(d['cellMeters'])
    import realvalleys; meas(h,c,realvalleys.oldmask(d['surfaceAge'],h,c),'bake '+b+' old')
