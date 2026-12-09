"""The lab ledger: every lab run recorded in one place (home/LABS.md on
master, "Results", is the readable summary; this is the record).

A lab calls `ledger.start(NAME)` first thing. When it exits, one JSON file
goes to `diag/ledger/runs/` (committed with the code; one file per run, so
two machines never conflict on a merge) holding: when, which machine, the
lab, the commit and the files changed beside it, a hash of island.json and
ecology.json as they stood, its overrides and LAB_* environment, LAB_NOTE
(why it was run), wall time, peak memory, how it ended, the metrics it
recorded (`ledger.metric(key, value)`) and everything it printed. Pictures
it wrote in the working directory are copied to `diag/ledger/png/` (local,
not committed: their path is in the record).

  python diag/ledger.py [--lab NAME] [--last N]   list runs, oldest first
  python diag/ledger.py show ID                   one run in full (ID: any unique part)
  python diag/ledger.py diff ID                   the uncommitted code it ran with
  python diag/ledger.py note ID TEXT              add a verdict to a run
  python diag/ledger.py md [--lab NAME]           the runs as a markdown table (for LABS.md)

LAB_LEDGER=0 turns recording off (a throwaway run); LAB_NOTE="..." says why
a run was made.
"""
import atexit, datetime, glob, hashlib, io, json, os, shutil, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
ISL = os.path.normpath(os.path.join(HERE, '..'))
DIR = os.path.join(HERE, 'ledger')
RUNS = os.path.join(DIR, 'runs')
PNG = os.path.join(DIR, 'png')

_run = None


class _Tee(io.TextIOBase):
    def __init__(self, inner, buf):
        self.inner, self.buf = inner, buf

    def write(self, s):
        self.buf.append(s)
        return self.inner.write(s)

    def flush(self):
        self.inner.flush()

    def reconfigure(self, **kw):
        return self.inner.reconfigure(**kw)

    @property
    def encoding(self):
        return self.inner.encoding

    def isatty(self):
        return self.inner.isatty()

    def fileno(self):
        return self.inner.fileno()


def _git(*args):
    try:
        return subprocess.run(['git', '-C', ISL, *args], capture_output=True, text=True, timeout=20).stdout.rstrip()
    except Exception:
        return ''


def _hash(path):
    try:
        return hashlib.sha1(open(path, 'rb').read()).hexdigest()[:10]
    except OSError:
        return None


def _peak_mb():
    try:
        import psutil
        mi = psutil.Process().memory_info()
        return round(getattr(mi, 'peak_wset', getattr(mi, 'rss', 0)) / 2 ** 20)
    except Exception:
        try:
            import resource
            return round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024)
        except Exception:
            return None


def _where(p):
    """A path as the record keeps it: relative to the repo, or to the work root
    ($ISLAND_WORK, written $WORK), else only its last two parts: no machine's
    drives or user folders in a record."""
    p = os.path.abspath(p)
    repo = os.path.dirname(os.path.dirname(ISL))
    work = os.path.abspath(os.environ.get('ISLAND_WORK') or os.path.join(ISL, 'work'))
    for root, tag in ((work, '$WORK'), (repo, '')):
        try:
            r = os.path.relpath(p, root)
        except ValueError:
            continue
        if not r.startswith('..'):
            return (tag + '/' + r if tag else r).replace(os.sep, '/')
    return '.../' + '/'.join(p.replace(os.sep, '/').rstrip('/').split('/')[-2:])


def start(name, args=None, outdir=None):
    """Record this run (call once, first thing in a lab's main). outdir: where
    it writes its pictures, if not the working directory."""
    global _run
    if _run is not None or os.environ.get('LAB_LEDGER', '1') == '0':
        return
    now = datetime.datetime.now()
    host = os.environ.get('LAB_HOST', 'lab')   # a label, not the machine's name (set it to tell machines apart)
    _run = {
        'id': f"{now:%Y%m%d-%H%M%S}-{host.lower()}-{name}",
        'lab': name,
        'when': now.isoformat(timespec='seconds'),
        'host': host,
        'commit': _git('rev-parse', '--short', 'HEAD').strip(),
        'branch': _git('rev-parse', '--abbrev-ref', 'HEAD').strip(),
        'changed': [l[3:] for l in _git('status', '--porcelain', '--', '.').splitlines() if l and not l[3:].startswith('tools/island/diag/ledger/')],
        'diff': _git('diff', 'HEAD', '--', '.', ':!diag/ledger')[:200000],   # the uncommitted code, so a dirty run can be reproduced
        'island_json': _hash(os.path.join(ISL, 'island.json')),
        'ecology_json': _hash(os.path.join(ISL, 'ecology.json')),
        'args': list(sys.argv[2:] if args is None else args),
        'env': {k: v for k, v in sorted(os.environ.items()) if k.startswith('LAB_') and k not in ('LAB_NOTE', 'LAB_LEDGER')},
        'note': os.environ.get('LAB_NOTE', ''),
        'cwd': _where(os.getcwd()),
        'outdir': _where(outdir or os.getcwd()),
        'metrics': {},
        'status': 'ok',
    }
    _run['_t0'] = time.time()
    _run['_outdir'] = os.path.abspath(outdir or os.getcwd())
    _run['_out'] = []
    sys.stdout = _Tee(sys.stdout, _run['_out'])
    hook = sys.excepthook

    def _except(t, v, tb):
        if _run is not None:
            _run['status'] = f'error: {t.__name__}: {v}'
        hook(t, v, tb)
    sys.excepthook = _except
    atexit.register(_finish)


def metric(key, value):
    """A headline number of the run, for comparing runs (any JSON value)."""
    if _run is None:
        return
    if hasattr(value, 'item'):
        value = value.item()
    elif isinstance(value, (list, tuple)):
        value = [v.item() if hasattr(v, 'item') else v for v in value]
    if isinstance(value, float):
        value = round(value, 4)
    _run['metrics'][key] = value


def _finish():
    global _run
    r, _run = _run, None
    if r is None:
        return
    if isinstance(sys.stdout, _Tee):
        sys.stdout = sys.stdout.inner
    t0 = r.pop('_t0')
    outdir = r.pop('_outdir')
    r['seconds'] = round(time.time() - t0, 1)
    r['peak_mb'] = _peak_mb()
    out = ''.join(r.pop('_out'))
    r['output'] = out[-20000:]
    # runs started in the same second (parallel variants) get the same id: claim a free one, first come first
    # served (2026-12-07: three talus variants wrote one record)
    os.makedirs(RUNS, exist_ok=True)
    base_id, k = r['id'], 1
    while True:
        try:
            fd = os.open(os.path.join(RUNS, r['id'] + '.json'), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.close(fd)
            break
        except FileExistsError:
            k += 1
            r['id'] = f'{base_id}-{k}'
    pics = []
    for p in sorted(glob.glob(os.path.join(outdir, '*.png'))):
        if os.path.getmtime(p) >= t0 - 1:
            os.makedirs(PNG, exist_ok=True)
            dst = os.path.join(PNG, f"{r['id']}-{os.path.basename(p)}")
            try:
                shutil.copyfile(p, dst)
                pics.append(_where(dst))
            except OSError:
                pass
    r['pictures'] = pics
    path = os.path.join(RUNS, r['id'] + '.json')
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(r, f, indent=1, ensure_ascii=False)
    print(f'ledger: {os.path.relpath(path, ISL)}', file=sys.stderr)


# ------------------------------------------------------------------ reading

def runs(lab=None):
    out = []
    for p in sorted(glob.glob(os.path.join(RUNS, '*.json'))):
        r = json.load(open(p, encoding='utf-8'))
        r['_path'] = p
        if lab is None or r.get('lab') == lab:
            out.append(r)
    return out


def _find(part):
    hit = [r for r in runs() if part in r['id']]
    if len(hit) != 1:
        sys.exit(f'{len(hit)} runs match {part!r}')
    return hit[0]


def _short(r):
    ov = ' '.join(r.get('args', []) + [f'{k}={v}' for k, v in r.get('env', {}).items()])
    m = ', '.join(f'{k} {v}' for k, v in r.get('metrics', {}).items())
    return ov, m


def main(argv):
    lab = None
    last = None
    if '--lab' in argv:
        i = argv.index('--lab'); lab = argv[i + 1]; del argv[i:i + 2]
    if '--last' in argv:
        i = argv.index('--last'); last = int(argv[i + 1]); del argv[i:i + 2]
    if argv and argv[0] == 'show':
        r = _find(argv[1]); r.pop('_path')
        out = r.pop('output', '')
        if r.get('diff'):
            r['diff'] = f"{len(r['diff'].splitlines())} lines (python diag/ledger.py diff ID)"

        print(json.dumps(r, indent=1, ensure_ascii=False)); print('--- output'); print(out)
        return
    if argv and argv[0] == 'diff':
        print(_find(argv[1]).get('diff', ''))
        return
    if argv and argv[0] == 'note':
        r = _find(argv[1]); p = r.pop('_path')
        r.setdefault('verdicts', []).append({'when': datetime.datetime.now().isoformat(timespec='seconds'), 'text': ' '.join(argv[2:])})
        json.dump(r, open(p, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
        print('noted', r['id'])
        return
    rs = runs(lab)
    if last:
        rs = rs[-last:]
    if argv and argv[0] == 'md':
        print('| Run | Lab | Commit | Overrides | Metrics | Note / verdict |')
        print('|---|---|---|---|---|---|')
        for r in rs:
            ov, m = _short(r)
            v = '; '.join([r.get('note', '')] + [x['text'] for x in r.get('verdicts', [])]).strip('; ')
            print(f"| {r['id'][:15]} {r['host']} | {r['lab']} | {r['commit']}{'*' if r.get('changed') else ''} | {ov} | {m} | {v} |")
        return
    for r in rs:
        ov, m = _short(r)
        st = '' if r.get('status') == 'ok' else f" [{r.get('status')}]"
        print(f"{r['id']}  {r['commit']}{'*' if r.get('changed') else ''}  {r.get('seconds', 0):.0f}s {r.get('peak_mb')}MB{st}")
        if ov: print(f'    set  {ov}')
        if r.get('note'): print(f"    why  {r['note']}")
        if m: print(f'    got  {m}')
        for v in r.get('verdicts', []): print(f"    said {v['text']}")


if __name__ == '__main__':
    main(sys.argv[1:])
