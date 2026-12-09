"""Real elevation for comparison: USGS 3DEP seamless (Planetary Computer STAC),
warped to UTM at `res` m over a lon/lat box. Saves NAME.npy (float32, m; NaN
outside data/sea <= 0 kept as is) and NAME.json (bbox, crs, res).
usage: realdem.py OUTDIR NAME lon0 lat0 lon1 lat1 [res]"""
import json, os, sys
import numpy as np, requests, rasterio
from rasterio.vrt import WarpedVRT
from rasterio.enums import Resampling
from rasterio.warp import transform_bounds
from rasterio.transform import from_origin

STAC = 'https://planetarycomputer.microsoft.com/api/stac/v1'
TOKEN = 'https://planetarycomputer.microsoft.com/api/sas/v1/token/'
UA = {'User-Agent': 'island-terrain-compare/0.1'}

out, name = sys.argv[1], sys.argv[2]
lon0, lat0, lon1, lat1 = map(float, sys.argv[3:7])
res = float(sys.argv[7]) if len(sys.argv) > 7 else 10.0
os.makedirs(out, exist_ok=True)
r = requests.post(STAC + '/search', json={'collections': ['3dep-seamless'], 'bbox': [lon0, lat0, lon1, lat1], 'limit': 50}, headers=UA, timeout=60)
r.raise_for_status()
items = r.json()['features']
# finest gsd first (1/3 arc-second ~10 m over 1 arc-second ~30 m)
items.sort(key=lambda it: it['properties'].get('gsd', 99))
gsd = min(it['properties'].get('gsd', 99) for it in items)
items = [it for it in items if it['properties'].get('gsd', 99) == gsd]
tok = requests.get(TOKEN + '3dep-seamless', headers=UA, timeout=60).json()['token']
zone = int((lon0 + lon1) / 2 // 6 + 31)
crs = f'EPSG:{32600 + zone}'
x0, y0, x1, y1 = transform_bounds('EPSG:4326', crs, lon0, lat0, lon1, lat1)
W, H = int((x1 - x0) / res), int((y1 - y0) / res)
dst = np.full((H, W), np.nan, np.float32)
tr = from_origin(x0, y1, res, res)
for it in items:
    href = it['assets']['data']['href'] + '?' + tok
    with rasterio.open(href) as src:
        with WarpedVRT(src, crs=crs, transform=tr, width=W, height=H, resampling=Resampling.bilinear, src_nodata=src.nodata, nodata=np.nan) as v:
            a = v.read(1).astype(np.float32)
    m = np.isfinite(a) & np.isnan(dst)
    dst[m] = a[m]
np.save(os.path.join(out, name + '.npy'), dst)
json.dump({'bbox_lonlat': [lon0, lat0, lon1, lat1], 'crs': crs, 'res': res, 'items': [it['id'] for it in items], 'gsd': gsd},
          open(os.path.join(out, name + '.json'), 'w'), indent=1)
print(name, dst.shape, 'gsd', gsd, 'items', len(items), 'top', np.nanmax(dst).round(0), 'nan share', np.isnan(dst).mean().round(3))
