"""Real land cover (ESA WorldCover 2021, 10 m -> 30 m mode) by height band and side.
Side: the slope's facing at 3 km scale; windward = facing within 60 deg of the trades' source (ENE, 60 deg), lee = within 60 deg of 240."""
import os
import json, sys, numpy as np
from scipy import ndimage as nd
D=os.environ.get('ISLAND_DEM') or os.path.join(os.environ.get('ISLAND_WORK','work'),'dem'); C=os.environ.get('ISLAND_COVER') or os.path.join(os.environ.get('ISLAND_WORK','work'),'cover')
CL={10:'tree',20:'shrub',30:'grass',40:'crop',50:'built',60:'bare',80:'water',90:'wetland',95:'mangrove',100:'moss'}
def side(h,c,wfrom=60):
    hs=nd.gaussian_filter(np.nan_to_num(h),3000/c); gy,gx=np.gradient(hs)
    # rows go south (north up): downslope facing azimuth (deg from north, clockwise)
    az=np.degrees(np.arctan2(-gx, gy))%360   # facing = direction of steepest descent
    d=lambda a: np.abs((az-a+180)%360-180)
    return np.where(d(wfrom)<60,"W",np.where(d((wfrom+180)%360)<60,"L","x"))
def table(n, band=250, show=True, wfrom=60):
    h=np.load(f'{D}/{n}.npy').astype(float); c=json.load(open(f'{D}/{n}.json'))['res']; w=np.load(f'{C}/{n.split(".")[0]}.wc.npy')
    land=np.isfinite(h)&(h>2)&(w!=80)&(w!=255)
    s=side(h,c,wfrom); res={}
    nat=land&~np.isin(w,[40,50])   # natural-ish: crops and built left out of the shares
    if show: print(f'\n{n}: land {land.sum()*c*c/1e6:.0f} km2, crop {(land&(w==40)).mean()/land.mean():.0%}, built {(land&(w==50)).mean()/land.mean():.0%} (left out); wetland {(land&(w==90)).sum()*c*c/1e6:.2f} km2 at p50 {np.nanmedian(h[land&(w==90)]) if (land&(w==90)).any() else 0:.0f} m; mangrove {(land&(w==95)).sum()*c*c/1e6:.2f} km2')
    top=np.nanmax(h[land])
    for sd in ('W','L'):
        rows=[]
        for z in np.arange(0,top,band):
            m=nat&(s==sd)&(h>=z)&(h<z+band); N=m.sum()
            if N*c*c/1e6<1: continue
            f={k:(w[m]==k).sum()/N for k in (10,20,30,60,90)}
            rows.append((z,N*c*c/1e6,f)); res[(sd,z)]=f
        if show:
            print(f' {"windward" if sd=="W" else "lee":8s} band   km2  tree shrub grass bare wetl')
            for z,a,f in rows: print(f'          {z:5.0f} {a:5.0f}  {f[10]:4.2f} {f[20]:4.2f} {f[30]:4.2f} {f[60]:4.2f} {f[90]:4.2f}')
    return res
if __name__=='__main__':
    for a in sys.argv[1:]:
        n,wf=(a.split(':')+['60'])[:2]; table(n,wfrom=float(wf))
