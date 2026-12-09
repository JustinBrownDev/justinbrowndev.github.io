"""Process settings shared by the bake scripts.

background(): run at below-normal priority (Windows; nice on others), so a
bake can use every core without making the machine's interactive programs
(terminals, the browser) hang; worker processes started afterwards inherit
it. Set ISLAND_PRIORITY=normal to skip. Also makes stdout/stderr line
buffered, so a log redirected to a file shows progress while it runs.
"""
import os, sys


def work(*parts):
    """Scratch space for experiments and labs (bakes' variants, lab outputs,
    caches): $ISLAND_WORK, else tools/island/work (git-ignored)."""
    root = os.environ.get('ISLAND_WORK') or os.path.join(os.path.dirname(os.path.abspath(__file__)), 'work')
    return os.path.join(root, *parts)



def background():
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(line_buffering=True)
        except Exception:
            pass
    if os.environ.get('ISLAND_PRIORITY', '').lower() == 'normal':
        return
    try:
        if os.name == 'nt':
            import ctypes
            BELOW_NORMAL_PRIORITY_CLASS = 0x00004000
            k = ctypes.windll.kernel32
            k.GetCurrentProcess.restype = ctypes.c_void_p   # a pseudo-handle (-1): as an int it gets truncated
            k.SetPriorityClass.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
            k.SetPriorityClass(k.GetCurrentProcess(), BELOW_NORMAL_PRIORITY_CLASS)
        else:
            os.nice(5)
    except Exception:
        pass
