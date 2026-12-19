// What the machine affords. The page is built in layers of cost: the base (the ground in
// levels of detail with the forest as its canopy skin, the sea: the whole island at a
// bounded number of triangles and a cheap shader) and, on top, what is only worth drawing
// when frames are to spare (single crowns, the close-up trees and shrubs, the crowns'
// shadows on the ground, a finer picture). This watches the frames and moves one level
// at a time between them, so the island turns and flies smoothly on anything, and looks
// as good as the machine can hold.
//
// Down: when a share of the last frames each took longer than a display frame and a half
// (at 60 Hz or the display's own rate, whichever is slower). At the lowest level the
// picture itself is drawn smaller (renderScale) until the frames hold.
// Up: after a quiet while; if the step up brings slow frames at once it is taken back and
// the wait doubles (so a machine at its limit settles instead of hunting). The level
// reached is remembered for the next visit.
// ?quality=N in the page's address fixes the level (no watching); ?quality=auto forgets the remembered one.

export const BUDGET_DEFAULTS = Object.freeze({
    // from the least the page shows to everything. renderScale: the picture's pixels per screen pixel (times the
    // screen's own ratio, capped at maxPixelRatio); pixelError: ground.js (the ground's triangles); crowns: how many
    // of the forest's rings of crown cards; trees, shrubs: the close-up plants; shadows: the crowns' on the ground;
    // skinMeters: where the canopy skin takes over from the crowns (terrain.js); light: the ground's light shading (terrain.js quality.light)
    levels: [
        { name: 'base', light: true, renderScale: 0.75, maxPixelRatio: 1, pixelError: 3, crowns: 0, trees: false, shrubs: false, shadows: false, skinMeters: [120, 420] },
        { name: 'base, full picture', light: true, renderScale: 1, maxPixelRatio: 1, pixelError: 2.5, crowns: 0, trees: false, shrubs: false, shadows: false, skinMeters: [120, 420] },
        { name: 'crowns', renderScale: 1, maxPixelRatio: 1, pixelError: 2, crowns: 2, trees: false, shrubs: false, shadows: false, skinMeters: [600, 1250] },
        { name: 'trees', renderScale: 1, maxPixelRatio: 1.5, pixelError: 2, crowns: 4, trees: true, shrubs: true, shadows: false, skinMeters: [1200, 2600] },
        { name: 'everything', renderScale: 1, maxPixelRatio: 2, pixelError: 2, crowns: 4, trees: true, shrubs: true, shadows: true, skinMeters: [1200, 2600] },
    ],
    windowFrames: 40,       // frames looked at together
    slowShare: 0.25,        // down, when this share of them were slow
    slowFrames: 1.6,        // slow: longer than this many display frames
    minScale: 0.35,         // at the lowest level the picture shrinks to this share at most (by scaleStep a time)
    scaleStep: 0.85,
    upSeconds: 5,           // up, after this long without a slow window ...
    upSecondsMax: 160,      // ... doubling each time a step up had to be taken back, to this
    settleSeconds: 2.5,     // a step up is judged over this long; nothing is judged this long after the page starts
    storageKey: 'island.quality',
});

// apply(level, renderScale): called with a level's settings whenever they change.
export function createBudget({ apply, softwareRenderer = false, overrides = {} }) {
    const cfg = { ...BUDGET_DEFAULTS, ...overrides };
    const q = typeof location !== 'undefined' ? new URLSearchParams(location.search).get('quality') : null;
    const fixed = q !== null && q !== 'auto' && Number.isFinite(+q);
    const top = cfg.levels.length - 1;
    let level = top, scale = 1;
    try {
        const saved = JSON.parse((q === 'auto' ? null : localStorage.getItem(cfg.storageKey)) ?? 'null');
        if (saved && Number.isFinite(saved.level)) { level = Math.min(top, Math.max(0, saved.level)); scale = Math.min(1, Math.max(cfg.minScale, saved.scale ?? 1)); }
        else if (softwareRenderer) level = 0;   // no GPU: start from the base and see what holds
    } catch { /* no storage: start from the top */ }
    if (fixed) { level = Math.min(top, Math.max(0, Math.round(+q))); scale = 1; }
    const set = () => apply(cfg.levels[level], cfg.levels[level].renderScale * (level === 0 ? scale : 1));
    const save = () => { try { localStorage.setItem(cfg.storageKey, JSON.stringify({ level, scale })); } catch { /* fine */ } };
    set();

    const times = new Float32Array(cfg.windowFrames);
    let n = 0, period = 1000 / 60, age = 0, quiet = 0, wait = cfg.upSeconds, trial = -1, changes = 0;
    // one frame took dt milliseconds (as the display showed it: the time between two frames)
    function frame(dt) {
        if (fixed || !(dt > 0) || dt > 400) return;   // (a hidden tab, a debugger: not the machine's speed)
        age += dt / 1000;
        if (age < cfg.settleSeconds) return;
        times[n++] = dt;
        if (n < cfg.windowFrames) return;
        n = 0;
        const sorted = Array.from(times).sort((a, b) => a - b);
        // the display's frame: the shortest this page has kept up (a 144 Hz screen is held to 60: smooth is the aim)
        period = Math.max(1000 / 60, Math.min(period, sorted[Math.floor(0.1 * sorted.length)]));
        const limit = cfg.slowFrames * period;
        let slow = 0;
        for (const t of sorted) if (t > limit) slow++;
        const window = sorted.reduce((a, b) => a + b, 0) / 1000;
        if (slow / sorted.length >= cfg.slowShare) {
            if (trial >= 0 && age - trial < cfg.settleSeconds + window) wait = Math.min(cfg.upSecondsMax, wait * 2);   // the step up was too much
            trial = -1;
            quiet = 0;
            if (level > 0) level--;
            else if (scale > cfg.minScale) scale = Math.max(cfg.minScale, scale * cfg.scaleStep);
            else return;
            changes++; set(); save();
        } else {
            quiet += window;
            if (trial >= 0 && age - trial >= cfg.settleSeconds + window) { trial = -1; wait = cfg.upSeconds; save(); }   // it held
            if (quiet >= wait && (level < top || scale < 1)) {
                if (level === 0 && scale < 1) scale = Math.min(1, scale / cfg.scaleStep); else level++;
                trial = age; quiet = 0; changes++; set();
            }
        }
    }
    return {
        frame, config: cfg,
        get level() { return level; }, get name() { return cfg.levels[level].name; }, get scale() { return scale; },
        get fixed() { return fixed; }, get changes() { return changes; },
        set(l) { level = Math.min(top, Math.max(0, l)); set(); },
    };
}
