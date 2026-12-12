"""Compose islands in the stage lab, many at once, and report them as text.

  python diag/compose.py diag/compose/SPEC.json [workers]

SPEC: {"lab": "stage" (default; any labs.py lab that writes lab-LAB.npz with height and cell), "base": ["key=json", ...], "runs": [{"name": "u1", "set": ["key=json", ...], "env": {"LAB_STEPS": "1800"}}, ...]}
Each run is `labs.py stage` (the island by construction alone, ~10 min a run on one core) with base + its own
settings, in $ISLAND_WORK/exp/compose/SPEC/NAME. Then, per run: the lab's own lines (ages, each volcano's stage),
the form (lowland, peaks by prominence) with the island as text, and the fine texture. All of it is printed and
written to $ISLAND_WORK/exp/compose/SPEC/report.txt: a report that travels as text.
"""
import os, sys, json, subprocess, time
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'measure'))
sys.path.insert(0, HERE)


def one(root, base, r, lab='stage'):
    d = os.path.join(root, r['name'])
    os.makedirs(d, exist_ok=True)
    env = dict(os.environ, LAB_NOTE=f"compose: {r['name']}", **{k: str(v) for k, v in r.get('env', {}).items()})
    t0 = time.time()
    with open(os.path.join(d, 'run.log'), 'w') as f:
        rc = subprocess.call([sys.executable, os.path.join(HERE, 'labs.py'), lab] + base + r.get('set', []), cwd=d, env=env, stdout=f, stderr=subprocess.STDOUT)
    return r['name'], rc, time.time() - t0


if __name__ == '__main__':
    spec = json.load(open(sys.argv[1]))
    workers = int(sys.argv[2]) if len(sys.argv) > 2 else max(1, (os.cpu_count() or 2) // 2)
    tag = os.path.splitext(os.path.basename(sys.argv[1]))[0]
    root = os.path.join(os.environ.get('ISLAND_WORK', 'work'), 'exp', 'compose', tag)
    os.makedirs(root, exist_ok=True)
    lab = spec.get('lab', 'stage')
    t0 = time.time()
    with ThreadPoolExecutor(workers) as ex:
        done = list(ex.map(lambda r: one(root, spec.get('base', []), r, lab), spec['runs']))
    import form, texture
    out = [f'compose {tag}: {len(done)} runs, {workers} at a time, {time.time() - t0:.0f} s; base ' + ' '.join(spec.get('base', []))]
    for r, (name, rc, dt) in zip(spec['runs'], done):
        d = os.path.join(root, name)
        out.append('')
        out.append(f"== {name} ({dt:.0f} s, rc {rc}): " + ' '.join(r.get('set', [])) + (' ' + json.dumps(r['env']) if r.get('env') else ''))
        log = open(os.path.join(d, 'run.log')).read().splitlines()
        npz = os.path.join(d, f'lab-{lab}.npz')
        if rc or not os.path.exists(npz):
            out += log[-12:]
            continue
        if lab != 'stage':                          # another lab: its own lines, then the coast's shape and the island as text
            import coastshape
            out += [l for l in log if not l.startswith(('Traceback', 'ledger'))][-14:]
            h, c = coastshape.load(npz)
            o = coastshape.measure(h, c)
            out.append(f"  coast: land {o['land']:.0f} km2, top {o['top']:.0f} m; bays {o['bay_share']*100:.2f}%, {o['bay_n']:.1f} /100 km, reach p50/p90 {o['reach'][0]:.0f}/{o['reach'][1]:.0f} m; shore x{o['shore']:.2f}; "
                       f"floors {o['floor_km2']:.1f} km2 = {o['floor_share']*100:.2f}%; cliff p10/p50/p90 {o['cliff'][0]:.0f}/{o['cliff'][1]:.0f}/{o['cliff'][2]:.0f} m, cut {o['cut']*100:.0f}%, mouth {o['mouth']*100:.0f}%; turn {o['turn']:.1f} /100 km")
            import macro
            out.append('  macro: ' + ' '.join(macro.line('', macro.measure(h, c)).split()))
            import giants
            g = giants.measure(h, c)
            if g:
                out.append(f"  giants: {g['n']:.1f} valleys /100 km2; volume in top 1 / 3 {g['top1']*100:.0f}% / {g['top3']*100:.0f}%; three largest " + '/'.join(f'{x:.0f}' for x in g['area']) +
                           f" km2, depth p90 {g['depth']:.0f} m, width {g['width']:.0f} m, depth/width {g['depth']/max(g['width'],1):.2f}, walls p50/p90 {g['wall'][0]:.0f}/{g['wall'][1]:.0f} deg, flat floor {g['floor']*100:.0f}%")
            out.append(form.ascii_map(*form.load(npz), km=1.0))
            continue
        out += [l for l in log if l.startswith(('stage:', '  land', '  volcano'))]
        h, c = form.load(npz)
        import numpy as np
        from scipy import ndimage as nd
        land = h > 0
        top = h.max()
        q = np.percentile(h[land], [25, 50, 75]) / top
        pr = form.prominences(np.where(land, h, 0.0))
        k = int(15000 / c)
        mx = nd.maximum_filter(h, footprint=np.hypot(*np.mgrid[-k:k + 1, -k:k + 1]) <= k)
        coast = land & (h < 100)
        out.append(f'  form: land {land.sum() * c * c / 1e6:.0f} km2, top {top:.0f} m; under 100 m {(h[land] < 100).mean():.0%}, under 300 m {(h[land] < 300).mean():.0%}, under top/5 {(h[land] < top / 5).mean():.0%}; '
                   f'hyps {q[0]:.2f}/{q[1]:.2f}/{q[2]:.2f}; sea view {mx[coast].mean():.0f} m; peaks (prominence) ' + ', '.join(f'{a:.0f} ({p:.0f})' for a, p in pr[:8]))
        ht, ct, mt = texture.load(npz)
        km2, b, cones, ch, sl = texture.measure(ht, ct, mt)
        out.append(f'  texture above 300 m: band p50/p90 {b[0]:.1f}/{b[1]:.1f} m, cones {cones:.1f} /100 km2 (p50 {ch:.0f} m), slope p50 {sl:.1f} deg')
        out.append(form.ascii_map(h, c))
    txt = '\n'.join(out)
    open(os.path.join(root, 'report.txt'), 'w').write(txt + '\n')
    print(txt)
    try:                                              # the batch as one picture (plan + skyline), for whoever can look
        import composesheet
        print(composesheet.sheet(root, os.path.join(root, 'sheet.png'), [r['name'] for r in spec['runs'] if os.path.exists(os.path.join(root, r['name'], f'lab-{lab}.npz'))], lab))
    except Exception as e:
        print('sheet:', e)
