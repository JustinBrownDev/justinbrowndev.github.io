"""A compose run as a bake command: the pick's recipe carried to bake-heightmap.py (no bake is started here).

  python diag/tobake.py diag/compose/SPEC.json RUN [--levels=240:1050,120:200,60:70,30:30] [--out=DIR] [--farload]

RUN: a run's name or its start (s7). The isle lab is the bake's evolution with: no drawing, construction on, the
far load off, frames off, and ONE level of LAB_CELL x LAB_STEPS (or LAB_LEVELS). This prints the same settings as
`--set` (base, then the run's: the last value wins, as in the lab) plus those four, and the levels: --levels, or by
default the run's own levels followed by nothing finer (the lab's run exactly, as a bake). The levels' steps must
sum to the run's (the volcanoes' clocks, the sea's record and each kyrPerStep count the total): checked. Keys that
island.json does not have are listed: the bake refuses them (`--set: no setting`), the lab may have added them.
What the lab does not do and the bake does after the evolution: the full-resolution steps, the volume, the mesh.
--farload: leave the far load as island.json has it (the lab turns it off).
--state=PATH: the bake takes up the pick's own coarse run from a saved state (erode.evolve ISLAND_STATE_LOAD; made by the
lab with ISLAND_STATE_SAVE and LAB_LEVELS='240:N,240:M'): adds world.labStart, trims the map's width so the bake's
coarse grids are the lab's (the lab's columns x 2 at the next level), and prints the variable before the command. The
first level of --levels must be the saved one."""
import os, sys, json

HERE = os.path.dirname(os.path.abspath(__file__))

if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    opt = dict(a[2:].split('=', 1) if '=' in a else (a[2:], '1') for a in sys.argv[1:] if a.startswith('--'))
    spec = json.load(open(args[0]))
    if spec.get('lab') != 'isle':
        raise SystemExit('tobake: only the isle lab is the bake\'s evolution')
    runs = [r for r in spec['runs'] if r['name'] == args[1] or r['name'].startswith(args[1] + '-')]
    if len(runs) != 1:
        raise SystemExit(f"tobake: {len(runs)} runs match {args[1]}: " + ', '.join(r['name'] for r in spec['runs']))
    r = runs[0]
    env = r.get('env', {})
    known = {'LAB_STEPS', 'LAB_CELL', 'LAB_SNAP', 'LAB_LEVELS', 'LAB_LOG', 'LAB_FARLOAD'}
    odd = sorted(set(env) - known)
    steps = int(env.get('LAB_STEPS', 900))
    own = env.get('LAB_LEVELS') or f"{float(env.get('LAB_CELL', 240)):g}:{steps}"
    lv = [(float(a.split(':')[0]), int(a.split(':')[1])) for a in opt.get('levels', own).split(',')]
    own_total = sum(int(a.split(':')[1]) for a in own.split(','))
    total = sum(k for _, k in lv)
    sets = {}
    for kv in spec.get('base', []) + r.get('set', []):
        k, v = kv.split('=', 1)
        sets.pop(k, None)
        sets[k] = v
    sets['drawing'] = 'null'
    sets['frames'] = 'null'
    sets['construction.enabled'] = 'true'
    if 'farload' not in opt and env.get('LAB_FARLOAD') != '1':
        sets['farLoad.enabled'] = 'false'
    if 'state' in opt:
        sets['world.labStart'] = 'true'
        km = json.loads(sets.get('world.mapKm', json.dumps(json.load(open(os.path.join(os.path.dirname(HERE), 'island.json')))['world']['mapKm'])))
        n = int(km[0] * 1000 / lv[0][0])                          # the lab's columns at its cell
        ok = None
        for px in range(int(round(km[0] * 4)), 0, -1):           # world_frame: 250 m pixels; the full grid 15 m; the erosion grid every 2nd
            w30 = -(-int(round(px * 250 / 15)) // 2)
            if -(-w30 // int(lv[0][0] / 30)) == n:
                ok = px
                break
        if ok is None:
            raise SystemExit('tobake: no map width gives the lab\'s coarse grid')
        sets['world.mapKm'] = json.dumps([ok * 0.25, km[1]])
        rows = int(km[1] * 1000 / lv[0][0])
        if -(-(-(-int(round(km[1] * 4 * 250 / 15)) // 2)) // int(lv[0][0] / 30)) != rows:
            raise SystemExit('tobake: the map\'s height does not give the lab\'s rows')
    sets['evolution'] = json.dumps([{'meters': m, 'steps': k} for m, k in lv], separators=(',', ':'))
    cfg = json.load(open(os.path.join(os.path.dirname(HERE), 'island.json')))
    missing = []
    for k in sets:
        d = cfg
        for p in k.split('.'):
            if not isinstance(d, dict) or p not in d:
                missing.append(k)
                break
            d = d[p]
    q = lambda s: "'" + s.replace("'", "'\\''") + "'"
    print(f"# {os.path.basename(args[0])} {r['name']}: {own_total} steps in the lab ({own}); the bake's levels " + ', '.join(f'{m:g} m x {k}' for m, k in lv) + f' = {total} steps')
    if total != own_total:
        print(f'# WARNING: the levels sum to {total} steps, the run had {own_total}: the clocks (volcanoes, sea record, kyrPerStep) will not match the pick')
    if lv[0][0] != float(own.split(',')[0].split(':')[0]):
        print(f"# NOTE: the first level is {lv[0][0]:g} m, the pick was composed at {own.split(',')[0].split(':')[0]} m")
    for k in missing:
        print(f'# MISSING in island.json (the bake will refuse it; add the key there first): {k}')
    for k in odd:
        print(f'# NOT CARRIED (a lab lever with no bake setting): {k}={env[k]}')
    print((f"ISLAND_STATE_LOAD={q(opt['state'])} " if 'state' in opt else '') + 'python bake-heightmap.py' + (f" --out {q(opt['out'])}" if 'out' in opt else '') + ' \\\n  ' + ' \\\n  '.join('--set ' + q(f'{k}={v}') for k, v in sets.items()))
