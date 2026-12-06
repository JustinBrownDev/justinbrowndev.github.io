"""Bake several variants of the settings side by side (quick bakes, in
parallel) and compare their metrics. For tuning; writes only under the scratch disk (S:/jweb-island/exp, else out/exp).

  python tools/island/experiment.py NAME "key=json key=json" [NAME "..."] ...
  python tools/island/experiment.py --full NAME "..."     (all evolution levels)

Each variant bakes to <scratch>/<NAME>/ (with its relief.png), is checked with
check.py, and the key numbers are printed in one table. A variant with no
overrides ("") is the current island.json.
"""
import argparse, json, os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
# Scratch for bakes that are not the promoted island (home/HANDOFF.md, "Disks"): the S: drive when
# present (ISLAND_SCRATCH overrides), else out/exp
SCRATCH = os.environ.get('ISLAND_SCRATCH') or ('S:/jweb-island/exp' if os.path.isdir('S:/jweb-island/exp') else os.path.join(HERE, 'out', 'exp'))


def run(name, sets, full):
    out = os.path.join(SCRATCH, name)
    os.makedirs(out, exist_ok=True)
    cmd = [sys.executable, os.path.join(HERE, 'bake-heightmap.py'), '--out', out]
    if not full:
        cmd.append('--quick')
    for kv in sets.split():
        cmd += ['--set', kv]
    log = open(os.path.join(out, 'bake.log'), 'w')
    if subprocess.call(cmd, stdout=log, stderr=subprocess.STDOUT):
        return name, None
    subprocess.call([sys.executable, os.path.join(HERE, 'check.py'), '--out', out],
                    stdout=open(os.path.join(out, 'check.log'), 'w'), stderr=subprocess.STDOUT)
    return name, json.load(open(os.path.join(out, 'metrics.json')))


def main():
    import procutil
    procutil.background()   # below-normal priority, line-buffered logs
    ap = argparse.ArgumentParser()
    ap.add_argument('--full', action='store_true')
    ap.add_argument('pairs', nargs='+')
    a = ap.parse_args()
    if len(a.pairs) % 2:
        raise SystemExit('give NAME "overrides" pairs')
    jobs = list(zip(a.pairs[::2], a.pairs[1::2]))
    with ThreadPoolExecutor(len(jobs)) as ex:
        results = list(ex.map(lambda j: run(j[0], j[1], a.full), jobs))
    print(f"{'variant':<14} {'top':>6} {'>800km2':>8} {'>30deg@800+':>11} {'relief800+':>10} {'lowFlat':>7} {'spine saddles':>16} {'rivers':>7} fails")
    for name, M in results:
        if M is None:
            print(f'{name:<14} bake failed (see {os.path.join(SCRATCH, name)}/bake.log)'); continue
        hi = [d for d in M['drama'] if d['band'][0] >= 800]
        km2 = sum(d['km2'] for d in hi)
        steep = sum(d['over30deg'] * d['km2'] for d in hi) / max(km2, 1e-9)
        rel = max((d['reliefP50P90'][0] for d in hi), default=0)
        sad = '/'.join(f"{s['saddle']:.0f}" for s in M['spine'])
        print(f"{name:<14} {M['shape']['maxHeight']:>6.0f} {km2:>8.1f} {steep*100:>10.1f}% {rel:>10.0f} "
              f"{M['lowland']['flatShare']*100:>6.0f}% {sad:>16} {M['rivers']['count']:>7} {len(M['failures'])}")


if __name__ == '__main__':
    main()
