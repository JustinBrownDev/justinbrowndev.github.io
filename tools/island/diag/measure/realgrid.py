"""Fetch a Planetary Computer STAC raster onto the grid of an existing realdem DEM (same crs/bbox/res) or a new bbox.
usage: realgrid.py OUTDIR NAME COLLECTION ASSET RESAMPLING [lon0 lat0 lon1 lat1 res]"""
import os
import json, os, sys, numpy as np, requests, rasterio
from rasterio.vrt import WarpedVRT
from rasterio.enums import Resampling
from rasterio.warp import transform_bounds
from rasterio.transform import from_origin
STAC='https://planetarycomputer.microsoft.com/api/stac/v1'; TOKEN='https://planetarycomputer.microsoft.com/api/sas/v1/token/'
UA={'User-Agent':'island-terrain-compare/0.1'}
out,name,coll,asset,rs=sys.argv[1:6]
ref=os.path.join(os.environ.get('ISLAND_DEM') or os.path.join(os.environ.get('ISLAND_WORK','work'),'dem'),name+'.json')
if len(sys.argv)>6:
    lon0,lat0,lon1,lat1,res=map(float,sys.argv[6:11])
    zone=int((lon0+lon1)/2//6+31); crs=f'EPSG:{(32700 if lat0+lat1<0 else 32600)+zone}'
else:
    j=json.load(open(ref)); lon0,lat0,lon1,lat1=j['bbox_lonlat']; res=j['res']; crs=j['crs']
x0,y0,x1,y1=transform_bounds('EPSG:4326',crs,lon0,lat0,lon1,lat1)
W,H=int((x1-x0)/res),int((y1-y0)/res); tr=from_origin(x0,y1,res,res)
r=requests.post(STAC+'/search',json={'collections':[coll],'bbox':[lon0,lat0,lon1,lat1],'limit':100},headers=UA,timeout=60); r.raise_for_status()
items=r.json()['features']
if coll=='esa-worldcover': items=[i for i in items if '2021' in i['id']] or items
tok=requests.get(TOKEN+coll,headers=UA,timeout=60).json()['token']
cat=rs in ('nearest','mode')
dst=np.full((H,W),255 if cat else np.nan,np.uint8 if cat else np.float32); got=np.zeros((H,W),bool)
for it in items:
    with rasterio.open(it['assets'][asset]['href']+'?'+tok) as src:
        nod=src.nodata if src.nodata is not None else (0 if cat else None)
        with WarpedVRT(src,crs=crs,transform=tr,width=W,height=H,resampling=getattr(Resampling,rs),src_nodata=nod,nodata=(0 if cat else np.nan)) as v:
            a=v.read(1)
    m=(a!=0 if cat else np.isfinite(a))&~got
    dst[m]=a[m]; got|=m
os.makedirs(out,exist_ok=True)
tag={'esa-worldcover':'wc','cop-dem-glo-30':'cop','jrc-gsw':'gsw'}.get(coll,coll)
np.save(os.path.join(out,f'{name}.{tag}.npy'),dst)
json.dump({'bbox_lonlat':[lon0,lat0,lon1,lat1],'crs':crs,'res':res,'collection':coll,'asset':asset,'items':[i['id'] for i in items]},open(os.path.join(out,f'{name}.{tag}.json'),'w'),indent=1)
print(name,coll,dst.shape,len(items),'items', 'covered',got.mean().round(3))
