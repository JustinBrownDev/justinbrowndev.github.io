"""Ecology of the island: what grows where, simulated from the landform bake.

Reads only what the landform bake leaves behind (height, the loose layer and
how much of it is coarse, saprolite, water, sea, the wind and rain settings),
so it can be re-run on its own in seconds-to-minutes while the landform is
still changing. Settings: tools/island/ecology.json. Driver: bake-ecology.py.

The chain, each step from the one before (no randomness; the only noise is a
fixed hash of position, for patchiness):

  1. Climate.
     - temperature from altitude (lapse rate);
     - rain: a maritime base everywhere plus the landform bake's own
       orographic model (erode.rainfall) run on the final land, in mm;
     - cloud (fog): a trade-wind cloud deck lies over the sea between `base`
       and `top` (the inversion). The air carries it inland; where the ground
       rises into the deck it is touched and drips (fog drip: the water that
       keeps laurel forest alive through the dry summer), most on slopes that
       face the wind. Ground higher than the top blocks it (lee sides stay
       clear, low passes spill it over), descending air on the lee
       evaporates it, and it thins slowly over land;
     - sun: mean irradiance on each slope relative to flat ground (latitude,
       three seasons, hours of the day; no cast shadows yet), dimmed under
       the cloud;
     - evaporative demand (PET) from temperature and sun;
     - salt spray from the windward coast, carried inland on the wind and
       staying low;
     - wind exposure: crests, windward faces and altitude.
  2. Water. Drainage over the land (Priority-Flood routing, hydro.py); the
     wetness index (where water gathers); height above the nearest drainage
     (HAND: how far roots are from groundwater); the soil's water store
     (fines hold water, coarse little, saprolite some, down to rooting
     depth); the yearly water index (supply / demand, supply = rain plus
     run-on plus fog drip) and the summer drought (what is left of summer
     demand after summer rain, fog and the store; nil where groundwater is
     in reach); flooding along streams (stage grows with drainage area).
  3. Ground. Bare rock where the loose layer is thin; fines and coarse share;
     slope; shallow-slide disturbance (infinite-slope ratio, worse where
     saturated).
  4. Plants. Plant functional types (laurel forest, tree heath, pine, warm
     woodland, palm, willow; spurge, salt scrub, rockrose, broom; grass,
     herbs, ferns, reeds, moss, lichen), each with a tolerance envelope on
     the fields above. Three layers compete in turn for light: trees take
     what they can (shares between them by suitability x vigour, with fixed
     patchiness), shrubs grow in the light the trees leave, the ground layer
     in what both leave. Out: cover of every type, and per layer the
     dominant type, total cover and stand height.
"""
import math
import numpy as np
from numba import njit
from scipy import ndimage as nd

import erode
import hydro

F = np.float32


def smoothstep(a, b, x):
    if b == a:
        return (x >= a).astype(F)
    t = np.clip((x - a) / (b - a), 0, 1)
    return (t * t * (3 - 2 * t)).astype(F)


def envelope(x, r):
    """Trapezoid tolerance [a, b, c, d] (None = open): 0 below a, 1 from b to c, 0 above d."""
    a, b, c, d = r
    y = np.ones(x.shape, F)
    if a is not None:
        y *= smoothstep(a, b, x)
    if d is not None:
        y *= 1 - smoothstep(c, d, x)
    return y


def _hash01(ix, iy, salt):
    h = (ix.astype(np.uint64) * np.uint64(0x9E3779B1) ^ iy.astype(np.uint64) * np.uint64(0x85EBCA77)
         ^ np.uint64(salt) * np.uint64(0xC2B2AE3D)) & np.uint64(0xFFFFFFFF)
    h ^= h >> np.uint64(15)
    h = (h * np.uint64(0x2C1B3C6D)) & np.uint64(0xFFFFFFFF)
    h ^= h >> np.uint64(12)
    h = (h * np.uint64(0x297A2D39)) & np.uint64(0xFFFFFFFF)
    h ^= h >> np.uint64(15)
    return h.astype(np.float64) / 2 ** 31 - 1.0


def patch_noise(shape, cell, p, salt):
    """Fractal value noise (std ~1), a fixed function of position and `salt`;
    computed on a grid a quarter of the shortest wavelength, then upsampled."""
    f = max(1, int(p['shortestMeters'] / cell / 4))
    H, W = shape
    h, w = -(-H // f), -(-W // f)
    out = noise_at((np.arange(w) * cell * f)[None, :], (np.arange(h) * cell * f)[:, None], p, salt)
    return nd.zoom(out, f, order=1)[:H, :W] if f > 1 else out


def noise_at(x, z, p, salt):
    """The same patchiness at any places (x, z in metres, broadcastable arrays)."""
    x, z = np.asarray(x, np.float64), np.asarray(z, np.float64)
    out = np.zeros(np.broadcast(x, z).shape)
    total, lam, o = 0.0, float(p['longestMeters']), 0
    while lam >= p['shortestMeters']:
        fy, fx = z / lam + 0.37 * o, x / lam + 0.71 * o
        iy, ix = np.floor(fy).astype(np.int64), np.floor(fx).astype(np.int64)
        ty, tx = fy - iy, fx - ix
        sy, sx = ty * ty * (3 - 2 * ty), tx * tx * (3 - 2 * tx)
        s = salt * 64 + o
        v = ((_hash01(ix, iy, s) * (1 - sx) + _hash01(ix + 1, iy, s) * sx) * (1 - sy)
             + (_hash01(ix, iy + 1, s) * (1 - sx) + _hash01(ix + 1, iy + 1, s) * sx) * sy)
        a = (lam / p['longestMeters']) ** p['falloff']
        out += a * v
        total += a * a
        lam /= 2
        o += 1
    return (out / np.sqrt(total) / 0.6).astype(F)


def _coarse(a, f):
    H, W = a.shape
    p = np.pad(a, ((0, (-H) % f), (0, (-W) % f)), mode='edge')
    return p.reshape(p.shape[0] // f, f, p.shape[1] // f, f).mean((1, 3))


# ------------------------------------------------------------------ climate

def fog(h, sea, cell, wind, fc):
    """Cloud-deck interception 0..1 (see module doc)."""
    f = max(1, int(round(fc['metersPerSample'] / cell)))
    H, W = h.shape
    hc = _coarse(h, f)
    sc = _coarse(sea.astype(float), f) > 0.5
    ccell = cell * f
    vy, vx = wind
    Y, X = np.mgrid[0:hc.shape[0], 0:hc.shape[1]].astype(float)
    up = [Y - vy, X - vx]
    hu = nd.map_coordinates(hc, up, order=1, mode='nearest')
    base, top, fade = fc['base'], fc['top'], fc['fade']
    touch = smoothstep(base - fade, base, hc) * (1 - smoothstep(top, top + fade, hc))
    block = smoothstep(top, top + fc['blockMeters'], hc)
    # descending air clears the cloud only where the ground it came over was in
    # or above the deck (foehn); a lowland dipping below the deck leaves it alone
    descent = np.maximum(hu - hc, 0) / ccell * smoothstep(base - fade, base, hu)
    keep = ((1 - block) * (1 - touch * fc['depositPerKm'] * ccell / 1000)
            * (1 - fc['landDecayPerKm'] * ccell / 1000) * np.exp(-fc['leeEvaporation'] * descent))
    d = np.ones(hc.shape)
    for _ in range(int(np.hypot(*hc.shape)) + 2):
        du = nd.map_coordinates(d, up, order=1, mode='nearest')
        d = np.where(sc, 1.0, du * keep)
    d = nd.gaussian_filter(d, 1.0)
    d = nd.zoom(d, f, order=1)[:H, :W]
    # where the ground touches the deck, at full resolution; more on slopes facing the wind
    touch_f = smoothstep(base - fade, base, h) * (1 - smoothstep(top, top + fade, h))
    gy, gx = np.gradient(nd.gaussian_filter(h, 2.0), cell)
    windward = np.clip((gy * vy + gx * vx) / 0.3, -1, 1)   # ground rising along the wind
    return np.clip(d * touch_f * (1 + fc['windwardBoost'] * windward) / (1 + fc['windwardBoost']), 0, 1).astype(F)


def radiation(h, cell, lat_deg, smooth_m):
    """Mean direct irradiance relative to flat ground (three seasons x hours)."""
    hs = nd.gaussian_filter(h, max(smooth_m / cell / 2, 0.5))
    gy, gx = np.gradient(hs, cell)          # gy: rise per metre southward
    n = np.stack([-gx, -gy, np.ones_like(h)])
    n /= np.linalg.norm(n, axis=0)
    lat = math.radians(lat_deg)
    tot = np.zeros(h.shape, F)
    flat = 0.0
    for decl, wd in ((-23.44, 0.25), (0.0, 0.5), (23.44, 0.25)):
        dl = math.radians(decl)
        for hour in range(-6, 7):
            ha = math.radians(hour * 15)
            upv = math.sin(lat) * math.sin(dl) + math.cos(lat) * math.cos(dl) * math.cos(ha)
            if upv <= 0.02:
                continue
            east = -math.cos(dl) * math.sin(ha)
            north = math.cos(lat) * math.sin(dl) - math.sin(lat) * math.cos(dl) * math.cos(ha)
            s = np.array([east, -north, upv])
            s /= np.linalg.norm(s)
            tot += wd * np.maximum(n[0] * s[0] + n[1] * s[1] + n[2] * s[2], 0).astype(F)
            flat += wd * s[2]
    return tot / F(flat)


def salt_spray(h, sea, cell, wind, sc):
    vy, vx = wind
    f = max(1, int(round(120 / cell)))
    hc, seac = _coarse(h, f), _coarse(sea.astype(float), f) > 0.5
    ccell = cell * f
    Y, X = np.mgrid[0:hc.shape[0], 0:hc.shape[1]].astype(float)
    up = [Y - vy, X - vx]
    keep = math.exp(-ccell / sc['sprayMeters'])
    s = np.ones(hc.shape)
    for _ in range(int(np.hypot(*hc.shape)) + 2):
        s = np.where(seac, 1.0, nd.map_coordinates(s, up, order=1, mode='nearest') * keep)
    H, W = h.shape
    s = nd.zoom(nd.gaussian_filter(s, 1.0), f, order=1)[:H, :W]
    d = nd.distance_transform_edt(~sea) * cell
    s = np.maximum(s, sc['coastShare'] * np.exp(-d / sc['coastMeters']))
    return (s * (1 - smoothstep(0, sc['heightMeters'], h))).astype(F)


def wind_exposure(h, cell, wind, wc):
    tpi = h - erode.lowpass(h, cell, wc['tpiMeters'])
    gy, gx = np.gradient(nd.gaussian_filter(h, 2.0), cell)
    vy, vx = wind
    windward = np.clip((gy * vy + gx * vx) / 0.3, -1, 1)
    e = (wc['tpiWeight'] * np.clip(tpi / wc['tpiScale'], -1, 1) + wc['windwardWeight'] * windward
         + wc['altitudeWeight'] * np.clip(h / wc['altitudeMeters'], 0, 1))
    return np.clip(e, 0, 1).astype(F)


# ------------------------------------------------------------------ water

@njit(cache=True)
def _hand(order, recv, h, chan):
    N = h.size
    base = np.empty(N)
    for k in range(N):
        c = order[k]
        r = recv[c]
        if chan[c] or r < 0:
            base[c] = max(h[c], 0.0)
        else:
            base[c] = base[r]
    return h - base


def potential_evaporation(T, P, rad, cl):
    """Potential evaporation, mm a year: warmth (petAt20Mm, petPerDegree) times
    the sun on the slope (rad), and clear skies: where the air rises the
    clouds form and the rain falls, where it sinks (the lee) the sky is clear
    and the air dry, and the ground can lose far more (Hawai'i's evaporation
    atlas, Giambelluca 2014: ~1100-1300 mm under windward cloud, Hilo; ~2000-
    2500 mm on the clear leeward coasts, Kona, Kawaihae). The cloud is read
    from the rain itself: clear below clearSky.rainMm[0], cloudy above [1],
    the clear sky adding clearSky.gain."""
    cs = cl.get('clearSky')
    e = F(cl['petAt20Mm']) * np.exp(F(cl['petPerDegree']) * (np.asarray(T, F) - 20)) * rad
    if cs:
        cloud = smoothstep(cs['rainMm'][0], cs['rainMm'][1], np.asarray(P, F))
        e = e * (1 + F(cs['gain']) * (1 - cloud))
    return e.astype(F)


@njit(cache=True)
def _flow_length(order, recv, dist):
    """The longest flow path to each cell from its divide (cells), on the
    receivers (order: each cell after its receiver, so read backwards)."""
    N = order.size
    L = np.zeros(N)
    for k in range(N - 1, -1, -1):
        c = order[k]
        r = recv[c]
        if r >= 0 and L[c] + dist[c] > L[r]:
            L[r] = L[c] + dist[c]
    return L


def drainage(h, sea, lake, cell, wc):
    """-> (drainage area km2, wetness index, height above nearest drainage m)."""
    outlet = sea.copy()
    fill, order = hydro.route(h, outlet)
    recv, dist = hydro.receivers(fill, outlet)
    A = hydro.accumulate(order, recv, np.full(h.size, cell * cell)).reshape(h.shape) / 1e6
    # wetness index on multiple-flow drainage (single-flow lines streak on flat ground)
    As = hydro.accumulate_spread(fill, order, np.full(h.size, cell * cell), wc['spreadExponent']).reshape(h.shape)
    gy, gx = np.gradient(nd.gaussian_filter(h, 1.0), cell)
    twi = np.log(As / cell / np.maximum(np.hypot(gx, gy), 0.005))
    # channels and their areas from the spread flow too (single-flow channels run in straight
    # spokes across flat fans); the water table and wetness are smooth at the scale roots reach
    # A channel is where the flow converges: the area alone is reached on any long smooth slope
    # without a valley (a cell's area is its width times the slope's length: 0.3 km2 after 3.3 km
    # of 90 m cells, so a young cone's whole unchannelled flank read as streambank, HAND 0, and the
    # riparian willow took it). So the catchment must also be wider than channelWidthMeters on
    # average along its longest flow path (area / length: a plane gives one cell's width, a cone
    # less, a valley its catchment's width), in metres, the same on any grid
    Lf = _flow_length(order, recv, dist) * cell
    conv = As.ravel() >= wc.get('channelWidthMeters', 0.0) * np.maximum(Lf, cell)
    As /= 1e6
    chan = (((As.ravel() >= wc['channelKm2']) & conv) | lake.ravel())
    hand = _hand(order, recv, fill.ravel().astype(np.float64), chan).reshape(h.shape)
    sig = wc['tableSmoothMeters'] / cell
    hand = nd.gaussian_filter(np.maximum(hand, 0), sig)
    twi = nd.gaussian_filter(twi, sig)
    return As.astype(F), twi.astype(F), hand.astype(F)


# ------------------------------------------------------------------ the whole chain

def simulate(inp, cfg, settings, cell, log=print):
    """inp: height, soil (loose, m), coarse (m), saprolite (m or None),
    water (surface or nan), sea (bool). settings: the landform bake's."""
    h = inp['height'].astype(np.float64)
    sea = inp['sea'].astype(bool)
    water = inp['water']
    lake = np.isfinite(water) & (water > h) & ~sea
    land = ~sea & ~lake
    cl, wc, gc = cfg['climate'], cfg['water'], cfg['ground']
    wind = erode.wind_vector(settings)
    out = {}

    # 1. climate
    T = (cl['seaLevelTemp'] - cl['lapseRate'] * np.maximum(h, 0) / 1000).astype(F)
    rain_rel = erode.rainfall(h, sea, cell, settings).astype(F)
    # rain in mm: maritime rain everywhere, plus the orographic model's share (land mean 1)
    P = F(cl['rainBaseMm']) + rain_rel * F(cl['rainOrographicMm'])
    log('climate: rain')
    fg = fog(h, sea, cell, wind, cl['fog'])
    log('climate: cloud')
    # sun on each slope through the year; with the 3D surface's horizons when given (surface.py:
    # deep ravines and north faces under ridges get less), else from the slope alone
    rad0 = inp.get('radiation')
    if rad0 is None:
        rad0 = radiation(h, cell, cfg['latitude'], cl['radiationSmoothMeters'])
    rad = rad0 * (1 - F(cl['fog']['shade']) * np.clip(fg * 2, 0, 1))
    pet = potential_evaporation(T, P, rad, cl)
    salt = salt_spray(h, sea, cell, wind, cl['salt'])
    wnd = wind_exposure(h, cell, wind, cl['wind'])
    log('climate: sun, salt, wind')

    # 2. water
    area, twi, hand = drainage(h, sea, lake, cell, wc)
    log('water: drainage')
    wet = smoothstep(wc['twiDry'], wc['twiWet'], twi)
    fines = np.maximum(inp['soil'] - inp['coarse'], 0).astype(F)
    coarse = np.asarray(inp['coarse'], F)
    sap = inp.get('saprolite')
    awc = water_store(fines, coarse, sap, wc)
    fogmm = fg * F(cl['fog']['dripMm'])
    supply = P * (1 + F(wc['runon']) * wet) + fogmm
    widx = supply / np.maximum(pet, 1)
    su = cl['summer']
    # groundwater within reach of the roots: the water table's depth
    # (groundwater.py) when the landform bake has one, else the height above
    # the nearest stream; where it seeps out (springs, seep lines) the ground
    # is wet whatever the slope
    table = inp.get('table')
    gw = 1 - smoothstep(wc['groundwaterMeters'][0], wc['groundwaterMeters'][1], hand if table is None else table)
    if inp.get('seep') is not None:
        wet = np.maximum(wet, smoothstep(wc['seepWet'][0], wc['seepWet'][1], inp['seep'])).astype(F)
    sdem = F(su['petShare']) * pet
    ssup = F(su['rainShare']) * P * (1 + F(wc['runon']) * wet) + F(su['fogShare']) * fogmm + awc
    drought = np.clip(1 - ssup / np.maximum(sdem, 1), 0, 1) * (1 - gw)
    # the tide: ground within the tide's reach of sea level, near the open
    # sea (salt water reaches it twice a day): tidal flats, salt marsh, mangal
    td = wc['tide']
    near = nd.distance_transform_edt(~sea) * cell < td['reachMeters']
    tidal = ((1 - smoothstep(td['meters'][0], td['meters'][1], h)) * near * ~sea).astype(F)
    # the waves: the open fetch the nearest shore faces (erode's exposure, raw: ~0.5 on an open
    # windward coast, ~0.15-0.25 on a lee one, ~0.1 and less in a bay). Mangal and its mud need calm
    # water: bays, lagoons, estuaries, behind reefs (none on an open coast, lee or not). The waves
    # break on water shallower than breakDepthMeters (a reef crest): the lagoon behind sees its own fetch
    # (erode.broken_exposure)
    raw = erode.broken_exposure(sea, -h, cell, settings, settings['seafloor'], raw_only=True)
    shr = ~sea & nd.binary_dilation(sea)
    if shr.any():
        _, (iy, ix) = nd.distance_transform_edt(~shr, return_indices=True)
        wave = np.where(sea, raw, raw[iy, ix]).astype(F)
    else:
        wave = np.zeros_like(h, F)
    stage = F(wc['floodStagePerKm2']) * np.maximum(area, 1e-4) ** F(wc['floodStageExponent'])
    flood = (np.clip(1 - hand / stage, 0, 1) * smoothstep(wc['channelKm2'] * 0.5, wc['channelKm2'] * 2, area)).astype(F)
    flood = np.maximum(flood, (lake.astype(F)))

    # 3. ground: bare rock is the volume's answer when given (the same as
    # the colours'), else the landform's own rule on its loose depth
    if inp.get('rock') is not None:
        rock = np.asarray(inp['rock'], F)
    else:
        bl = settings['ground']['bareLoose']
        rock = 1 - smoothstep(bl[0], bl[1], inp['soil'].astype(F))
    hs = nd.gaussian_filter(h, max(gc['slopeSmoothMeters'] / cell / 2, 0.5))
    gy, gx = np.gradient(hs, cell)
    slope = np.hypot(gx, gy).astype(F)
    sl = gc['slide']
    ratio = slope / (F(sl['frictionTan']) * (1 - F(sl['saturationLoss']) * wet))
    disturb = smoothstep(sl['ratio'][0], sl['ratio'][1], ratio) * smoothstep(sl['minFines'] * 0.5, sl['minFines'], fines)

    fields = {'temp': T, 'rain': P, 'fog': fg, 'rad': rad, 'pet': pet, 'water': widx.astype(F), 'drought': drought.astype(F),
              'salt': salt, 'wind': wnd, 'hand': hand, 'area': area, 'wet': wet, 'flood': flood, 'awc': awc.astype(F),
              'fines': fines, 'coarse': (coarse / np.maximum(inp['soil'], 1e-3)).astype(F), 'rock': rock.astype(F),
              'slope': slope, 'disturb': disturb.astype(F), 'tidal': tidal, 'wave': wave}
    out['fields'] = fields
    # the parts of the water balance, so it can be redone where the 3D surface differs (surface.py)
    out['parts'] = {'supply': supply.astype(F), 'summerSupply': (ssup - awc).astype(F), 'gw': gw.astype(F)}
    log('ground')

    # 4. plants, layer by layer
    noise = lambda p, salt: patch_noise(h.shape, cell, p, salt)
    cover, layers = grow(fields, land.astype(F), cfg, noise, log)
    out['cover'] = cover
    out['layers'] = layers
    out['land'] = land
    out['lake'] = lake
    out['saprolite'] = sap
    return out


def water_store(fines, coarse, sap, wc):
    """Plant-available water the ground holds within rooting depth (mm):
    fines hold much, blocks and gravel little, rotted rock some."""
    root = F(wc['rootMeters'])
    fd = np.minimum(fines, root)
    cd = np.minimum(coarse, root - fd)
    awc = fd * wc['awcFinesMmPerM'] + cd * wc['awcCoarseMmPerM']
    if sap is not None:
        awc = awc + np.minimum(np.asarray(sap, F), root - fd - cd) * wc['awcSaproliteMmPerM']
    return awc.astype(F)


def grow(fields, land, cfg, noise, log=print):
    """The plants, layer by layer, on any array of places (a grid or the
    surface's vertices): fields[name] arrays of one shape; land 0..1 (where
    anything can grow); noise(params, salt) -> fixed patchiness of that shape.
    -> (cover {type: array}, layers {layer: {cover, height, dominant}})."""
    pfts = cfg['pfts']
    shape = land.shape
    cover, layers = {}, {}
    light = np.ones(shape, F)
    k = F(cfg['competition'])
    wnd = fields['wind']
    pc = cfg['patch']
    for li, layer in enumerate(cfg['layers']):
        members = [p for p in pfts if p['layer'] == layer]
        suit, score = [], []
        # patchiness of how much grows (ragged edges, glades): where conditions are marginal
        # it moves the edge irregularly, inside a stand it opens a few gaps
        cn = noise({'longestMeters': pc['coverLongestMeters'], 'shortestMeters': pc['coverShortestMeters'],
                    'falloff': pc['falloff']}, 100 + li)
        cover_mod = 1 + F(pc['coverAmount']) * cn
        for p in members:
            s = np.ones(shape, F)
            for var, r in p['env'].items():
                s *= envelope(fields[var], r)
            s *= land
            lr = smoothstep(p['minLight'] * 0.5, p['minLight'], light) if p['minLight'] > 0 else np.ones(shape, F)
            s_l = np.clip(s * lr * cover_mod, 0, 1)
            n = noise(pc, 1 + pfts.index(p))
            suit.append(s_l)
            score.append(np.maximum(s_l * F(p['vigor']) * (1 + F(pc['amount']) * n), 0) ** k)
        tot = sum(score) + F(1e-9)
        layer_cover = np.zeros(shape, F)
        layer_height = np.zeros(shape, F)
        shade = np.zeros(shape, F)
        best, bestv = np.full(shape, 255, np.uint8), np.zeros(shape, F)
        for p, s, sc in zip(members, suit, score):
            c = (sc / tot) * s * F(p['maxCover'])
            cover[p['name']] = c
            layer_cover += c
            hgt = F(p['height']) * (0.5 + 0.5 * s)
            if layer == 'tree':
                hgt *= 1 - 0.6 * wnd
            layer_height += c * hgt
            shade += c * F(p['shadeCast'])
            m = c > bestv
            best[m], bestv[m] = pfts.index(p), c[m]
        layer_cover = np.minimum(layer_cover, 1)
        layers[layer] = {'cover': layer_cover, 'height': layer_height / np.maximum(layer_cover, 1e-6), 'dominant': best}
        light = light * (1 - np.minimum(shade, 1)) if layer == 'tree' else light * (1 - F(cfg['shrubShade']) * layer_cover)
        log(f'plants: {layer} layer')
    return cover, layers


def visible_cover(cover, layers_of, layer_order):
    """Share of the ground the plants hide, seen from above (trees over shrubs over the ground layer)."""
    seen = None
    for L in layer_order:
        lc = sum(c for t, c in cover.items() if layers_of[t] == L)
        lc = np.minimum(lc, 1)
        seen = lc if seen is None else seen + (1 - seen) * lc
    return seen
