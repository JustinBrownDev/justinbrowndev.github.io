// The tree suite: one tree of each kind, built the way the plant is built.
//
// Not a look: a construction. Each kind is a real species' architecture, written as numbers: how many stems, how
// each order of branch leaves its parent (where along it, how often, how many at a node, turned how far round from
// the last node, at what angle, how long, bending up or down), and its leaves as literal triangles of the leaf's
// own outline, set on the twigs in the plant's own leaf arrangement (alternate spiral, opposite pairs, whorls of
// three, needles in bundles of three, leaflets in pairs along a frond). No budget here: this is the truth the
// coarser levels will be reduced from, checkpoint by checkpoint, out to one pixel = one grove.
//
// One world, no randomness: every number a tree needs beyond its species comes from a seeded counter hash.
//
//   build(kind, seed) -> { positions, colors (sRGB 0..1), leaf (per vertex: 1 leaf, 0 wood), height, stats, focus,
//                          axisOf (per triangle: the axis it is drawn for, -1 none), axes ([order, radius, length, prop root] each) }
//
// The species (Macaronesian, as the island's types; two waterside analogues):
//   laurel       Laurus novocanariensis   several stems, ascending limbs, alternate glossy lance-elliptic leaves
//   heath        Erica arborea            many upright leaders from a burl, needle leaves in whorls of three
//   pine         Pinus canariensis        one straight stem, yearly whorls of limbs, needles 25 cm in threes
//   thermophile  Olea cerasiformis        short gnarled stem forking low, opposite narrow grey-green leaves
//   palm         Phoenix canariensis      unbranched column, a spiral of pinnate fronds, leaflets in pairs
//   willow       Salix canariensis        a few stems, long whippy shoots, alternate lance leaves
//   mangrove     Rhizophora mangle        stem held up on arching prop roots, opposite leathery leaves at twig ends
// The bake's shrub and ground types, by the same construction (FLORA.md "Shrubs and the ground layer"):
//   spurge       Euphorbia balsamifera    thick stems forking at their ends, a rosette of leaves at each tip
//   saltscrub    Schizogyne sericea       many stems from the base, narrow silky leaves
//   cistus       Cistus monspeliensis     branches and leaves in opposite pairs
//   broom        Spartocytisus supranubius  a hemisphere of green rods (the shoots are the leaves)
//   grass        Hyparrhenia hirta        a tussock of tillers, long arching blades
//   herb         Ranunculus cortusifolius a rosette of round leaves on long stalks
//   fern         Woodwardia radicans      a rosette of arching fronds, pinnae in pairs
//   reed         Arundo donax             a clump of canes, leaves in two ranks
//   moss         Polytrichum juniperinum  a cushion of leafy shoots
//   lichen       Stereocaulon vulcani     a tuft of forking stalks crusted with granules

const DEG = Math.PI / 180, UP = [0, 1, 0];
const add = (a, b) => [a[0] + b[0], a[1] + b[1], a[2] + b[2]];
const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const mul = (a, s) => [a[0] * s, a[1] * s, a[2] * s];
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const len = (a) => Math.hypot(a[0], a[1], a[2]);
const norm = (a) => { const l = len(a) || 1; return [a[0] / l, a[1] / l, a[2] / l]; };
const perp = (d) => norm(cross(d, Math.abs(d[1]) < 0.9 ? UP : [1, 0, 0]));
const hex = (h) => [parseInt(h.slice(0, 2), 16) / 255, parseInt(h.slice(2, 4), 16) / 255, parseInt(h.slice(4, 6), 16) / 255];
function counter(seed) {   // a seeded counter hash: the n-th number of a tree is always the same
    let s = seed >>> 0;
    return () => { s = (s + 0x6D2B79F5) >>> 0; let t = s; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
}

// ---------- the species ----------
// orders[k]: the k-th order of axis (0: the stem). Of an axis itself: seg (m a segment), tip (its radius at the
// tip, as a share), up (bends toward the sky per metre; negative: droops), wander (wavers per metre).
// How it leaves its parent: from..to (shares of the parent's length), every (m between nodes), per (axes at a node),
// turn (degrees round the parent from one node to the next), angle (degrees off the parent: [at from, at to]),
// ratio (its length as a share of the parent's), env (how length changes along the parent: 'cone' long at the
// bottom, 'round' longest a third of the way up and short at the top, 'dome', 'flat'), thick (its radius as a share of the parent's there).
// leaves: span (m of each axis' end that carries leaves: this year's and last year's growth), every (m between
// nodes), per, turn, angle, droop, shape ('blade' | 'needle' | 'bundle'), len, wid, wideAt, fold.
export const SPECIES = {
    laurel: {
        name: 'Laurus novocanariensis', shadeLimit: 0.08, vary: { stems: [1, 5] }, height: 14, radius: 0.2, stems: 3, lean: [4, 16], stemLen: [0.75, 1], bark: '4a4238', leaf: '2c4a24',
        orders: [
            { seg: 0.5, tip: 0.12, up: 0.03, wander: 0.09 },
            { from: 0.3, to: 0.97, every: 0.75, per: 1, turn: 137.5, angle: [58, 35], ratio: 0.5, env: 'dome', thick: 0.6, seg: 0.35, tip: 0.2, up: 0.1, wander: 0.14 },
            { from: 0.25, to: 0.97, every: 0.42, per: 1, turn: 137.5, angle: [50, 40], ratio: 0.45, env: 'cone', thick: 0.55, seg: 0.25, tip: 0.3, up: 0.06, wander: 0.2 },
            { from: 0.2, to: 0.98, every: 0.2, per: 1, turn: 137.5, angle: [48, 40], ratio: 0.42, env: 'flat', thick: 0.6, seg: 0.12, tip: 0.5, up: 0.05, wander: 0.3 },
            { from: 0.15, to: 0.98, every: 0.11, per: 1, turn: 137.5, angle: [50, 40], ratio: 0.45, env: 'flat', thick: 0.6, seg: 0.08, tip: 0.6, up: 0.05, wander: 0.35 },
        ],
        // alternate, 2/5 spiral; lance-elliptic, leathery, 8-12 x 3-4 cm, crowded toward the shoot's end
        leaves: { span: 0.45, every: 0.022, per: 1, turn: 144, angle: 55, droop: 0.15, shape: 'blade', len: 0.1, wid: 0.036, wideAt: 0.45, fold: 0.12 },
        close: 0.9,
    },
    heath: {
        name: 'Erica arborea', shadeLimit: 0.15, vary: { stems: [3, 9] }, height: 5.5, radius: 0.055, stems: 6, lean: [6, 24], stemLen: [0.65, 1], bark: '5a4636', leaf: '44582f',
        orders: [
            { seg: 0.3, tip: 0.15, up: 0.12, wander: 0.12 },
            { from: 0.22, to: 0.97, every: 0.3, per: 1, turn: 137.5, angle: [30, 22], ratio: 0.5, env: 'cone', thick: 0.6, seg: 0.2, tip: 0.25, up: 0.3, wander: 0.2 },
            { from: 0.2, to: 0.97, every: 0.16, per: 1, turn: 137.5, angle: [28, 22], ratio: 0.42, env: 'flat', thick: 0.6, seg: 0.1, tip: 0.4, up: 0.3, wander: 0.3 },
            { from: 0.15, to: 0.98, every: 0.055, per: 1, turn: 137.5, angle: [32, 26], ratio: 0.36, env: 'flat', thick: 0.6, seg: 0.04, tip: 0.6, up: 0.4, wander: 0.4 },
        ],
        // needle leaves 3-5 mm in whorls of three, each whorl turned 60 degrees from the last (the real internode
        // is 2-3 mm: here 9 mm, a third of the whorls: the one thinning in the suite)
        leaves: { span: 0.3, every: 0.009, per: 3, turn: 60, angle: 62, droop: 0, shape: 'needle', len: 0.0048, wid: 0.0011 },
        close: 0.09,
    },
    pine: {
        name: 'Pinus canariensis', shadeLimit: 0.18, vary: { lean: [0, 3], angle: [-5, 5], clear: [-0.15, 0.15], dead: [0.02, 0.35] }, height: 23, radius: 0.36, stems: 1, lean: [0, 2], stemLen: [1, 1], bark: '6a4a38', leaf: '3d5840',
        orders: [
            { seg: 0.6, tip: 0.06, up: 0.05, wander: 0.015 },
            // a whorl of limbs a year; the lower whorls are shed (a clear stem); low limbs level, upper ones rising
            { from: 0.45, to: 0.985, every: 0.62, per: 5, turn: 36, angle: [86, 42], ratio: 0.27, env: 'round', thick: 0.3, seg: 0.4, tip: 0.2, up: 0.035, wander: 0.07 },
            { from: 0.25, to: 0.97, every: 0.48, per: 2, turn: 90, angle: [55, 45], ratio: 0.42, env: 'cone', thick: 0.55, seg: 0.25, tip: 0.3, up: 0.06, wander: 0.12 },
            { from: 0.2, to: 0.97, every: 0.3, per: 1, turn: 137.5, angle: [48, 40], ratio: 0.5, env: 'flat', thick: 0.65, seg: 0.12, tip: 0.5, up: 0.1, wander: 0.2 },
        ],
        // needles in bundles of three, 20-30 cm, slender and drooping, in a close spiral on the last years' shoots
        leaves: { span: 0.5, every: 0.0095, per: 1, turn: 137.5, angle: 50, droop: 0.55, shape: 'bundle', len: 0.25, wid: 0.0022 },
        close: 1.3,
    },
    thermophile: {
        name: 'Olea cerasiformis', shadeLimit: 0.14, vary: { stems: [1, 2], lean: [0.6, 2.2] }, height: 8, radius: 0.3, stems: 1, lean: [3, 10], stemLen: [1, 1], bark: '6b6156', leaf: '56653a',
        orders: [
            { seg: 0.35, tip: 0.1, up: 0.04, wander: 0.2 },
            { from: 0.22, to: 0.95, every: 0.36, per: 1, turn: 137.5, angle: [66, 38], ratio: 0.5, env: 'dome', thick: 0.62, seg: 0.3, tip: 0.2, up: 0.05, wander: 0.25 },
            { from: 0.25, to: 0.97, every: 0.36, per: 1, turn: 137.5, angle: [55, 45], ratio: 0.45, env: 'cone', thick: 0.55, seg: 0.2, tip: 0.3, up: 0.04, wander: 0.3 },
            { from: 0.15, to: 0.98, every: 0.15, per: 1, turn: 137.5, angle: [50, 42], ratio: 0.4, env: 'flat', thick: 0.6, seg: 0.1, tip: 0.5, up: 0.02, wander: 0.35 },
            { from: 0.12, to: 0.98, every: 0.055, per: 1, turn: 137.5, angle: [50, 42], ratio: 0.5, env: 'flat', thick: 0.6, seg: 0.06, tip: 0.6, up: 0.02, wander: 0.35 },
        ],
        // opposite pairs, each pair at right angles to the last; narrow lance leaves 5-8 x 1-1.5 cm
        leaves: { span: 0.5, every: 0.015, per: 2, turn: 90, angle: 45, droop: 0.05, shape: 'blade', len: 0.065, wid: 0.013, wideAt: 0.5, fold: 0.1 },
        close: 0.6,
    },
    palm: {
        name: 'Phoenix canariensis', height: 14, radius: 0.42, bark: '5c4a3a', leaf: '6b7a3c', palm: true,
        trunk: 10.5, fronds: 96, frondLen: 5.8, turn: 137.5, erect: 8, hang: 108,   // youngest fronds stand, the oldest hang below level
        pairs: 85, leaflet: [0.46, 0.032], spines: 0.16, bases: 55,                 // leaflet pairs a frond; a leaflet's length, width; the base's share that is spines; old leaf bases under the crown
        close: 2.2,
    },
    willow: {
        name: 'Salix canariensis', shadeLimit: 0.2, vary: { stems: [1, 5] }, height: 9, radius: 0.16, stems: 3, lean: [8, 26], stemLen: [0.7, 1], bark: '5e5648', leaf: '587e38',
        orders: [
            { seg: 0.4, tip: 0.12, up: 0.05, wander: 0.14 },
            { from: 0.25, to: 0.97, every: 0.6, per: 1, turn: 137.5, angle: [55, 35], ratio: 0.55, env: 'dome', thick: 0.55, seg: 0.3, tip: 0.2, up: 0.06, wander: 0.18 },
            { from: 0.2, to: 0.97, every: 0.34, per: 1, turn: 137.5, angle: [45, 35], ratio: 0.5, env: 'cone', thick: 0.5, seg: 0.2, tip: 0.3, up: -0.02, wander: 0.22 },
            // long whippy shoots that arch over under their own leaves
            { from: 0.15, to: 0.98, every: 0.16, per: 1, turn: 137.5, angle: [40, 32], ratio: 0.6, env: 'flat', thick: 0.55, seg: 0.1, tip: 0.5, up: -0.22, wander: 0.25 },
            { from: 0.1, to: 0.9, every: 0.14, per: 1, turn: 137.5, angle: [40, 32], ratio: 0.5, env: 'flat', thick: 0.55, seg: 0.08, tip: 0.6, up: -0.3, wander: 0.3 },
        ],
        leaves: { span: 0.7, every: 0.026, per: 1, turn: 144, angle: 48, droop: 0.35, shape: 'blade', len: 0.105, wid: 0.022, wideAt: 0.4, fold: 0.1 },
        close: 0.9,
    },
    mangrove: {
        name: 'Rhizophora mangle', shadeLimit: 0.12, vary: { lean: [0.5, 2.5] }, height: 7, radius: 0.13, stems: 1, lean: [2, 8], stemLen: [1, 1], bark: '5a4a40', leaf: '3f5f3a',
        // the stem stands on prop roots that leave it between these heights, arch out and down, and fork above the mud
        props: { n: 12, y: [0.5, 2.6], reach: [0.9, 2.8], fork: 0.55, drops: 7 },
        orders: [
            { seg: 0.3, tip: 0.12, up: 0.04, wander: 0.2 },
            { from: 0.36, to: 0.95, every: 0.45, per: 1, turn: 137.5, angle: [72, 45], ratio: 0.62, env: 'dome', thick: 0.6, seg: 0.25, tip: 0.2, up: 0.05, wander: 0.2 },
            { from: 0.25, to: 0.97, every: 0.34, per: 2, turn: 90, angle: [55, 45], ratio: 0.45, env: 'cone', thick: 0.55, seg: 0.18, tip: 0.3, up: 0.05, wander: 0.25 },
            { from: 0.2, to: 0.98, every: 0.09, per: 2, turn: 90, angle: [50, 42], ratio: 0.4, env: 'flat', thick: 0.6, seg: 0.1, tip: 0.5, up: 0.08, wander: 0.3 },
        ],
        // opposite, elliptic, thick, 8-15 x 4-6 cm, a rosette of a few pairs at each twig's end only
        leaves: { span: 0.16, every: 0.016, per: 2, turn: 90, angle: 50, droop: 0.05, shape: 'blade', len: 0.115, wid: 0.052, wideAt: 0.5, fold: 0.08 },
        close: 1.0,
    },
    // ---------- shrubs (layer: 'shrub') ----------
    // More of the same construction, with what these plants add to it:
    //   end (an order): the axis ends in a fork: its branches all leave from its tip (and it bears no leaves itself)
    //   base, dome: the stems rise from a patch of ground this many metres in radius (a clump, a tussock, a cushion),
    //         leaning the further out the nearer its edge; shorter toward the edge by this share (a cushion's dome)
    //   foot: the stem's foot as a share of its radius (trees flare into their roots: 1.7; a cane does not: 1)
    //   fine: the smallest things the generator keeps (a twig 3 mm thick, a branch 6 cm long, a leafless 2 cm at a
    //         shoot's base, a light cell of 8 cm, a level's thicknesses), times this: 1 for a tree
    //   one order only: the leaves are on the stems themselves (a cane, a tiller, a moss shoot)
    //   leaves.shape 'strap': a long narrow blade that arches over along its length (droop: how far), in pieces;
    //         'round': a blade as wide as long; 'bundle' with n: needles a sheath (1: a single rod)
    spurge: {   // tabaiba: a dome of thick grey stems that fork again and again, a rosette of leaves at each tip only
        name: 'Euphorbia balsamifera', layer: 'shrub', fine: 0.5, shadeLimit: 0.05, vary: { stems: [3, 6], lean: [0.8, 1.2] }, height: 0.36, radius: 0.034, stems: 4, lean: [18, 58], stemLen: [0.75, 1], foot: 1.25, bark: '8f887a', leaf: '8c9a6c',
        orders: [
            { seg: 0.1, tip: 0.8, up: 0.5, wander: 0.12 },
            { end: true, per: 3, turn: 137.5, angle: [36, 36], ratio: 0.8, thick: 0.82, seg: 0.08, tip: 0.85, up: 0.6, wander: 0.15 },
            { end: true, per: 2, turn: 137.5, angle: [34, 34], ratio: 0.8, thick: 0.82, seg: 0.07, tip: 0.85, up: 0.6, wander: 0.15 },
            { end: true, per: 3, turn: 137.5, angle: [34, 34], ratio: 0.8, thick: 0.82, seg: 0.06, tip: 0.85, up: 0.6, wander: 0.15 },
            { end: true, per: 2, turn: 137.5, angle: [32, 32], ratio: 0.8, thick: 0.82, seg: 0.05, tip: 0.85, up: 0.6, wander: 0.15 },
            { end: true, per: 2, turn: 137.5, angle: [30, 30], ratio: 0.8, thick: 0.85, seg: 0.04, tip: 0.85, up: 0.6, wander: 0.15 },
        ],
        // glaucous, spoon-shaped, 2-3 cm, a close spiral of a dozen at the very tip
        leaves: { span: 0.03, every: 0.0015, per: 1, turn: 137.5, angle: 62, droop: 0.05, shape: 'blade', len: 0.03, wid: 0.008, wideAt: 0.68, fold: 0.06 },
        close: 0.25,
    },
    saltscrub: {   // salado: a low dense silver bush of the spray zone, many stems from the base, narrow silky leaves
        name: 'Schizogyne sericea', layer: 'shrub', fine: 0.4, shadeLimit: 0.08, vary: { stems: [5, 11] }, height: 0.9, radius: 0.014, stems: 8, lean: [8, 50], stemLen: [0.6, 1], foot: 1.3, bark: '7a6f5e', leaf: '9ca37c',
        orders: [
            { seg: 0.08, tip: 0.2, up: 0.15, wander: 0.25 },
            { from: 0.2, to: 0.97, every: 0.075, per: 1, turn: 137.5, angle: [48, 30], ratio: 0.5, env: 'dome', thick: 0.6, seg: 0.05, tip: 0.3, up: 0.3, wander: 0.35 },
            { from: 0.2, to: 0.97, every: 0.045, per: 1, turn: 137.5, angle: [42, 32], ratio: 0.45, env: 'flat', thick: 0.6, seg: 0.03, tip: 0.5, up: 0.3, wander: 0.4 },
        ],
        // alternate, linear, 3-5 cm x 2-3 mm, silky, crowded up the shoots
        leaves: { span: 0.16, every: 0.0045, per: 1, turn: 137.5, angle: 48, droop: 0.05, shape: 'blade', len: 0.04, wid: 0.003, wideAt: 0.5, fold: 0.05 },
        close: 0.3,
    },
    cistus: {   // rockrose: erect, branches and leaves both in opposite pairs, each pair across the last; narrow dark wrinkled leaves
        name: 'Cistus monspeliensis', layer: 'shrub', fine: 0.4, shadeLimit: 0.1, vary: { stems: [2, 6] }, height: 0.8, radius: 0.012, stems: 4, lean: [6, 32], stemLen: [0.7, 1], foot: 1.3, bark: '5c4a3c', leaf: '6e7a48',
        orders: [
            { seg: 0.1, tip: 0.2, up: 0.1, wander: 0.2 },
            { from: 0.25, to: 0.95, every: 0.11, per: 2, turn: 90, angle: [50, 35], ratio: 0.5, env: 'dome', thick: 0.55, seg: 0.06, tip: 0.3, up: 0.25, wander: 0.3 },
            { from: 0.25, to: 0.95, every: 0.07, per: 2, turn: 90, angle: [45, 35], ratio: 0.45, env: 'flat', thick: 0.6, seg: 0.04, tip: 0.5, up: 0.25, wander: 0.35 },
        ],
        // opposite, stalkless, linear-lanceolate, 4-8 cm x 5-8 mm, the edges rolled under
        leaves: { span: 0.2, every: 0.019, per: 2, turn: 90, angle: 55, droop: 0.12, shape: 'blade', len: 0.055, wid: 0.0075, wideAt: 0.4, fold: 0.22 },
        close: 0.3,
    },
    broom: {   // the summit's white broom: a hemisphere of stiff grey-green rods; its leaves fall early: the shoots are the leaves
        name: 'Spartocytisus supranubius', layer: 'shrub', fine: 0.5, shadeLimit: 0.06, vary: { stems: [8, 15] }, height: 1.3, radius: 0.022, stems: 11, lean: [6, 60], stemLen: [0.7, 1], foot: 1.3, bark: '7d7662', leaf: '9a9868',
        orders: [
            { seg: 0.15, tip: 0.2, up: 0.12, wander: 0.12 },
            { from: 0.2, to: 0.97, every: 0.1, per: 1, turn: 137.5, angle: [34, 20], ratio: 0.5, env: 'cone', thick: 0.6, seg: 0.1, tip: 0.3, up: 0.25, wander: 0.15 },
            { from: 0.2, to: 0.97, every: 0.06, per: 1, turn: 137.5, angle: [26, 18], ratio: 0.5, env: 'flat', thick: 0.6, seg: 0.07, tip: 0.5, up: 0.25, wander: 0.15 },
        ],
        // this year's shoots: straight ribbed rods 15-30 cm, steeply up the twigs
        leaves: { span: 0.3, every: 0.014, per: 1, turn: 137.5, angle: 17, droop: 0, shape: 'bundle', n: 1, len: 0.2, wid: 0.0045 },
        close: 0.5,
    },
    // ---------- the ground layer (layer: 'ground') ----------
    grass: {   // a tussock of thatching grass: tillers packed on a small base, each a few long blades that arch out and over
        name: 'Hyparrhenia hirta', layer: 'ground', fine: 0.12, shadeLimit: 0.02, vary: { stems: [28, 70], lean: [0.7, 1.3] }, height: 0.09, radius: 0.0016, stems: 46, base: 0.07, lean: [2, 34], stemLen: [0.6, 1], foot: 1, bark: 'a89a66', leaf: 'b9b070',
        orders: [{ seg: 0.03, tip: 0.7, up: 0.2, wander: 0.1 }],
        // two-ranked, 30-60 cm x 3-4 mm, sheathing the tiller
        leaves: { span: 0.08, every: 0.021, per: 1, turn: 180, angle: 16, droop: 0.34, shape: 'strap', len: 0.5, wid: 0.0042 },
        close: 0.3,
    },
    herb: {   // the laurel forest's buttercup: a rosette of round leaves, each on its own long stalk from the crown of the root
        name: 'Ranunculus cortusifolius', layer: 'ground', fine: 0.15, shadeLimit: 0.02, vary: { stems: [6, 14] }, height: 0.34, radius: 0.0028, stems: 9, base: 0.025, lean: [22, 68], stemLen: [0.5, 1], foot: 1, bark: '6f8a45', leaf: '7a9a4a',
        orders: [{ seg: 0.05, tip: 0.75, up: -0.9, wander: 0.15 }],
        // one blade a stalk: round to kidney-shaped, 10-20 cm across, held out level
        leaves: { span: 0.008, every: 0.02, per: 1, turn: 0, angle: 12, droop: 0.25, shape: 'round', len: 0.15, wid: 0.165, wideAt: 0.5, fold: 0.08 },
        close: 0.35,
    },
    fern: {   // the chain fern: a rosette of arching fronds, each a stalk and a rachis with pinnae in pairs (the palm's make, with no column)
        name: 'Woodwardia radicans', layer: 'ground', height: 1.2, radius: 0.03, bark: '5a4a30', leaf: '4f7a32', palm: true, rosette: true,
        trunk: 0.06, fronds: 9, frondLen: 1.5, turn: 137.5, erect: 14, hang: 70, rachis: 0.007,
        pairs: 17, leaflet: [0.25, 0.055], spines: 0, stipe: 0.28, pinna: [0.28, 0.95, 0.06, 0.08], pinnaDroop: 0.1, bases: 0,
        close: 0.6,
    },
    reed: {   // giant cane: a clump of unbranched canes from the rhizome, long leaves in two ranks up each, arching over
        name: 'Arundo donax', layer: 'ground', fine: 0.5, shadeLimit: 0.03, vary: { stems: [8, 24], lean: [0.5, 1.5] }, height: 3.8, radius: 0.011, stems: 14, base: 0.4, lean: [0, 13], stemLen: [0.55, 1], foot: 1, bark: 'a8a070', leaf: '8a9a52',
        orders: [{ seg: 0.3, tip: 0.35, up: -0.004, wander: 0.025 }],
        // alternate in two ranks, 30-60 cm x 3-6 cm, clasping the cane
        leaves: { span: 2.6, every: 0.15, per: 1, turn: 180, angle: 38, droop: 0.28, shape: 'strap', len: 0.5, wid: 0.042 },
        close: 0.9,
    },
    moss: {   // a haircap cushion: hundreds of upright shoots side by side, each a stem clothed in narrow leaves
        name: 'Polytrichum juniperinum', layer: 'ground', fine: 0.03, shadeLimit: 0.004, height: 0.04, radius: 0.0004, stems: 320, base: 0.11, dome: 0.55, lean: [0, 38], stemLen: [0.75, 1], foot: 1, bark: '6a5a34', leaf: '4a6a30',
        orders: [{ seg: 0.012, tip: 0.8, up: 0.5, wander: 0.2 }],
        leaves: { span: 0.06, every: 0.0016, per: 3, turn: 50, angle: 55, droop: 0, shape: 'needle', len: 0.0065, wid: 0.0009 },
        close: 0.08,
    },
    lichen: {   // the lava lichen, first on a new flow: a tuft of small grey stalks, forking, crusted with granules
        name: 'Stereocaulon vulcani', layer: 'ground', fine: 0.03, shadeLimit: 0.004, vary: { stems: [14, 40] }, height: 0.035, radius: 0.0008, stems: 26, base: 0.03, dome: 0.4, lean: [0, 40], stemLen: [0.6, 1], foot: 1, bark: 'aaa898', leaf: 'b6b4a2',
        orders: [
            { seg: 0.006, tip: 0.7, up: 0.3, wander: 0.5 },
            { from: 0.3, to: 0.95, every: 0.006, per: 1, turn: 137.5, angle: [55, 40], ratio: 0.45, env: 'flat', thick: 0.75, seg: 0.004, tip: 0.7, up: 0.3, wander: 0.6 },
            { from: 0.3, to: 0.95, every: 0.004, per: 1, turn: 137.5, angle: [55, 40], ratio: 0.5, env: 'flat', thick: 0.8, seg: 0.003, tip: 0.8, up: 0.2, wander: 0.6 },
        ],
        // the granules (phyllocladia): blunt scales under a millimetre, all over the stalks
        leaves: { span: 0.04, every: 0.0011, per: 2, turn: 100, angle: 80, droop: 0, shape: 'blade', len: 0.0016, wid: 0.0013, wideAt: 0.5, fold: 0 },
        close: 0.06,
    },
};
export const KINDS = Object.keys(SPECIES);
export const TREES = KINDS.filter((k) => !SPECIES[k].layer);   // (the tree layer's; the others carry `layer`)
const flatLeaf = (L) => L.shape === 'blade' || L.shape === 'strap' || L.shape === 'round';
const leafArea = (L) => L.shape === 'blade' ? L.len * L.wid / 2 : L.shape === 'strap' ? 0.75 * L.len * L.wid : L.shape === 'round' ? 0.7 * L.len * L.wid : L.shape === 'bundle' ? (L.n || 3) * L.len * L.wid / 2 : 0;
const leafFrom = (L, total) => Math.max(total - L.span, L.clear);   // where along an axis its leaves begin (L.clear: habit())
// ---------- one tree among its kind ----------
// No two trees of a species are alike: each has its own draw, by its seed, from the ranges below (a species may
// set its own: `vary`, with shadeLimit: the share of open-sky light under which its shoots keep no leaves).
//   girth    the stem's thickness for its height        lean     how far its stems lean (of the species' lean)
//   reach    how long its limbs are for the stem         angle    its limbs' angle, degrees more level (+) or more upright (-)
//   dense    how closely its twigs are set               leafy    how much of each shoot is in leaf
//   side     how much longer its limbs are toward its open side (sideAz: which way that is), shorter away from it
//   dead     the share of its limbs and boughs that have died (the lowest twice as likely; bare, bleached, twigs gone)
//   clear    where its crown begins on the stem, as a share of the stem higher (+) or lower (-) than its kind's
//   hue      its leaves yellower (+) or bluer (-)       tone     lighter or darker
//   flush    how much lighter and yellower this year's leaves at the shoot ends are
//   stems    how many stems from the base
// side and dead are mostly small and now and then large (the square of the draw).
export const VARY = { girth: [0.85, 1.2], lean: [0.6, 1.4], reach: [0.85, 1.18], angle: [-8, 8], dense: [0.94, 1.07], leafy: [0.88, 1.1], side: [0, 0.55], dead: [0, 0.25], clear: [-0.1, 0.1], hue: [-1, 1], tone: [0.9, 1.1], flush: [0, 0.6] };
export function traits(kind, seed = 42) {
    const S = SPECIES[kind], V = { ...VARY, ...(S.vary || {}) }, rnd = counter(seed * 31337 + KINDS.indexOf(kind) * 1009 + 5), t = {};
    for (const k of Object.keys(VARY)) { let u = rnd(); if (k === 'side' || k === 'dead') u *= u; t[k] = V[k][0] + (V[k][1] - V[k][0]) * u; }
    t.sideAz = rnd() * 2 * Math.PI;
    const u = rnd(); t.stems = V.stems ? Math.round(V.stems[0] + (V.stems[1] - V.stems[0]) * u) : S.stems || 1;
    return t;
}
export const CROWN_SHADE = 0.42;   // a leaf in the crown's full shade: this share of its colour (the crown's own shade)
export const SUN = 0.6;            // a leaf with this share of the light at the tree's top or more is a sun leaf

// ---------- trimming down ----------
// The literal tree is the truth; each level below it gives something up, by rule, on the SAME tree (the skeleton
// and every leaf's numbers are grown the same at every level; a level only decides what gets a triangle):
//   seg      an axis keeps one point in this many (straighter limbs)
//   sides    a tube's sides by its radius: under [0] three, under [1] four, under [2] six, else nine
//   ribbon   an axis thinner than this (m) is a flat tapering ribbon, not a tube (one piece; three where it bends)
//   blade    one leaf blade drawn for this many of a laurel-sized leaf, more of a smaller leaf (each drawn one larger by
//            the square root: the leaf area is kept)
//   bundle   one wedge drawn for this many needle bundles (as long, wider by the count: the needle area is kept)
//   needle   the same for single needles; brush: needles under a centimetre are not drawn one by one at all: the
//            shoot they clothe is drawn as their outline (two crossed strips as wide as the needles stand out)
//   bristle  with brush: one needle in this many still drawn over the outline, twice as long (the shoot's bristly edge)
//   drop     a shoot thinner than this whose whole length is in leaf gets no wood drawn (its leaves hide it)
//   leafTris triangles a blade (4: folded along the midrib; 2: flat)
//   frondSegs, pairStride   a palm frond's pieces; one leaflet pair drawn for this many
//   shade    a leaf in the crown's full shade stands for this many times more than a leaf in the sun (shade leaves are
//            the larger and the fewer on the plant too; and they are seen dark, behind the sun leaves)
//   one      a blade this many times longer than wide, or any blade in deep shade, is one triangle, not two
//   tris, woodShare   a budget: the tree is drawn in about this many triangles whatever its size, at most this share of
//            them wood (draw(): twigs become ribbons and blades stand for more, as far as this tree needs)
// close: the tree one or two of which stand next to the player with no graphics card (FLORA.md, "The close tree")
export const LEVELS = {
    literal: { seg: 1, sides: [0.012, 0.05, 0.14], ribbon: 0, blade: 1, bundle: 1, needle: 1, brush: false, leafTris: 4, frondSegs: 14, pairStride: 1 },
    t1: { seg: 2, sides: [0.02, 0.07, 0.2], ribbon: 0, blade: 2, bundle: 2, needle: 3, brush: false, leafTris: 2, frondSegs: 10, pairStride: 1 },
    t2: { seg: 3, sides: [0.03, 0.09, 0.25], ribbon: 0.006, drop: 0.004, blade: 4, bundle: 6, needle: 8, brush: true, bristle: 30, leafTris: 2, frondSegs: 8, pairStride: 2 },
    close: { seg: 3, sides: [0.035, 0.1, 0.28], ribbon: 0.009, drop: 0.006, blade: 4.5, bundle: 7, needle: 8, brush: true, bristle: 60, leafTris: 2, frondSegs: 10, pairStride: 1, shade: 3, one: 3.5, tris: 48000, woodShare: 0.3 },
    t3: { seg: 4, sides: [0.05, 0.12, 0.3], ribbon: 0.012, drop: 0.006, blade: 8, bundle: 16, needle: 8, brush: true, leafTris: 2, frondSegs: 6, pairStride: 2 },
    t4: { seg: 5, sides: [0.06, 0.16, 0.4], ribbon: 0.02, drop: 0.008, blade: 14, bundle: 40, needle: 8, brush: true, leafTris: 2, frondSegs: 5, pairStride: 3 },
};
// An axis keeps its path as it is drawn with fewer points: its points are given up in one order whatever the level
// (weigh()), so a coarser drawing's points are all among a finer one's. The order: the two ends stay; of the rest,
// first the point that stands furthest off the line through the points already taken (a bend), and so on. Where nothing stands off (a straight column) the longest gap is halved.
// -> [{ i, off }]: the points between the ends, the weightiest first; off: how far it stood off (m)
function weigh(pts) {
    if (pts.weight) return pts.weight;
    const n = pts.length - 1, kept = [0, n], out = [];
    while (kept.length <= n) {
        let best = -1, off = -1, at = 0;
        for (let g = 0; g + 1 < kept.length; g++) {
            const a = pts[kept[g]], b = pts[kept[g + 1]], ab = sub(b.p, a.p), ll = dot(ab, ab) || 1e-12;
            for (let i = kept[g] + 1; i < kept[g + 1]; i++) {
                const t = Math.min(Math.max(dot(sub(pts[i].p, a.p), ab) / ll, 0), 1), d = len(sub(pts[i].p, add(a.p, mul(ab, t))));
                if (d > off) { off = d; best = i; at = g; }
            }
        }
        if (off < 1e-4) {   // (nothing stands off: the middle of the longest gap)
            let wide = 0;
            for (let g = 0; g + 1 < kept.length; g++) if (kept[g + 1] - kept[g] > wide) { wide = kept[g + 1] - kept[g]; at = g; }
            best = (kept[at] + kept[at + 1]) >> 1;
        }
        kept.splice(at + 1, 0, best); out.push({ i: best, off: Math.max(off, 0) });
    }
    return (pts.weight = out);
}
function thin(pts, lv, curved, pieces = 0) {   // the points of an axis a level keeps (pieces: so many, whatever the level)
    const n = pts.length - 1;
    pieces = Math.min(n, pieces || (pts[0].r < lv.ribbon ? (curved && !lv.straight ? 3 : 1) : Math.max(1, Math.ceil(n / lv.seg))));
    if (pieces >= n) return pts.slice();
    const keep = [0, ...weigh(pts).slice(0, pieces - 1).map((w) => w.i).sort((a, b) => a - b), n];
    // (a kept point is as thick as the stretch it stands for, half way to its neighbours, is on average: the axis
    // shows as thick with few points as with all of them; else a stem's flared foot would thicken half its length)
    return keep.map((i, k) => {
        const a = k ? (keep[k - 1] + i) / 2 : 0, b = k + 1 < keep.length ? (i + keep[k + 1]) / 2 : n; let sum = 0, w = 0;
        for (let j = Math.floor(a); j <= Math.ceil(b); j++) { const share = Math.min(j + 0.5, b) - Math.max(j - 0.5, a); if (share > 0) { sum += share * pts[j].r; w += share; } }
        return { ...pts[i], r: w > 0 ? sum / w : pts[i].r };
    });
}

// ---------- the mesh ----------
function mesh() {
    const m = { pos: [], col: [], leaf: [], card: [], pads: [], padTo: [], own: [], cur: -1, wood: 0, leaves: 0, leafTris: 0, axes: [0, 0, 0, 0, 0, 0] };   // (cur: the axis being drawn; own: each triangle's)
    const none = [0, 0, 0, 0];
    m.tri = (a, b, c, color, isLeaf, ca = none, cb = none, cc = none) => {
        m.pos.push(a[0], a[1], a[2], b[0], b[1], b[2], c[0], c[1], c[2]);
        m.card.push(ca[0], ca[1], ca[2], ca[3], cb[0], cb[1], cb[2], cb[3], cc[0], cc[1], cc[2], cc[3]);
        for (let i = 0; i < 3; i++) { m.col.push(color[0], color[1], color[2]); m.leaf.push(isLeaf); }
        if (isLeaf) m.leafTris++; else m.wood++;
        m.own.push(m.cur);
    };
    return m;
}
// a tapering tube along points [{ p, r }]: as many sides as its thickness needs (a twig is three)
// (a point may carry its own tone: the light that reaches the bark there)
// Whatever stands for an axis shows as wide as the round axis does, taken over every side it may be seen from: a
// tube of few sides is drawn a little wider than its radius (a three-sided one shows 1.65 radii wide on average, a
// round one 2), a flat ribbon 1.5 times (it shows 2/pi of its width), two crossed strips 1.11 times. So an axis
// keeps its thickness in the picture as it steps down.
function tube(m, pts, color, lv = LEVELS.literal, roll = 0) {
    const r0 = pts[0].r, sides = r0 < lv.sides[0] ? 3 : r0 < lv.sides[1] ? 4 : r0 < lv.sides[2] ? 6 : 9;
    const toned = (i) => pts[i].tone === undefined ? color : jitter(color, 0.5 * (pts[i].tone + pts[i - 1].tone));
    if (r0 < lv.ribbon) {   // a ribbon: as wide as the twig shows on average, turned about the twig by its own number
        let prev = null;   // (all lying level, they vanished seen from the side)
        const cr = Math.cos(roll), sr = Math.sin(roll);
        for (let i = 0; i < pts.length; i++) {
            const d = norm(sub(pts[Math.min(i + 1, pts.length - 1)].p, pts[Math.max(i - 1, 0)].p));
            let s = cross(d, UP); s = len(s) < 0.05 ? perp(d) : norm(s);
            s = mul(add(mul(s, cr), mul(cross(d, s), sr)), pts[i].r * 1.5);
            const cur = [sub(pts[i].p, s), add(pts[i].p, s)];
            if (prev) { const c = toned(i); m.tri(prev[0], prev[1], cur[1], c, 0); m.tri(prev[0], cur[1], cur[0], c, 0); }
            prev = cur;
        }
        return;
    }
    let u = perp(norm(sub(pts[1].p, pts[0].p))), prev = null;
    const wide = Math.PI / sides / Math.sin(Math.PI / sides);
    for (let i = 0; i < pts.length; i++) {
        const d = norm(sub(pts[Math.min(i + 1, pts.length - 1)].p, pts[Math.max(i - 1, 0)].p));
        u = norm(sub(u, mul(d, dot(u, d))));
        const v = cross(d, u), ring = [];
        for (let k = 0; k < sides; k++) {
            const a = k / sides * 2 * Math.PI;
            ring.push(add(pts[i].p, add(mul(u, Math.cos(a) * pts[i].r * wide), mul(v, Math.sin(a) * pts[i].r * wide))));
        }
        if (prev) for (let k = 0, c = toned(i); k < sides; k++) {
            const k2 = (k + 1) % sides;
            m.tri(prev[k], prev[k2], ring[k2], c, 0); m.tri(prev[k], ring[k2], ring[k], c, 0);
        }
        prev = ring;
    }
}
// A stem with no room for a tube: a flat strip through the points it keeps (thin(): the same path as its tube's),
// as wide at each as the stem shows on average, ending in a point at its tip; two of them crossed (seen from any
// side), or one (turned by the stem's own number). Of one piece it is a triangle from the foot to the tip, as wide
// at the foot as gives it the stem's mean width (meanR: the stem's mean radius).
const meanRadius = (pts) => { let a = 0, l = 0; for (let i = 1; i < pts.length; i++) { const d = len(sub(pts[i].p, pts[i - 1].p)); a += d * 0.5 * (pts[i].r + pts[i - 1].r); l += d; } return a / Math.max(l, 1e-9); };
function stemStrip(m, pts, meanR, bark, color, crossed) {
    const n = pts.length - 1, p0 = pts[0].p, tip = pts[n].p, d = norm(sub(tip, p0)), roll = Math.abs(p0[0] * 73.1 + p0[2] * 41.3 + bark * 17) % 3.1416;
    let s = cross(d, [Math.cos(roll), 0, Math.sin(roll)]); s = len(s) < 0.05 ? perp(d) : norm(s);
    const k = crossed ? 1.11 : 1.57;
    for (const side of crossed ? [s, cross(d, s)] : [s]) {
        let prev = null;
        for (let i = 0; i < n; i++) {
            const w = mul(side, k * (n === 1 ? 2 * meanR : pts[i].r)), cur = [sub(pts[i].p, w), add(pts[i].p, w)];
            if (prev) { m.tri(prev[0], prev[1], cur[1], color, 0); m.tri(prev[0], cur[1], cur[0], color, 0); }
            prev = cur;
        }
        m.tri(prev[0], prev[1], tip, color, 0);
    }
}
// where an axis is at arc length s: its point, its direction, its radius
function along(pts, s) {
    let i = 0;
    while (i < pts.length - 2 && pts[i + 1].s < s) i++;
    const a = pts[i], b = pts[i + 1], t = Math.min(Math.max((s - a.s) / Math.max(b.s - a.s, 1e-9), 0), 1);
    return { p: add(a.p, mul(sub(b.p, a.p), t)), d: norm(sub(b.p, a.p)), r: a.r + (b.r - a.r) * t };
}
const jitter = (c, f) => [c[0] * f, c[1] * f, c[2] * f];

// a leaf: the literal outline, from its base B out along d, its blade across `side`, its face `nrm`.
// k: how many leaves this one stands for (1: itself); emit: whether it is drawn at all (its numbers are used up either way)
// one: the blade as a single triangle (as long, the same area)
function leaf(m, B, d, side, nrm, L, rnd, color, k, emit, lv, one) {
    const c = jitter(color, 0.82 + 0.36 * rnd());
    let l = L.len * (0.8 + 0.4 * rnd());
    const wr = rnd();
    if (!emit) return;
    m.leaves++;
    if (L.shape === 'needle' && lv.brush) { const w = mul(side, L.wid * 1.5); m.tri(sub(B, w), add(B, w), add(B, mul(d, 2.2 * l)), c, 1); return; }
    if (L.shape === 'needle') { const w = mul(side, L.wid * k / 2); m.tri(sub(B, w), add(B, w), add(B, mul(d, l)), c, 1); return; }
    if (L.shape === 'bundle') {
        const nb = L.n || 3;
        if (k > 1) { const w = mul(side, L.wid * nb * k / 2); m.tri(sub(B, w), add(B, w), add(add(B, mul(d, l)), [0, -L.droop * 0.25 * l, 0]), c, 1); return; }
        for (let q = 0; q < nb; q++) {   // the needles of one sheath (three), a few degrees apart
            const a = q / nb * 2 * Math.PI, dk = norm(add(d, add(mul(side, 0.1 * Math.cos(a)), mul(nrm, 0.1 * Math.sin(a)))));
            const w = mul(side, L.wid / 2), tip = add(add(B, mul(dk, l)), [0, -L.droop * 0.25 * l, 0]);
            m.tri(sub(B, w), add(B, w), tip, c, 1);
        }
        return;
    }
    if (L.shape === 'strap') {
        // a strap: it leaves the stem upward and bends over under its own weight, further and further along its
        // length (four stretches), tapering to its point. Drawn through all of them (7 triangles), every other one
        // (3), or as one triangle from its base to where its point is: the same leaf, the same point.
        const sc = Math.sqrt(k), w0 = L.wid * (0.85 + 0.3 * wr) / 2 * sc, P = [B]; l *= sc;
        for (let i = 0, dd = d; i < 4; i++) { P.push(add(P[i], mul(dd, l / 4))); dd = norm(add(dd, [0, -L.droop * (i + 1), 0])); }
        const at = one ? [0, 4] : lv.leafTris === 2 ? [0, 2, 4] : [0, 1, 2, 3, 4];
        let prev = null;
        for (const i of at.slice(0, -1)) {
            const w = mul(side, w0 * (one ? 1.2 : i === 0 ? 0.75 : 1 - 0.12 * i)), cur = [sub(P[i], w), add(P[i], w)];
            if (prev) { m.tri(prev[0], prev[1], cur[1], c, 1); m.tri(prev[0], cur[1], cur[0], c, 1); }
            prev = cur;
        }
        m.tri(prev[0], prev[1], P[4], c, 1);
        return;
    }
    // a blade: base, widest at wideAt, tip; folded a little along the midrib (two halves, four triangles)
    const sc = Math.sqrt(k); l *= sc;
    const w = L.wid * (0.85 + 0.3 * wr) / 2 * sc, at = add(B, mul(d, L.wideAt * l));
    const lf = sub(at, mul(side, w)), rt = add(at, mul(side, w)), tip = add(add(B, mul(d, l)), mul(nrm, -L.droop * 0.3 * l));
    if (one) { const a = add(B, mul(d, 0.1 * l)), s = mul(side, w / 0.9); m.tri(sub(a, s), add(a, s), tip, c, 1); return; }
    if (lv.leafTris === 2) { m.tri(B, tip, lf, c, 1); m.tri(B, rt, tip, c, 1); return; }
    if (L.shape === 'round') {   // a round blade: its outline in seven points, from the stalk round and back (five triangles), dished a little
        const mid = add(B, mul(d, 0.5 * l)), rim = [];
        for (let j = 1; j <= 6; j++) { const a = Math.PI + j * 2 * Math.PI / 7; rim.push(add(add(mid, add(mul(d, 0.5 * l * Math.cos(a)), mul(side, w * Math.sin(a)))), mul(nrm, L.fold * w * (1 - Math.abs(Math.sin(a)))))); }
        for (let j = 0; j < 5; j++) m.tri(B, rim[j], rim[j + 1], c, 1);
        return;
    }
    const mid = sub(at, mul(nrm, L.fold * w * 2));
    m.tri(B, mid, lf, c, 1); m.tri(B, rt, mid, c, 1); m.tri(lf, mid, tip, c, 1); m.tri(mid, rt, tip, c, 1);
}
// needles too small to draw: the shoot they clothe, as their outline
// roll: one strip only, turned about the shoot by this much (null: two, crossed)
function brush(m, pts, total, L, color, rnd, roll = null) {
    const s0 = leafFrom(L, total), a = along(pts, s0), b = along(pts, total), c = jitter(color, 0.82 + 0.36 * rnd());
    const hw = L.len * Math.sin(L.angle * DEG);
    let s = cross(a.d, UP); s = len(s) < 0.05 ? perp(a.d) : norm(s);
    for (const side of roll === null ? [s, cross(a.d, s)] : [add(mul(s, Math.cos(roll)), mul(cross(a.d, s), Math.sin(roll)))]) {
        const wa = mul(side, hw + a.r), wb = mul(side, hw * 0.7 + b.r), tip = add(b.p, mul(b.d, L.len));
        m.tri(sub(a.p, wa), add(a.p, wa), add(tip, wb), c, 1); m.tri(sub(a.p, wa), add(tip, wb), sub(tip, wb), c, 1);
    }
    m.leaves++;
}
// the leaves of an axis: on its last `span` metres, node after node, in the species' arrangement
function leavesAlong(m, ax, L, color, st) {
    const rnd = counter(ax.leafSeed), pts = ax.pts, total = ax.len;   // (the leaves' own numbers: the wood is the same however the leaves are drawn)
    const lv = st.lv;
    if (st.mode === 'spray') { spray(m, pts, total, L, rnd, color); return; }
    const bristle = L.shape === 'needle' && lv.brush;
    if (bristle) { brush(m, pts, total, L, color, rnd, st.brushOne ? ax.leafSeed % 6.2832 : null); if (!lv.bristle) return; }
    // (a level's blade count is for a leaf the laurel's size: 36 cm2 of length x width. A smaller leaf stands for more
    // of its kind, a larger for fewer: a drawn blade carries the same leaf area whatever the species)
    // (and a shade leaf stands for more than a sun leaf: lv.shade)
    const coarse = (1 + ((lv.shade || 1) - 1) * (1 - ax.sun)) * (st.coarser || 1);
    const k = Math.max(1, coarse * (bristle ? lv.bristle : flatLeaf(L) ? (lv.blade > 1 ? Math.max(1, lv.blade * 0.0036 / (L.len * L.wid)) : 1) : L.shape === 'bundle' ? lv.bundle : lv.needle));
    const one = !!lv.one && flatLeaf(L) && ((L.shape !== 'strap' && L.len / L.wid >= lv.one) || ax.sun < 0.35);   // (a strap is long by nature: its bend is kept while it is in the light)
    const s0 = leafFrom(L, total), flush = st.traits.flush, young = jitter(color, 1 + 0.3 * flush); young[0] *= 1 + 0.25 * flush; young[2] *= 1 - 0.2 * flush;
    let phi = rnd() * 2 * Math.PI;
    for (let s = s0; s < total; s += L.every) {
        const q = along(pts, s), u = perp(q.d), v = cross(q.d, u);
        const col = flush > 0 && (s - s0) > 0.7 * (total - s0) ? young : color;   // this year's leaves at the shoot's end: lighter, yellower
        phi += L.turn * DEG;
        for (let j = 0; j < L.per; j++) {
            const az = phi + j * 2 * Math.PI / L.per, a = L.angle * DEG * (0.85 + 0.3 * rnd());
            const radial = add(mul(u, Math.cos(az)), mul(v, Math.sin(az)));
            let d = norm(add(mul(q.d, Math.cos(a)), mul(radial, Math.sin(a))));
            if (L.shape !== 'strap') d = norm(add(d, [0, -L.droop, 0]));   // (a strap bends along its length: leaf())
            let side = cross(d, UP);
            side = len(side) < 0.05 ? cross(d, radial) : side;
            side = norm(side);
            // (which leaves are kept is by their own numbers, not every k-th: every k-th of a spiral all face one way)
            leaf(m, add(q.p, mul(radial, q.r)), d, side, cross(side, d), L, rnd, col, k, rnd() * k < 1, lv, one);
        }
    }
}

// Step 1 down from the literal tree: the leaves of a shoot without a triangle for each leaf. The wood stays as it
// is; each leafy shoot's end gets two ribbons along it, at right angles (one lying, one standing), and the leaves
// are drawn ON them by the fragment shader (LEAF_SPRAY_GLSL) from the same numbers the literal leaves are built
// from: node after node at the species' spacing, each node turned on by the species' angle, the leaf's own outline.
// Each leaf is drawn on the ribbon nearer its own direction, narrowed by how far it stands out of that ribbon: the
// same leaves in the same places, counted once. card = (metres along the shoot from where leaves begin, metres
// across, the shoot's number, +-its leafy length: + the lying ribbon, - the standing one).
function spray(m, pts, total, L, rnd, color) {
    const s0 = leafFrom(L, total), span = total - s0, a = L.angle * DEG;
    const reach = L.len * 1.2 * Math.cos(a * 0.85), W = L.len * 1.2 * Math.sin(Math.min(a * 1.15, Math.PI / 2)) + L.wid;
    const seed = Math.floor(rnd() * 1e6), n = 3, P = [];
    for (let i = 0; i <= n; i++) { const q = along(pts, s0 + span * i / n); P.push({ p: q.p, d: q.d, u: span * i / n }); }
    P.push({ p: add(P[n].p, mul(P[n].d, reach)), d: P[n].d, u: span + reach });
    let side = cross(P[0].d, UP); side = len(side) < 0.05 ? perp(P[0].d) : norm(side);
    for (let plane = 0; plane < 2; plane++) {
        let prev = null;
        for (const q of P) {
            let s = norm(sub(side, mul(q.d, dot(side, q.d))));
            if (plane) s = cross(q.d, s);
            const w = plane ? -span : span, cur = [sub(q.p, mul(s, W)), add(q.p, mul(s, W)), [q.u, -W, seed, w], [q.u, W, seed, w]];
            if (prev) { m.tri(prev[0], prev[1], cur[1], color, 1, prev[2], prev[3], cur[3]); m.tri(prev[0], cur[1], cur[0], color, 1, prev[2], cur[3], cur[2]); }
            prev = cur;
        }
    }
    m.leaves += Math.ceil(span / L.every) * L.per * (L.shape === 'bundle' ? 3 : 1);
}
// the numbers the shader needs of a species' leaves, and the shader
export function sprayUniforms(kind) {
    const L = SPECIES[kind].leaves;
    if (!L) return { leafA: [1, 1, 0, 0], leafB: [0, 1, 1, 1] };
    return { leafA: [L.every, L.angle * DEG, L.len, L.wid], leafB: [L.shape === 'blade' ? L.wideAt : 0, L.per, L.turn * DEG, L.shape === 'bundle' ? 3 : 1] };
}
export const LEAF_SPRAY_GLSL = `
uniform vec4 leafA;   // metres between nodes, the leaf's angle off the shoot, its length, its width
uniform vec4 leafB;   // where a blade is widest (0: a needle), leaves a node, the turn from node to node, needles a bundle
float sprayHash(uint a, uint b) { uint h = a * 1597334673u ^ b * 3812015801u; h ^= h >> 15; h *= 2246822519u; h ^= h >> 13; return float(h) * (1.0 / 4294967295.0); }
// is this point of a ribbon on a leaf? (card: see spray() in flora.js) tone: that leaf's own level
bool sprayLeaf(vec4 card, out float tone) {
    float every = leafA.x, span = abs(card.w), plane = card.w < 0.0 ? 1.0 : 0.0;
    uint seed = uint(card.z + 0.5);   // (the shoot's number comes through the triangle as a float: round it)
    float phi0 = 6.2832 * sprayHash(seed, 7u);
    int k1 = int(floor(card.x / every)), back = int(ceil(leafA.z * 1.2 * cos(leafA.y * 0.85) / every)) + 1;
    int per = int(leafB.y), nb = int(leafB.w);
    for (int i = 0; i < back; i++) {
        int k = k1 - i;
        if (k < 0) break;
        if (float(k) * every > span) continue;
        for (int j = 0; j < per; j++) {
            float c = cos(phi0 + float(k) * leafB.z + float(j) * 6.2832 / float(per) - plane * 1.5708);
            if (abs(c) < 0.70711) continue;   // (the other ribbon's leaf)
            float l = leafA.z * (0.8 + 0.4 * sprayHash(seed + uint(j), uint(k)));
            for (int b = 0; b < nb; b++) {
                float a = leafA.y + (float(b) - 0.5 * float(nb - 1)) * 0.1;
                vec2 dir = vec2(cos(a), sin(a) * c);
                float lp = l * length(dir);
                dir = normalize(dir);
                vec2 q = vec2(card.x - float(k) * every, card.y);
                float t = dot(q, dir) / lp;
                if (t <= 0.0 || t >= 1.0) continue;
                float w = leafB.x > 0.0 ? (t < leafB.x ? t / leafB.x : (1.0 - t) / (1.0 - leafB.x)) : 1.0 - t;
                if (abs(q.x * dir.y - q.y * dir.x) < 0.5 * leafA.w * w) { tone = 0.82 + 0.36 * sprayHash(seed + uint(j) + 31u, uint(k)); return true; }
            }
        }
    }
    return false;
}
`;

// an axis and everything it bears. Grown here; drawn later (draw()), when the light in the crown is known.
function shoot(m, S, o, rnd, st) {
    const A = S.orders[o.order], n = Math.max(2, Math.round(o.len / A.seg)), step = o.len / n;
    let d = o.d, p = o.p;
    const small = S.fine || 1, foot = o.order === 0 ? S.foot ?? 1.7 : 1;
    const pts = [{ p, r: o.r * foot, s: 0 }];
    for (let i = 1; i <= n; i++) {
        const t = i / n;
        d = norm(add(d, add([0, A.up * step, 0], mul([rnd() - 0.5, rnd() - 0.5, rnd() - 0.5], 2 * A.wander * step))));
        p = add(p, mul(d, step));
        const flare = foot > 1 ? 1 + 0.7 * Math.exp(-t * o.len / (0.35 * small)) : 1;   // the stem's foot spreads into the roots
        pts.push({ p, r: Math.max(o.r * (1 - (1 - A.tip) * Math.pow(t, 0.85)) * flare, 0.0025 * small), s: t * o.len });
    }
    const ax = { pts, order: o.order, len: o.len, r: o.r, bark: 0.9 + 0.2 * rnd(), curved: Math.abs(A.up) > 0.15, dead: o.dead || 0, leafSeed: null, light: 1, sun: 1, kids: [] };
    st.axes.push(ax);
    if (o.parent) o.parent.kids.push(ax);
    m.axes[o.order]++;
    if (o.order === 0) st.top = Math.max(st.top, p[1]);
    const C = S.orders[o.order + 1];
    let forked = false;
    if (C) {
        let phi = rnd() * 2 * Math.PI;
        // (C.end: one node, at the axis' tip: a fork)
        for (let s = C.end ? 0.985 * o.len : C.from * o.len + C.every * rnd(); s < (C.end ? o.len : C.to * o.len); s += C.end ? o.len : C.every * (0.7 + 0.6 * rnd())) {
            const q = along(pts, s), t = C.end ? 1 : (s / o.len - C.from) / (C.to - C.from), u = perp(q.d), v = cross(q.d, u);
            phi += C.turn * DEG * (0.9 + 0.2 * rnd());
            const env = C.env === 'round' ? Math.sin(Math.PI * (0.25 + 0.7 * t)) : C.env === 'cone' ? 1 - 0.8 * t : C.env === 'dome' ? 0.55 + 0.45 * Math.sin(Math.PI * Math.min(t * 1.25, 1)) : 1;
            for (let j = 0; j < C.per; j++) {
                const az = phi + j * 2 * Math.PI / C.per + (C.per > 2 ? 0.3 * (rnd() - 0.5) : 0);
                const a = (C.angle[0] + (C.angle[1] - C.angle[0]) * t) * DEG * (0.88 + 0.24 * rnd());
                const radial = add(mul(u, Math.cos(az)), mul(v, Math.sin(az)));
                let L = o.len * C.ratio * env * (0.75 + 0.5 * rnd());
                // the tree's own history (its own numbers, apart from its growth's):
                // a limb toward the tree's open side is the longer; a limb may have died (the lower on its parent, the likelier)
                let dead = ax.dead ? ax.dead + 1 : 0;
                if (o.order === 0) L *= 1 + st.traits.side * (radial[0] * st.sideDir[0] + radial[2] * st.sideDir[1]);
                if (o.order <= 1 && !dead && st.rndLife() < st.traits.dead * 2 * (1 - t)) dead = 1;
                if (L < 0.06 * small * (S.leaves.span > 0.2 * small ? 1 : 0.3)) continue;
                forked = !!C.end;
                shoot(m, S, { p: q.p, d: norm(add(mul(q.d, Math.cos(a)), mul(radial, Math.sin(a)))), len: L,
                    r: Math.max(q.r * C.thick * Math.sqrt(env), 0.003 * small), order: o.order + 1, dead, parent: ax }, rnd, st);
            }
        }
    }
    // (its leaves: on every axis but a stem; on the stem too where the plant is nothing but stems; none where it ends in a fork)
    if ((o.order >= 1 || S.orders.length === 1) && !forked) { ax.leafSeed = Math.floor(rnd() * 4294967296); st.tips.push(pts[pts.length - 1].p); }
    return pts;
}

// The light in the crown. Every leafy shoot's leaf area is laid into a grid of cells; from a shoot (or a point of
// the wood) rays go out to the sky, and each loses light to the leaf area it crosses (Beer-Lambert, the leaves
// facing every way: half their area is in a ray's way). The sky is brighter overhead than at the horizon, and in
// a closed stand the neighbours stand in the low rays' way. -> a function: the share of open-sky light at a point
const SKY = (() => {   // the zenith, six rays at 50 degrees up, six at 15: [direction, weight, how far a closed stand shuts it]
    const out = [[[0, 1, 0], 1, 0]];
    for (const [el, w, shut, a0] of [[50, 1, 0.4, 0], [15, 0.5, 0.9, 30]]) for (let i = 0; i < 6; i++) {
        const a = (a0 + i * 60) * DEG, e = el * DEG;
        out.push([[Math.cos(e) * Math.cos(a), Math.sin(e), Math.cos(e) * Math.sin(a)], w, shut]);
    }
    return out;
})();
function crownLight(st, S, crowd) {
    const L = S.leaves, one = leafArea(L);
    const leafy = st.axes.filter((a) => a.leafSeed !== null && !a.dead), lo = [1e9, 1e9, 1e9], hi = [-1e9, -1e9, -1e9];
    for (const a of leafy) {
        const s0 = leafFrom(L, a.len), span = a.len - s0;
        // (needles too small to count one by one: the area of the shoot's outline, as the coarser levels draw it)
        a.area = L.shape === 'needle' ? span * 2 * L.len * Math.sin(L.angle * DEG) : Math.ceil(span / L.every) * L.per * one;
        a.at = [along(a.pts, s0).p, along(a.pts, s0 + span / 2).p, a.pts[a.pts.length - 1].p];
        for (const p of a.at) for (let e = 0; e < 3; e++) { lo[e] = Math.min(lo[e], p[e]); hi[e] = Math.max(hi[e], p[e]); }
    }
    if (!leafy.length) return () => 1;
    const c = Math.max((Math.max(hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2]) + 0.01 * (S.fine || 1)) / 36, 0.08 * (S.fine || 1));
    const N = [0, 1, 2].map((e) => Math.ceil((hi[e] - lo[e]) / c) + 1), grid = new Float32Array(N[0] * N[1] * N[2]);
    const cell = (p) => { const i = Math.floor((p[0] - lo[0]) / c), j = Math.floor((p[1] - lo[1]) / c), k = Math.floor((p[2] - lo[2]) / c); return i < 0 || j < 0 || k < 0 || i >= N[0] || j >= N[1] || k >= N[2] ? -1 : (j * N[2] + k) * N[0] + i; };
    for (const a of leafy) for (const p of a.at) grid[cell(p)] += a.area / 3 / (c * c * c);
    let wsum = 0, open = 0; for (const s of SKY) { wsum += s[1]; open += s[1] * (1 - s[2] * crowd); }
    st.open = open / wsum;   // the share of the sky a tree in this stand has at its very top
    return (p) => {
        let got = 0;
        for (const [d, w, shut] of SKY) {
            let through = 0;
            for (let q = add(p, mul(d, 0.75 * c)), g = cell(q); g >= 0; q = add(q, mul(d, c)), g = cell(q)) through += grid[g] * c;
            got += w * (1 - shut * crowd) * Math.exp(-0.5 * through);
        }
        return got / wsum;
    };
}
// the two directions a cloud of points spreads in most, and how far (variance), from its covariance [xx, yy, zz, xy, xz, yz]
function spread(C) {
    const A = [[C[0], C[3], C[4]], [C[3], C[1], C[5]], [C[4], C[5], C[2]]], V = [[1, 0, 0], [0, 1, 0], [0, 0, 1]];
    for (let sweep = 0; sweep < 8; sweep++) for (const [p, q] of [[0, 1], [0, 2], [1, 2]]) {   // (Jacobi turns)
        if (Math.abs(A[p][q]) < 1e-12) continue;
        const th = 0.5 * Math.atan2(2 * A[p][q], A[q][q] - A[p][p]), cs = Math.cos(th), sn = Math.sin(th);
        for (let k = 0; k < 3; k++) { const a = A[k][p], b = A[k][q]; A[k][p] = cs * a - sn * b; A[k][q] = sn * a + cs * b; }
        for (let k = 0; k < 3; k++) { const a = A[p][k], b = A[q][k]; A[p][k] = cs * a - sn * b; A[q][k] = sn * a + cs * b; }
        for (let k = 0; k < 3; k++) { const a = V[k][p], b = V[k][q]; V[k][p] = cs * a - sn * b; V[k][q] = sn * a + cs * b; }
    }
    const o = [0, 1, 2].sort((a, b) => A[b][b] - A[a][a]), col = (i) => norm([V[0][i], V[1][i], V[2][i]]);
    let e1 = col(o[0]), e2 = col(o[1]);
    if (!(A[o[0]][o[0]] > 1e-10)) { e1 = [0, 1, 0]; e2 = [1, 0, 0]; }
    return [e1, e2, Math.max(A[o[0]][o[0]], 0), Math.max(A[o[1]][o[1]], 0)];
}
// A piece: what stands for a cloud of leaves (a shoot's, a bough's, a limb's, a crown's) once there is no room for
// its blades. The cloud is an ellipsoid (its middle c, its spread: the covariance of where its leaf area is, plus the
// reach of a leaf); from any side it shows as an ellipse, and of that ellipse the leaves cover a share (Beer-Lambert:
// leaves facing every way, half their area in the way). The piece is a kite (two triangles) of that covered area on
// the ellipse's axes, so a crown of pieces covers as much of the picture as its leaves do, from every side. Drawn
// here as seen along the cloud's thinnest way (the plane its leaves spread in most); a shader that knows the eye
// turns it to the eye (PIECE_GLSL, from the same numbers: pieceAttributes()).
const kite = (cov, area) => {   // a piece's half diagonals, seen along its cloud's thinnest way
    const [e1, e2, v1, v2] = spread(cov), E = 4 * Math.PI * Math.sqrt(Math.max(v1 * v2, 1e-12)), k = Math.sqrt(0.5 * Math.PI * (1 - Math.exp(-0.5 * area / E)));
    return [mul(e1, 2 * k * Math.sqrt(v1)), mul(e2, 2 * k * Math.sqrt(v2))];
};
function piece(m, c, cov, area, color, facing = [0, 0, 0]) {
    const [a, b] = kite(cov, area);
    m.tri(sub(c, a), add(c, a), add(c, b), color, 1); m.tri(sub(c, a), sub(c, b), add(c, a), color, 1); m.leaves++;
    m.pads.push(m.pos.length / 3 - 6, c[0], c[1], c[2], cov[0], cov[1], cov[2], cov[3], cov[4], cov[5], area, facing[0], facing[1], facing[2]);
}
const covOf = (M, r0) => { const c = mul(M.s, 1 / M.n); return [c, [M.c[0] / M.n - c[0] * c[0] + r0, M.c[1] / M.n - c[1] * c[1] + r0, M.c[2] / M.n - c[2] * c[2] + r0, M.c[3] / M.n - c[0] * c[1], M.c[4] / M.n - c[0] * c[2], M.c[5] / M.n - c[1] * c[2]]]; };
// How much of the picture a tree's leaves hide, seen level from three sides: the measure the pieces are fitted to.
// The picture is a grid of points over the tree (half: its reach from its foot; top: its height; FIT_CELLS a side):
// a point is hidden if any triangle holds it. A leaf smaller than the grid's step is hit as often as its area says,
// so the count is right on average whatever the leaves' size.
// tris: [positions, leaf flags] (the leaves' triangles as drawn), or pads: [the pads' numbers (m.pads), g] (each
// piece turned to the eye as the island turns it: PIECE_GLSL pieceAt, its leaf area taken g times over).
const FIT_VIEWS = [0, 60, 120], FIT_CELLS = 384;
function coverOf({ tris = null, pads = null }, half, top) {
    const n = FIT_CELLS, cell = Math.max(2 * half, top) / n, x0 = -0.5 * n * cell, out = [];
    for (const az of FIT_VIEWS) {
        const f = [Math.sin(az * DEG), 0, Math.cos(az * DEG)], r = [f[2], 0, -f[0]], full = new Uint8Array(n * n);
        const put = (ax, ay, bx, by, cx, cy) => {
            // (the grid's points in the triangle's box, each against its three sides)
            const i0 = Math.max(Math.ceil((Math.min(ax, bx, cx) - x0) / cell - 0.5), 0), i1 = Math.min(Math.floor((Math.max(ax, bx, cx) - x0) / cell - 0.5), n - 1), j0 = Math.max(Math.ceil(Math.min(ay, by, cy) / cell - 0.5), 0), j1 = Math.min(Math.floor(Math.max(ay, by, cy) / cell - 0.5), n - 1);
            const ux = bx - ax, uy = by - ay, vx = cx - bx, vy = cy - by, wx = ax - cx, wy = ay - cy;
            for (let j = j0; j <= j1; j++) { const sy = (j + 0.5) * cell; for (let i = i0; i <= i1; i++) {
                const sx = x0 + (i + 0.5) * cell, a = ux * (sy - ay) - uy * (sx - ax), b = vx * (sy - by) - vy * (sx - bx), c = wx * (sy - cy) - wy * (sx - cx);
                if ((a >= 0 && b >= 0 && c >= 0) || (a <= 0 && b <= 0 && c <= 0)) full[j * n + i] = 1;
            } }
        };
        if (tris) { const [P, leaf] = tris; for (let t = 0; t < P.length; t += 9) if (leaf[t / 3]) put(P[t] * r[0] + P[t + 2] * r[2], P[t + 1], P[t + 3] * r[0] + P[t + 5] * r[2], P[t + 4], P[t + 6] * r[0] + P[t + 8] * r[2], P[t + 7]); }
        if (pads) {
            const [Q, g] = pads;
            for (let q = 0; q < Q.length; q += 14) {
                const xx = Q[q + 4], yy = Q[q + 5], zz = Q[q + 6], xy = Q[q + 7], xz = Q[q + 8], yz = Q[q + 9];
                // (the spread as the eye sees it: across (r) and up; PIECE_GLSL, for an eye level with the tree and far off)
                const a = r[0] * (xx * r[0] + xz * r[2]) + r[2] * (xz * r[0] + zz * r[2]), b = xy * r[0] + yz * r[2], d = yy;
                const th = 0.5 * Math.atan2(2 * b, a - d), cs = Math.cos(th), sn = Math.sin(th);
                const l1 = Math.max(a * cs * cs + 2 * b * cs * sn + d * sn * sn, 1e-8), l2 = Math.max(a * sn * sn - 2 * b * cs * sn + d * cs * cs, 1e-8);
                const k = 2 * Math.sqrt(1.5708 * (1 - Math.exp(-0.5 * g * Q[q + 10] / (12.566 * Math.sqrt(l1 * l2)))));
                const mx = cs * k * Math.sqrt(l1), my = sn * k * Math.sqrt(l1), nx = -sn * k * Math.sqrt(l2), ny = cs * k * Math.sqrt(l2), cx = Q[q + 1] * r[0] + Q[q + 3] * r[2], cy = Q[q + 2];
                put(cx - mx, cy - my, cx + mx, cy + my, cx + nx, cy + ny); put(cx - mx, cy - my, cx - nx, cy - ny, cx + mx, cy + my);
            }
        }
        let s = 0; for (let i = 0; i < n * n; i++) s += full[i];
        out.push(s * cell * cell);
    }
    return out;   // (m2 hidden, a view)
}
// A tree's leaves as drawn in full (the close tree's budget), measured for fitting its coarser levels' pieces to:
// build(kind, seed, { ..., fit: reference(kind, seed, { crowd }) }).
export function reference(kind, seed = 42, opts = {}) {
    const t = build(kind, seed, { level: 'close', crowd: opts.crowd || 0, size: opts.size || 1, tris: opts.tris || 48000 });
    let half = 0; for (let i = 0; i < t.positions.length; i += 3) half = Math.max(half, Math.abs(t.positions[i]), Math.abs(t.positions[i + 2]));
    if (t.pads.length) return null;   // (already pieces at that budget: nothing finer to fit to)
    return { half: half * 1.1, top: t.top * 1.05, cover: coverOf({ tris: [t.positions, t.leaf] }, half * 1.1, t.top * 1.05) };
}
// per point, for a shader that turns the pieces to the eye: aPc (the piece's middle; which corner: 0, 1 the long
// axis' ends, 2, 3 the short one's; -1: not a piece's point), aPs (the spread's xx, yy, zz; the leaf area), aPt (xy, xz, yz),
// aPn (the mean of its leaves' facings, each a unit vector, the leaves seen from outside counting most: short where
// they face every way, near 1 long where they face one way)
export function pieceAttributes(t) {
    const n = t.positions.length / 3, aPc = new Float32Array(n * 4), aPs = new Float32Array(n * 4), aPt = new Float32Array(n * 3), aPn = new Float32Array(n * 3), P = t.pads, corner = [0, 1, 2, 0, 3, 1];
    for (let i = 0; i < n; i++) aPc[i * 4 + 3] = -1;
    for (let k = 0; k < P.length; k += 14) for (let e = 0; e < 6; e++) {
        const v = P[k] + e;
        aPc.set([P[k + 1], P[k + 2], P[k + 3], corner[e]], v * 4); aPs.set([P[k + 4], P[k + 5], P[k + 6], P[k + 10]], v * 4); aPt.set([P[k + 7], P[k + 8], P[k + 9]], v * 3); aPn.set([P[k + 11], P[k + 12], P[k + 13]], v * 3);
    }
    // (built toward a coarser budget: per point the pad its piece closes onto: aQ, five sets of four numbers laid as
    // the piece's own are: its middle and whether there is one (0: none); its spread's xx, yy, zz and its leaf area;
    // xy, xz, yz; its facing; its colour (sRGB, as colors))
    const Q = t.padTo;
    if (Q && Q.length) {
        const aQ = new Float32Array(n * 20);
        for (let k = 0, q = 0; k < P.length; k += 14, q += 17) if (Q[q]) for (let e = 0; e < 6; e++)
            aQ.set([Q[q + 1], Q[q + 2], Q[q + 3], 1, Q[q + 4], Q[q + 5], Q[q + 6], Q[q + 10], Q[q + 7], Q[q + 8], Q[q + 9], 0, Q[q + 11], Q[q + 12], Q[q + 13], 0, Q[q + 14], Q[q + 15], Q[q + 16], 0], (P[k] + e) * 20);
        return { aPc, aPs, aPt, aPn, aQ };
    }
    return { aPc, aPs, aPt, aPn };
}
// A leaf lets light through. The face of a blade turned from the sun is lit by what passes through the blade:
// LEAF_THROUGH of what the sunlit face gives back (a green leaf sends back about a tenth of the green light on it and
// lets nearly as much through). The same for the sky's light and the ground's on its two faces. Without it a leaf seen
// from under, or against the sun, had no sun at all: black crowns up a slope and toward the sun.
export const LEAF_THROUGH = 0.6, PIECE_TURN = 0.35;
export const PIECE_GLSL = `
// the light on the face n of a leaf (the face the eye sees), as a share of full sun (x) and of open sky and ground (y: 1 the sky, 0 the ground)
vec2 faceLight(vec3 n, vec3 s) {
    float d = dot(n, s);
    return vec2(d > 0.0 ? d : ${(-LEAF_THROUGH).toFixed(3)} * d, 0.5 + ${(0.5 * (1 - LEAF_THROUGH) / (1 + LEAF_THROUGH)).toFixed(4)} * n.y);
}
// a piece's point as the eye sees it (flora.js piece()): pc, ps, pt: pieceAttributes(); eye: in the tree's own space
vec3 pieceAt(vec4 pc, vec4 ps, vec3 pt, vec3 eye) {
    vec3 f = normalize(eye - pc.xyz);
    vec3 r = normalize(abs(f.y) > 0.999 ? vec3(1.0, 0.0, 0.0) : cross(vec3(0.0, 1.0, 0.0), f)), u = cross(f, r);
    vec3 Sr = vec3(ps.x * r.x + pt.x * r.y + pt.y * r.z, pt.x * r.x + ps.y * r.y + pt.z * r.z, pt.y * r.x + pt.z * r.y + ps.z * r.z);
    vec3 Su = vec3(ps.x * u.x + pt.x * u.y + pt.y * u.z, pt.x * u.x + ps.y * u.y + pt.z * u.z, pt.y * u.x + pt.z * u.y + ps.z * u.z);
    float a = dot(r, Sr), b = dot(r, Su), d = dot(u, Su);   // the spread as the eye sees it: its long and short axes
    float th = 0.5 * atan(2.0 * b, a - d), cs = cos(th), sn = sin(th);
    float l1 = max(a * cs * cs + 2.0 * b * cs * sn + d * sn * sn, 1e-8), l2 = max(a * sn * sn - 2.0 * b * cs * sn + d * cs * cs, 1e-8);
    float k = 2.0 * sqrt(1.5708 * (1.0 - exp(-0.5 * ps.w / (12.566 * sqrt(l1 * l2)))));
    vec3 major = (r * cs + u * sn) * k * sqrt(l1), minor = (u * cs - r * sn) * k * sqrt(l2);
    return pc.xyz + (pc.w < 0.5 ? -major : pc.w < 1.5 ? major : pc.w < 2.5 ? minor : -minor);
}
// where the leaves the eye sees of a piece are: the side of its cloud toward the eye (for the light that reaches them)
vec3 pieceFront(vec4 pc, vec4 ps, vec3 pt, vec3 eye) {
    vec3 f = normalize(eye - pc.xyz);
    vec3 Sf = vec3(ps.x * f.x + pt.x * f.y + pt.y * f.z, pt.x * f.x + ps.y * f.y + pt.z * f.z, pt.y * f.x + pt.z * f.y + ps.z * f.z);
    return pc.xyz + f * sqrt(max(dot(f, Sf), 0.0));
}
// The light on a piece, as a share of full sun (x) and of open sky and ground (y: 1 the sky, 0 the ground): its
// leaves' mean facing pn (turned to the eye, as a blade's is) as far as they face one way (pn's length), and for the
// rest leaves facing every way the eye can see: sun (1 + eye.sun) / 4, sky from a little above level.
// (As far as they face one way: the eye sees the lit faces of some and the far faces of the others, by where it is
// against that facing: half and half from the side, over PIECE_TURN each way. Not one face or the other outright:
// that put every crown above the eye's own height on its unlit side at once, a dark band across a slope from eye
// level up.)
vec2 pieceLight(vec3 pn, vec3 f, vec3 s) {
    float one = min(length(pn), 1.0);
    vec3 n = pn / max(length(pn), 1e-5);
    vec2 faced = mix(faceLight(-n, s), faceLight(n, s), smoothstep(${(-PIECE_TURN).toFixed(3)}, ${PIECE_TURN.toFixed(3)}, dot(n, f)));
    return mix(vec2(0.25 * (1.0 + dot(f, s)), 0.5 + 0.25 * f.y), faced, one);
}
`;
// The sun in the crown. The crown's own shade (crownLight) is the sky's light, the same under any sun; the sun's is by
// its direction: a point of the crown is lit through the leaves between it and the sun. The crown is taken as an
// ellipsoid evenly full of its leaves (build().crown: its middle's height, its radius, its half height, and how fast
// light dies in it: half its leaf area over its volume, per metre), so the side toward the sun is lit and the far
// side and the inside are not, whatever the sun's direction and however the tree is drawn (blade, pad or one piece).
// In a stand the neighbours stand in the way too: `stand` = (the canopy's top above the tree's foot, the same dying of
// light per metre for the stand as a whole; 0: a tree alone), a slab of leaves from the point up to the canopy's top.
export const SUN_GLSL = `
float crownSun(vec3 p, vec3 s, vec4 crown, vec2 stand) {   // p, s (to the sun, unit): in the tree's own space
    vec3 rad = vec3(crown.y, crown.z, crown.y), q = (p - vec3(0.0, crown.x, 0.0)) / rad, d = s / rad;
    float qq = min(dot(q, q), 1.0), qd = dot(q, d), dd = dot(d, d);
    float through = (-qd + sqrt(max(qd * qd - dd * (qq - 1.0), 0.0))) / dd;
    return exp(-crown.w * through - stand.y * max(stand.x - p.y, 0.0) / max(s.y, 0.15));
}
`;
// what a level draws of the tree that grew
const tubeTris = (pts, lv) => (pts.length - 1) * 2 * (pts[0].r < lv.ribbon ? 1 : pts[0].r < lv.sides[0] ? 3 : pts[0].r < lv.sides[1] ? 4 : pts[0].r < lv.sides[2] ? 6 : 9);
function draw(m, S, st, crowd) {
    const lightAt = crownLight(st, S, crowd), L = S.leaves, dead = hex('8d8778'), needles = L.shape === 'needle';
    for (const ax of st.axes) {
        ax.leafy = !ax.prop && (ax.order >= 1 || S.orders.length === 1) && ax.len <= L.span + 0.03 * (S.fine || 1);
        ax.light = lightAt(ax.at ? ax.at[1] : ax.pts[(ax.pts.length - 1) >> 1].p);
        ax.sun = Math.min(ax.light / (SUN * st.open), 1);
        // in less light than its kind can live on, a shoot keeps no leaves; a twig that is nothing but its leaves is shed
        ax.starved = ax.light < S.shadeLimit;
        if (ax.starved && ax.leafSeed !== null) st.starved++;
        ax.inLeaf = ax.leafSeed !== null && !ax.dead && !ax.starved;
    }
    {   // the crown as an ellipsoid (SUN_GLSL)
        let a = 0, y = 0, yy = 0, rr = 0;
        for (const ax of st.axes) if (ax.inLeaf) for (const p of ax.at) { a += ax.area / 3; y += ax.area / 3 * p[1]; yy += ax.area / 3 * p[1] * p[1]; rr += ax.area / 3 * (p[0] * p[0] + p[2] * p[2]); }
        if (a > 0) { const cy = y / a, ry = Math.max(2.24 * Math.sqrt(Math.max(yy / a - cy * cy, 0)), 0.3), r = Math.max(2.24 * Math.sqrt(rr / a / 2), 0.3); st.crown = [cy, r, ry, 0.5 * a / (4.19 * r * r * ry)]; }
    }
    // (a dead limb keeps its own wood and its main forks; the twigs are gone)
    // (a shoot wholly clothed in needles that are drawn as its outline needs no wood drawn under them)
    // (cut: of the axes drawn as ribbons, only those this large or larger, by what they show: thickness x length. The
    // largest wood is the last to go, at every budget: a limb drawn at one level is drawn at every finer one)
    const showing = (ax) => ax.r * ax.len;
    const wooden = (ax, lv, cut = 0) => !ax.hidden && !(ax.dead > 2 || ((ax.dead || ax.starved) && ax.leafy)) && !(ax.leafy && st.mode !== 'spray' && ((lv.brush && needles) || ax.r < (lv.drop || 0)))
        && !(cut > 0 && ax.order >= 1 && ax.pts[0].r < lv.ribbon && showing(ax) < cut);
    const stemLv = (lv) => ({ ...lv, ribbon: 0 });   // (a stem is never a ribbon)
    const tone = (sun) => CROWN_SHADE + (1 - CROWN_SHADE) * Math.pow(sun, 0.75);
    let lv = st.lv;
    if (lv.tris && st.mode !== 'spray') {
        // A level with a budget (tris): the same rules, made coarser by as much as this tree needs to come in under
        // it. A larger tree of a kind has the more leaf and wood (far more: every order of axis is longer and bears
        // more), and is drawn with larger blades and more of its twigs as ribbons, not with more triangles.
        // Leaves, where there is not room for two blades a shoot: pads. A pad stands for all the leaves of a shoot, or
        // of a bough and everything it bears, or of a whole limb, or of a stem and its whole crown: one piece (piece())
        // where those leaves are, as far as they spread, covering what they cover, its tone their light. Which axes are
        // summed up whole is by their leaf area: the ones with most are split into their branches' pads first, as far
        // as the budget goes. The wood inside a pad is not drawn.
        // the mean facing of a shoot's leaves: each leaf's face is turned as far up as its own direction lets it
        // (leavesAlong()); the mean round the shoot, at its end
        const facing = (ax) => {
            const q = ax.pts[ax.pts.length - 1], p = ax.pts[ax.pts.length - 2], d0 = norm(sub(q.p, p.p)), u = perp(d0), v = cross(d0, u), a = L.angle * DEG, f = [0, 0, 0];
            for (let k = 0; k < 8; k++) {
                const az = k * Math.PI / 4, d = norm(add(norm(add(mul(d0, Math.cos(a)), mul(add(mul(u, Math.cos(az)), mul(v, Math.sin(az))), Math.sin(a)))), [0, -L.droop, 0]));
                const n = sub(UP, mul(d, d[1])), l = len(n);
                if (l > 0.05) for (let e = 0; e < 3; e++) f[e] += n[e] / l / 8;
            }
            return f;
        };
        const leafyAxes = st.axes.filter((ax) => ax.inLeaf), brushed = needles && lv.brush;
        const leafRoom = lv.tris * (1 - lv.woodShare);
        let padTris = 0;
        if (leafRoom < (brushed ? 2.2 : 1.2) * leafyAxes.length) {   // (less than about a blade a shoot)
            const zero = () => ({ a: 0, la: 0, w: 0, t: 0, f: [0, 0, 0], n: 0, s: [0, 0, 0], c: [0, 0, 0, 0, 0, 0] });
            const put = (M, p, w) => { M.n += w; M.s[0] += w * p[0]; M.s[1] += w * p[1]; M.s[2] += w * p[2]; M.c[0] += w * p[0] * p[0]; M.c[1] += w * p[1] * p[1]; M.c[2] += w * p[2] * p[2]; M.c[3] += w * p[0] * p[1]; M.c[4] += w * p[0] * p[2]; M.c[5] += w * p[1] * p[2]; };
            const join = (M, K) => { M.a += K.a; M.la += K.la; M.w += K.w; M.t += K.t; for (let e = 0; e < 3; e++) M.f[e] += K.f[e]; M.n += K.n; for (let e = 0; e < 3; e++) M.s[e] += K.s[e]; for (let e = 0; e < 6; e++) M.c[e] += K.c[e]; };
            for (const ax of st.axes) { ax.own = zero(); ax.sub = zero(); if (ax.inLeaf) { ax.own.a = ax.area; ax.own.la = ax.area * ax.sun; ax.own.w = ax.area * ax.light; ax.own.t = ax.area * ax.light * tone(ax.sun); ax.own.f = mul(facing(ax), ax.own.w); for (const p of ax.at) put(ax.own, p, ax.area / 3); join(ax.sub, ax.own); } }
            for (let i = st.axes.length - 1; i >= 0; i--) for (const k of st.axes[i].kids) join(st.axes[i].sub, k.sub);   // (a branch is grown after its parent: backwards, the branches are summed first)
        // Start from one pad a stem; the pad of most leaf area is split into its branches' pads (and one for its own
            // end's leaves), again and again while the budget holds. Where the branches are more than what is left of
            // it, they are taken in runs along their parent (a stem's limbs: tiers of the crown), a pad a run.
            // (the same cut at every budget, as far as each goes: a coarser level's pads are made of a finer one's)
            const cut = (most) => {
            let pads = st.axes.filter((ax) => ax.order === 0 && ax.sub.a > 0).map((ax) => ({ ax, M: ax.sub, whole: [ax] }));
            if (pads.length > most) {   // (more stems than pads: the stems in runs, a pad a run)
                const runs = [];
                for (let g = 0; g < most; g++) {
                    const run = pads.slice(Math.round(g * pads.length / most), Math.round((g + 1) * pads.length / most)), M = zero();
                    for (const k of run) join(M, k.M);
                    runs.push({ ax: run[0].ax, M, whole: run.map((k) => k.ax) });
                }
                pads = runs;
            }
            for (;;) {
                let best = -1;
                for (let i = 0; i < pads.length; i++) if (pads[i].whole && pads[i].whole.length === 1 && pads[i].whole[0] === pads[i].ax && pads[i].ax.kids.some((k) => k.sub.a > 0) && (best < 0 || pads[i].M.a > pads[best].M.a)) best = i;
                if (best < 0 || pads.length >= most) break;
                const ax = pads[best].ax, kids = ax.kids.filter((k) => k.sub.a > 0), parts = kids.length + (ax.own.a > 0 ? 1 : 0), left = most - pads.length + 1;
                if (parts <= left) {
                    pads.splice(best, 1, ...kids.map((k) => ({ ax: k, M: k.sub, whole: [k] })), ...(ax.own.a > 0 ? [{ ax, M: ax.own, whole: null }] : []));
                } else {
                    if (left < 2) break;
                    const runs = [];
                    for (let g = 0; g < left; g++) {
                        const run = kids.slice(Math.round(g * kids.length / left), Math.round((g + 1) * kids.length / left)), M = zero();
                        if (!run.length) continue;
                        for (const k of run) join(M, k.sub);
                        if (g === left - 1) join(M, ax.own);
                        runs.push({ ax, M, whole: run, own: g === left - 1 && ax.own.a > 0 });
                    }
                    pads.splice(best, 1, ...runs);
                    break;
                }
            }
            return pads;
            };
            const padsFor = (tris) => Math.max(1, Math.floor(tris * (1 - lv.woodShare) / 2));
            const pads = cut(padsFor(lv.tris));
            st.pads = pads;
            // toward: the next coarser budget. Each pad here is part of one pad there (the one that holds its axis, or an
            // axis it grows from): `to`, whose numbers it carries, so that it can close onto it as the tree nears the step
            // (the island: woods.js, stand.js) and the two levels' leaves are the same picture at the step.
            if (st.toward && st.toward < lv.tris) {
                const coarse = cut(padsFor(st.toward)), inWhole = new Map(), own = new Map();
                coarse.forEach((c) => { for (const ax of c.whole || []) inWhole.set(ax, c); if (!c.whole || c.own) own.set(c.ax, c); });
                for (const ax of st.axes) for (const k of ax.kids) k.up = ax;
                for (const pad of pads) {
                    let to = (!pad.whole || pad.own) && own.get(pad.ax);
                    for (let ax = pad.whole ? pad.whole[0] : pad.ax; !to && ax; ax = ax.up) to = inWhole.get(ax);
                    pad.to = to || null;
                }
            }
            const hideUnder = (ax) => { for (const k of ax.kids) { k.hidden = true; hideUnder(k); } };
            // (what an axis a pad stands for bears is inside the pad; the axis itself, a limb of a run too, is wood like
            // any other: drawn if it is among the largest there is room for, whichever way the pads fell)
            for (const pad of pads) for (const k of pad.whole || []) hideUnder(k);
            padTris = st.pads.length * 2;
        }
        // Wood: what the leaves leave (at least the wood's share). Limbs stay tubes while tubes fit in half of it (else
        // thinner limbs turn ribbons too, tubes get fewer sides and pieces); then, where the ribbons are more than
        // there is room for, each is one straight piece (a bent limb too: more limbs before bent ones), and the
        // largest are drawn, as many as there is room for.
        const woodOf = (lv) => { let tubes = 0, ribbons = 0; for (const ax of st.axes) if (wooden(ax, lv)) { const l = ax.order === 0 ? stemLv(lv) : lv, n = tubeTris(thin(ax.pts, l, ax.curved), l); if (ax.order >= 1 && ax.pts[0].r < lv.ribbon) ribbons += n; else tubes += n; } return [tubes, ribbons]; };
        const share = st.pads ? Math.max(lv.tris * lv.woodShare, lv.tris - padTris) : lv.tris * lv.woodShare;
        let [tubes, ribbons] = woodOf(lv);
        for (let f = 1.25; tubes > 0.5 * share && f < 300; f *= 1.25) { lv = { ...st.lv, ribbon: st.lv.ribbon * f, drop: st.lv.drop * Math.sqrt(f), sides: st.lv.sides.map((v) => v * Math.sqrt(f)), seg: Math.round(st.lv.seg * Math.max(1, Math.sqrt(f) / 1.5)) }; [tubes, ribbons] = woodOf(lv); }
        const ribbonRoom = Math.max(share - tubes, 0.2 * share);
        st.twig = Math.max(1, ribbons / ribbonRoom);
        if (ribbons > ribbonRoom) { lv = { ...lv, straight: true }; [tubes, ribbons] = woodOf(lv); }
        if (ribbons > ribbonRoom) {
            let got = 0;
            for (const ax of st.axes.filter((ax) => ax.order >= 1 && ax.pts[0].r < lv.ribbon && wooden(ax, lv)).sort((a, b) => showing(b) - showing(a))) { got += tubeTris(thin(ax.pts, lv, ax.curved), lv); if (got > ribbonRoom) break; st.cut = showing(ax); }
            st.cut = st.cut || Infinity;
        }
        // Under 200 triangles the wood is counted out exactly: the stems as strips (strip(): two crossed while that
        // takes no more than six tenths of the wood's triangles, else one; the thickest first); then a stem's bend,
        // where it is wider than the stem itself (one more of its points: the same path as its tube's); then what is
        // left on the limbs that still show, the largest first, each one flat piece.
        // The same where the stems alone, as the least of tubes, are more than the wood's share at any budget (a
        // tussock's tillers, a clump's canes, a cushion's shoots: plants that are all stems).
        let counted = -1;
        if ((st.pads && lv.tris < 200) || tubes > share) {
            let room = Math.max(Math.round(share), 0);
            counted = room;
            const stems = st.axes.filter((ax) => ax.order === 0 && wooden(ax, lv)).sort((a, b) => b.r - a.r);
            st.stemAs = stems.length * 2 <= 0.6 * room ? 2 : 1;
            for (const ax of stems) if (room >= st.stemAs) { ax.keep = 1; room -= st.stemAs; }
            for (const ax of stems) if (ax.keep && room >= 2 * st.stemAs && ax.pts.length > 2 && weigh(ax.pts)[0].off > 2 * meanRadius(ax.pts)) { ax.keep = 2; room -= 2 * st.stemAs; }
            for (const ax of st.axes.filter((ax) => ax.order >= 1 && wooden(ax, st.lv)).sort((a, b) => showing(b) - showing(a))) if (room >= 2) { ax.keep = 1; room -= 2; }
            counted -= room;
        }
        const wood = counted >= 0 ? counted : tubes + Math.min(ribbons, ribbonRoom);   // (ribbonRoom: as it was before the ribbons were straightened; the tubes are the same)
        if (!st.pads) {
        const base = brushed ? lv.bristle : flatLeaf(L) ? Math.max(1, lv.blade * 0.0036 / (L.len * L.wid)) : L.shape === 'bundle' ? lv.bundle : lv.needle;
        // Leaves: what the wood leaves of the budget, all of it: a small tree, or one of few leaves, is drawn with
        // finer blades than the level's (down to every leaf its own), a large one with coarser.
        let fixed = 0; const leafy = [];
        for (const ax of leafyAxes) {
            if (brushed) fixed += 4;
            leafy.push([Math.ceil((ax.len - leafFrom(L, ax.len)) / L.every) * L.per, base * (1 + (lv.shade - 1) * (1 - ax.sun)), !flatLeaf(L) || (L.shape !== 'strap' && L.len / L.wid >= lv.one) || ax.sun < 0.35 ? 1 : L.shape === 'strap' ? 3 : 2]);
        }
        if (fixed > 0.7 * (lv.tris - wood)) { st.brushOne = true; fixed /= 2; }   // (a needle shoot's outline as one strip, not two crossed)
        const room = Math.max(lv.tris - wood - fixed, 0.1 * lv.tris), need = (c) => { let n = 0; for (const [count, k, tris] of leafy) n += count / Math.max(1, k * c) * (L.shape === 'bundle' && k * c <= 1 ? L.n || 3 : tris); return n; };
        let lo = 1 / (base * lv.shade), hi = 64;
        if (need(lo) <= room) hi = lo; else for (let i = 0; i < 24; i++) { const mid = Math.sqrt(lo * hi); if (need(mid) > room) lo = mid; else hi = mid; }
        st.coarser = hi;
        }
    }
    st.used = lv;
    for (let id = 0; id < st.axes.length; id++) {
        const ax = st.axes[id];
        m.cur = id;
        if (st.stemAs) {
            if (ax.keep && ax.order === 0) stemStrip(m, thin(ax.pts, lv, false, ax.keep), meanRadius(ax.pts), ax.bark, jitter(st.bark, ax.bark * 0.8), st.stemAs === 2);
            else if (ax.keep) tube(m, [ax.pts[0], ax.pts[ax.pts.length - 1]], ax.dead ? jitter(dead, ax.bark) : jitter(st.bark, ax.bark * 0.8), { ...lv, ribbon: Infinity }, Math.abs(ax.pts[0].p[0] * 73.1 + ax.pts[0].p[1] * 19.7) % 6.2832);
        } else if (wooden(ax, lv, st.cut)) {
            const l = ax.order === 0 ? stemLv(lv) : lv, pts = thin(ax.pts, l, ax.curved);
            // (the stems and limbs: the light at each point: the bark under the crown is in its shade)
            if (ax.order <= 1 && !ax.dead && !ax.prop) for (let i = 0; i < pts.length; i++) pts[i] = { ...pts[i], tone: 0.55 + 0.45 * Math.min(lightAt(pts[i].p) / (SUN * st.open), 1) };
            const p0 = ax.pts[0].p;
            tube(m, pts, ax.dead ? jitter(dead, ax.bark) : jitter(st.bark, ax.bark * (ax.order <= 1 ? 1 : 0.55 + 0.45 * ax.sun)), l, Math.abs(p0[0] * 73.1 + p0[1] * 19.7 + p0[2] * 41.3) % 6.2832);
        }
        if (ax.inLeaf && !st.pads) leavesAlong(m, ax, L, jitter(st.leaf, tone(ax.sun)), st);
    }
    const r0 = Math.pow(Math.max(0.5 * L.len * Math.sin(L.angle * DEG), 0.03 * (S.fine || 1)), 2);   // (a leaf's own reach, in every direction)
    // a pad's numbers: where its leaves are and how far they spread, their area, colour and mean facing
    // its colour: its leaves' as they are seen from outside: each shoot's by how open it is to the sky (the leaves
    // deep in the cloud are behind the others), with the share of this year's lighter leaves the blades have
    const look = ({ ax, M }) => {
        const [c, cov] = covOf(M, r0), k = M.t / Math.max(M.w, 1e-9) * (0.85 + 1.5 * (ax.bark - 0.9)), f = st.traits.flush;
        return { c, cov, area: M.a, color: [st.leaf[0] * k * (1 + 0.3 * ((1 + 0.3 * f) * (1 + 0.25 * f) - 1)), st.leaf[1] * k * (1 + 0.09 * f), st.leaf[2] * k * (1 + 0.3 * ((1 + 0.3 * f) * (1 - 0.2 * f) - 1))], facing: mul(M.f, 1 / Math.max(M.w, 1e-9)) };
    };
    for (const pad of st.pads || []) {
        m.cur = st.axes.indexOf(pad.ax);
        const l = look(pad);
        piece(m, l.c, l.cov, l.area, l.color, l.facing);
        // (the pad it closes onto at the next coarser budget: 17 numbers a pad, the first whether there is one)
        if (st.toward) { const t = pad.to ? look(pad.to) : null; m.padTo.push(...(t ? [1, ...t.c, ...t.cov, t.area, ...t.facing, ...t.color] : Array(17).fill(0))); }
    }
}

// the prop roots of a mangrove: each leaves the stem, arches out and down to the mud, most fork on the way
function props(m, S, rnd, st, lean) {
    const P = S.props, root = (from, az, reach, r, fork) => {
        const out = [Math.cos(az), 0, Math.sin(az)], pts = [], n = 9;
        for (let i = 0; i <= n; i++) {
            const t = i / n, x = reach * Math.pow(t, 0.75), y = from[1] * (1 - Math.pow(t, 1.9)) + 0.12 * Math.sin(Math.PI * t) * reach;
            pts.push({ p: [from[0] + out[0] * x, Math.max(y, -0.15) * (i === n ? 0 : 1) - (i === n ? 0.15 : 0), from[2] + out[2] * x], r: r * (1 - 0.45 * t) });
        }
        st.axes.push({ pts, order: 1, prop: true, len: reach, r, bark: 0.85 + 0.25 * rnd(), curved: true, dead: 0, leafSeed: null, light: 1, sun: 1, kids: [] }); m.axes[5]++;
        if (fork && rnd() < P.fork) { const k = 4 + Math.floor(rnd() * 3); root(pts[k].p, az + (rnd() < 0.5 ? -1 : 1) * (0.5 + 0.5 * rnd()), reach * 0.45 * (0.7 + 0.6 * rnd()), pts[k].r * 0.75, false); }
    };
    let phi = rnd() * 6.283;
    for (let i = 0; i < P.n; i++) {
        phi += 137.5 * DEG;
        const y = P.y[0] + (P.y[1] - P.y[0]) * (i + rnd()) / P.n;
        root([lean[0] * y, y, lean[2] * y], phi, (P.reach[0] + (P.reach[1] - P.reach[0]) * (y - P.y[0]) / (P.y[1] - P.y[0])) * (0.8 + 0.4 * rnd()), S.radius * (0.3 + 0.2 * rnd()), true);
    }
}

// the palm: no branching at all. A column of old leaf scars, old leaf bases under the crown, and one spiral of
// fronds: the youngest upright in the middle, each older one lower, the oldest hanging; each frond a rachis
// bending under its weight with leaflets in pairs, the lowest pairs short spines.
function palm(m, S, rnd, st) {
    const pts = [], n = 42, lean = norm([0.05 * (rnd() - 0.5), 1, 0.05 * (rnd() - 0.5)]);
    for (let i = 0; i <= n; i++) {
        const t = i / n, ring = i % 2 ? 1.0 : 0.93;   // the rings of leaf scars
        pts.push({ p: mul(lean, t * S.trunk), r: S.radius * ring * (1 + 0.35 * Math.exp(-t * S.trunk / 0.5) + 0.12 * Math.max(0, t - 0.85) / 0.15) });
    }
    // A budget (tris): the leaflet pairs are thinned (one for up to 6); under that a frond is two strips, its two
    // rows of leaflets (a shallow V), then one flat strip, of fewer pieces; then one frond is drawn for several. The
    // column gets a share of the budget in pieces and sides; the old leaf bases go with the leaflets.
    // Under 60 triangles the column is a blade (two crossed, then one); and where there is not room for a strip for
    // every eighth frond, the crown is pieces (piece()): the fronds in as many sectors round the column as there is room for.
    // (stipe: the bare stalk's share of a frond; pinna: how a leaflet leaves the rachis: forward, sideways, upward, and how much more upward by its own number)
    const stipe = S.stipe ?? 0.06, PN = S.pinna || [0.62, 0.78, 0.32, 0.2];
    let lv = st.lv, strip = 0, frondOne = 1, basesOn = true, colAs = 0, sectors = null;
    if (lv.tris && lv.tris < 60) {
        colAs = S.rosette ? 0 : lv.tris >= 8 ? 2 : 1; basesOn = false;
        const room = lv.tris - colAs;
        if (room < 24) { sectors = Array.from({ length: Math.max(1, Math.floor(room / 2)) }, () => ({ a: 0, n: 0, s: [0, 0, 0], c: [0, 0, 0, 0, 0, 0] })); strip = 11; frondOne = Infinity; }
        else { strip = 11; frondOne = S.fronds * 2 / room; }
    } else if (lv.tris) {
        const F = S.fronds, col = S.rosette ? 0 : Math.max(12, 0.12 * lv.tris), sides = col >= 500 ? 9 : col >= 200 ? 6 : col >= 60 ? 4 : 3;
        lv = { ...lv, sides: sides === 9 ? [0, 0, 0] : sides === 6 ? [0, 0, 9] : sides === 4 ? [0, 9, 9] : [9, 9, 9], seg: Math.max(1, Math.ceil(n / Math.max(1, Math.floor(col / (2 * sides))))) };
        const room = lv.tris - col;
        let stride = 0;
        for (let k = 1; k <= 6 && !stride; k++) if (F * (2 * Math.ceil(S.pairs / k) + (k < 3 ? 6 * lv.frondSegs : 8)) + 2 * S.bases <= room) stride = k;
        if (stride) lv = { ...lv, pairStride: stride, ribbon: stride < 3 ? 0 : 1, frondSegs: stride < 3 ? lv.frondSegs : 4 };
        else {
            basesOn = false;
            for (const [halves, pieces] of [[2, 4], [2, 3], [2, 2], [1, 3], [1, 2], [1, 1]]) if (!strip && F * 2 * halves * pieces <= room) strip = halves * 10 + pieces;
            if (!strip) { strip = 11; frondOne = F * 2 / Math.max(room, 2); }
        }
    } else lv = { ...lv, seg: Math.min(lv.seg, 3) };
    m.cur = 0;
    if (S.rosette) ;   // (a fern: the fronds rise from the ground)
    else if (colAs) stemStrip(m, [pts[0], pts[n]], meanRadius(pts), 1, jitter(st.bark, 0.8), colAs === 2);
    else tube(m, thin(pts, { ribbon: 0, seg: lv.seg }), st.bark, { ...lv, ribbon: 0 });
    m.axes[0]++; m.cur = -1;
    const top = mul(lean, S.trunk);
    let phi = rnd() * 6.283;
    for (let i = 0; i < S.bases; i++) {   // cut leaf bases: the "pineapple" below the crown
        phi += S.turn * DEG;
        const y = S.trunk - 1.5 * (i / S.bases), out = [Math.cos(phi), 0, Math.sin(phi)], b = add(mul(lean, y), mul(out, S.radius * 0.95));
        const d = norm(add(out, [0, 0.9, 0])), s = perp(d);
        const e = add(b, mul(d, 0.3 + 0.2 * rnd())), tone = 0.8 + 0.3 * rnd();
        if (!basesOn) continue;
        m.tri(add(b, mul(s, 0.09)), sub(b, mul(s, 0.09)), e, jitter(st.bark, tone), 0);
        m.tri(add(b, mul(s, 0.09)), e, add(add(b, mul(out, 0.1)), mul(d, 0.1)), jitter(st.bark, 0.7), 0);
    }
    for (let i = 0; i < S.fronds; i++) {
        phi += S.turn * DEG;
        const age = i / (S.fronds - 1), el = (S.erect + (S.hang - S.erect) * Math.pow(age, 1.25)) * DEG * (0.94 + 0.12 * rnd());
        const out = [Math.cos(phi), 0, Math.sin(phi)], L = S.frondLen * (0.82 + 0.3 * rnd()) * (0.75 + 0.25 * Math.sin(Math.PI * Math.min(age * 1.6 + 0.2, 1)));
        let d = norm(add(mul(lean, Math.cos(el)), mul(out, Math.sin(el)))), p = add(top, mul(out, S.radius * 0.5 * age)), R = [], segs = 14;
        for (let k = 0; k <= segs; k++) {
            R.push({ p, r: (S.rachis || 0.045) * (1 - 0.85 * k / segs), s: k / segs * L, d });
            d = norm(add(d, [0, -0.055 * (0.4 + age) * (k / segs + 0.3), 0]));   // the rachis arches under its own weight
            p = add(p, mul(d, L / segs));
        }
        if (!strip) { const keep = []; for (let k = 0; k <= lv.frondSegs; k++) keep.push(R[Math.round(k * segs / lv.frondSegs)]); tube(m, keep, jitter(st.leaf, 0.7), lv, phi); } m.axes[1]++;
        const color = jitter(st.leaf, (0.8 + 0.3 * rnd()) * (1 - 0.25 * Math.max(0, age - 0.8) / 0.2));
        if (sectors) {   // (a frond's leaf area: its leaflets', laid along it)
            const M = sectors[Math.floor((phi / (2 * Math.PI) % 1) * sectors.length) % sectors.length], area = S.pairs * 2 * S.leaflet[0] * 0.8 * S.leaflet[1] / 2 * (L / S.frondLen);
            for (const k of [3, 6, 9, 12, 14]) { const p = R[k].p, w = area / 5; M.a += w; M.n += w; for (let e = 0; e < 3; e++) M.s[e] += w * p[e]; M.c[0] += w * p[0] * p[0]; M.c[1] += w * p[1] * p[1]; M.c[2] += w * p[2] * p[2]; M.c[3] += w * p[0] * p[1]; M.c[4] += w * p[0] * p[2]; M.c[5] += w * p[1] * p[2]; }
        }
        const drawn = rnd() * frondOne < 1;   // (one frond for several: by the frond's own number)
        if (strip && drawn) {
            // the frond as strips: at each piece's end the rachis and the leaflets' tips either side (as far out and up as they stand)
            const halves = Math.floor(strip / 10), pieces = strip % 10, wideBy = Math.sqrt(frondOne), dark = jitter(color, 0.85); let prev = null;
            for (let k = 0; k <= pieces; k++) {
                const t = stipe + (1 - stipe) * k / pieces, q = along(R, t * L);
                let side = cross(q.d, UP); side = norm(len(side) < 0.05 ? cross(q.d, out) : side);
                const upv = cross(side, q.d), ll = k === pieces ? 0.02 : S.leaflet[0] * (t < S.spines ? 0.35 : 0.55 + 0.45 * Math.sin(Math.PI * Math.min((t - S.spines) / (1 - S.spines) * 0.9 + 0.1, 1))) * wideBy;
                const rise = add(mul(upv, halves === 2 ? 0.42 * ll * PN[2] / 0.32 : 0), [0, -0.15 * ll, 0]);
                const cur = [add(add(q.p, mul(side, -0.78 * ll)), rise), q.p, add(add(q.p, mul(side, 0.78 * ll)), rise)];
                if (prev) {
                    if (halves === 2) { m.tri(prev[0], prev[1], cur[1], color, 1); m.tri(prev[0], cur[1], cur[0], color, 1); m.tri(prev[1], prev[2], cur[2], dark, 1); m.tri(prev[1], cur[2], cur[1], dark, 1); }
                    else { m.tri(prev[0], prev[2], cur[2], color, 1); m.tri(prev[0], cur[2], cur[0], color, 1); }
                }
                prev = cur;
            }
            m.leaves++;
        }
        for (let k = 0; k < S.pairs; k++) {
            const t = stipe + (1 - stipe) * (k + 0.5) / S.pairs, q = along(R, t * L);
            let side = cross(q.d, UP); side = norm(len(side) < 0.05 ? cross(q.d, out) : side);
            const upv = cross(side, q.d), spine = t < S.spines;
            const ll = spine ? 0.14 : S.leaflet[0] * (0.55 + 0.45 * Math.sin(Math.PI * Math.min((t - S.spines) / (1 - S.spines) * 0.9 + 0.1, 1))) * (0.85 + 0.3 * rnd());
            if (strip || k % lv.pairStride) { rnd(); rnd(); continue; }   // (its numbers are used up either way)
            for (const sg of [-1, 1]) {
                // a leaflet leaves the rachis forward and a little upward (the frond is a shallow V), and droops at its end
                const ld = norm(add(add(mul(q.d, PN[0]), mul(side, sg * PN[1])), mul(upv, PN[2] + PN[3] * rnd())));
                const w = mul(q.d, (spine ? 0.006 : S.leaflet[1]) * lv.pairStride / 2), tip = add(add(q.p, mul(ld, ll)), [0, spine ? 0 : -(S.pinnaDroop ?? 0.22) * ll, 0]);
                m.tri(sub(q.p, w), add(q.p, w), tip, color, 1); m.leaves++;
            }
        }
        st.tips.push(R[segs].p);
    }
    for (const M of sectors || []) if (M.a > 0) { const [c, cov] = covOf(M, 0.05); piece(m, c, cov, M.a, jitter(st.leaf, 0.8), [0, 0.5, 0]); }
    st.top = S.trunk + S.frondLen * 0.9;
    { const r = 0.75 * S.frondLen, ry = 0.5 * S.frondLen; st.crown = [S.trunk + 0.1 * S.frondLen, r, ry, 0.5 * S.fronds * S.pairs * S.leaflet[0] * S.leaflet[1] * 0.8 / (4.19 * r * r * ry)]; }
}

// A tree's own size and how it grew. size: its age and vigour (1: the species' full size). crowd: 0 grown in the
// open .. 1 grown in closed forest: taller, the lower limbs shed (a clear stem to half its height), the limbs that remain
// shorter and more upright (a narrower, higher crown), fewer stems from the base. Each tree also has its own
// height of the species' (0.85 .. 1.15, by its seed).
function habit(S, crowd, size, own, tr) {
    if (S.palm) return { ...S, radius: S.radius * (0.5 + 0.5 * tr.girth), trunk: S.trunk * size * own * (1 + 0.3 * crowd), frondLen: S.frondLen * Math.sqrt(size) * (0.6 + 0.4 * tr.reach), hang: S.hang + 2 * tr.angle,
        fronds: Math.round(S.fronds * tr.dense * tr.dense) };
    const orders = S.orders.map((o) => ({ ...o }));
    const small = S.fine || 1, leaves = { ...S.leaves, span: S.leaves.span * tr.leafy, clear: 0.02 * small }, few = (S.stems || 1) / tr.stems;
    // (a plant that is nothing but stems, or whose limbs are forks, has no crown on a stem to raise or thin)
    if (!orders[1] || orders[1].end) return { ...S, orders, leaves, height: S.height * size * own * (1 + 0.3 * crowd), radius: S.radius * size * own * tr.girth * Math.sqrt(few), base: S.base && S.base * size * own,
        stems: Math.max(1, Math.round(tr.stems * (1 - 0.6 * crowd))), lean: S.lean.map((a) => a * tr.lean * (1 - 0.7 * crowd)) };
    orders[1].ratio *= tr.reach; orders[1].angle = orders[1].angle.map((a) => a + tr.angle);
    orders[1].from = Math.min(Math.max(orders[1].from + tr.clear, 0.12), 0.7);
    for (let k = 2; k < orders.length; k++) orders[k].every /= tr.dense;
    // (fewer stems than its kind's usual: each the thicker and with the more limbs: about as much leaf in all)
    orders[1].every /= few;
    const from = orders[1].from + (Math.max(0.5, orders[1].from + 0.1) - orders[1].from) * crowd;   // (the crown: the stem's upper half)
    orders[1].every *= (orders[1].to - from) / (orders[1].to - orders[1].from);   // (as many limbs, on the stem's upper part)
    orders[1].from = from;
    orders[1].ratio *= 1 - 0.2 * crowd;
    orders[1].angle = orders[1].angle.map((a) => a - 12 * crowd);
    return { ...S, orders, leaves, height: S.height * size * own * (1 + 0.3 * crowd), radius: S.radius * size * own * tr.girth * Math.sqrt(few) * (1 + 0.1 * crowd), base: S.base && S.base * size * own,
        stems: Math.max(1, Math.round(tr.stems * (1 - 0.6 * crowd))), lean: S.lean.map((a) => a * tr.lean * (1 - 0.7 * crowd)) };   // (in a stand the stems go straight up for the light)
}
// (a level's thicknesses are a tree's: a fine plant's are as much finer as it is)
const fineLevel = (lv, f) => f === 1 ? lv : { ...lv, sides: lv.sides.map((v) => v * f), ribbon: lv.ribbon * f, drop: (lv.drop || 0) * f };
export function build(kind, seed = 42, opts = {}) {
    const rnd0 = counter(seed * 7919 + KINDS.indexOf(kind) * 104729 + 1);
    const tr = { ...traits(kind, seed), ...(opts.traits || {}) }, crowd = opts.crowd || 0;   // (opts.traits: any of them set by hand)
    const S = habit(SPECIES[kind], crowd, opts.size || 1, 0.85 + 0.3 * rnd0(), tr), rnd = rnd0, m = mesh();
    const leafCol = hex(S.leaf); leafCol[0] *= tr.tone * (1 + 0.11 * tr.hue); leafCol[1] *= tr.tone; leafCol[2] *= tr.tone * (1 - 0.25 * tr.hue);
    const st = { toward: opts.toward || 0, bark: hex(S.bark), leaf: leafCol, tips: [], top: 0, mode: opts.leaves || 'literal', lv: fineLevel(opts.tris ? { ...LEVELS[opts.level || 'close'], tris: opts.tris } : LEVELS[opts.level || 'literal'], S.fine || 1),   // (opts.tris: the level's budget set by hand)
        axes: [], traits: tr, sideDir: [Math.cos(tr.sideAz), Math.sin(tr.sideAz)], rndLife: counter(seed * 92821 + 3), starved: 0 };
    if (S.palm) palm(m, S, rnd, st);
    else {
        let phi = rnd() * 6.283;
        for (let k = 0; k < S.stems; k++) {
            // (base: the stems over a patch of ground, evenly (each a golden angle on from the last, further out), leaning
            // the more the nearer the edge, and shorter there by `dome`)
            const out = S.base ? Math.sqrt((k + 0.5) / S.stems) : 0;
            phi += S.base ? 2.39996 + 0.5 * (rnd() - 0.5) : 2 * Math.PI / S.stems * (0.8 + 0.4 * rnd());
            const lean = (S.lean[0] + (S.lean[1] - S.lean[0]) * (S.base ? Math.min(out * (0.7 + 0.6 * rnd()), 1) : S.stems > 1 ? rnd() : 0.5)) * DEG;
            const d = [Math.sin(lean) * Math.cos(phi), Math.cos(lean), Math.sin(lean) * Math.sin(phi)];
            const L = S.height * (k === 0 ? 1 : S.stemLen[0] + (S.stemLen[1] - S.stemLen[0]) * rnd()) * (1 - (S.dome || 0) * out * out);
            const base = S.base ? [Math.cos(phi) * S.base * out, 0, Math.sin(phi) * S.base * out] : S.stems > 1 ? [Math.cos(phi) * S.radius * 1.2, 0, Math.sin(phi) * S.radius * 1.2] : [0, 0, 0];
            if (S.props) props(m, S, rnd, st, d);
            shoot(m, S, { p: base, d, len: L, r: S.radius * (k === 0 ? 1 : 0.6 + 0.3 * rnd()) * (S.props ? 0.8 : 1), order: 0 }, rnd, st);
        }
        if (S.props) for (let i = 0; i < S.props.drops; i++) {   // aerial roots let down from the limbs
            const t = st.tips[Math.floor(rnd() * st.tips.length)];
            if (t[1] > 1.5 && t[1] < S.height * 0.6 && !(st.lv.tris < 3000)) { tube(m, [{ p: t, r: 0.012 }, { p: [t[0] + 0.1 * (rnd() - 0.5), t[1] * 0.5, t[2] + 0.1 * (rnd() - 0.5)], r: 0.01 }, { p: [t[0], -0.1, t[2]], r: 0.008 }], st.bark, st.lv); m.axes[5]++; }
        }
        draw(m, S, st, crowd);
    }
    // The crown's own shade is the light worked out in the crown (crownLight), a property of the tree, the same
    // under any sun. The palm has no shoots to work it out for: its leaflets are darkened by how far in they are.
    if (S.palm && !m.pads.length) {
        const P = m.pos, C = m.col, n = P.length / 9, c = [0, 0, 0]; let k = 0;
        for (let t = 0; t < n; t++) if (m.leaf[t * 3]) { c[0] += P[t * 9]; c[1] += P[t * 9 + 1]; c[2] += P[t * 9 + 2]; k++; }
        if (k) {
            c[0] /= k; c[1] /= k; c[2] /= k;
            const ds = [];
            for (let t = 0; t < n; t += 7) if (m.leaf[t * 3]) ds.push(Math.hypot(P[t * 9] - c[0], P[t * 9 + 1] - c[1], P[t * 9 + 2] - c[2]));
            ds.sort((a, b) => a - b);
            const R = ds[Math.floor(ds.length * 0.9)] || 1;
            for (let t = 0; t < n; t++) if (m.leaf[t * 3]) {
                const d = Math.hypot(P[t * 9] - c[0], P[t * 9 + 1] - c[1] + 0.25 * R, P[t * 9 + 2] - c[2]) / R, x = Math.min(Math.max((d - 0.3) / 0.55, 0), 1);
                const f = CROWN_SHADE + (1 - CROWN_SHADE) * x * x * (3 - 2 * x);
                for (let e = 0; e < 9; e++) C[t * 9 + e] *= f;
            }
        }
    }
    // fit: the pieces hide as much of the picture as the tree's leaves do drawn in full (reference()). A piece's cover
    // is worked out as if its leaves faced every way (half their area in the way of any view), which a kind's own
    // leaves do not, nor do leaves drawn larger than life (a heath's shoots as outlines): a laurel's pieces hid 1.3
    // times what its leaves hide, a heath's half. Every piece's leaf area is counted the same number of times over,
    // the number that makes the tree's cover the reference's, on average over three sides. (A piece's spread does
    // not do it: a piece is a thin cloud, whose cover is its leaves', whatever room they are in.)
    if (opts.fit && m.pads.length) {
        const want = opts.fit.cover.reduce((a, b) => a + b, 0), got = (g) => coverOf({ pads: [m.pads, g] }, opts.fit.half, opts.fit.top).reduce((a, b) => a + b, 0);
        let lo = 0.1, hi = 20;
        if (want > 0) {
            for (let i = 0; i < 10; i++) { const mid = Math.sqrt(lo * hi); if (got(mid) < want) lo = mid; else hi = mid; }
            // (at an end of the range the leaves' area cannot do it, a moss cushion's pieces for one: left as worked out)
            const g = Math.sqrt(lo * hi), P = m.pads, found = g > 0.11 && g < 18;
            if (found) st.fitted = g;
            for (let q = 0; found && q < P.length; q += 14) {
                P[q + 10] *= g;
                const c = [P[q + 1], P[q + 2], P[q + 3]], [a, b] = kite(P.slice(q + 4, q + 10), P[q + 10]), v = P[q] * 3;
                [sub(c, a), add(c, a), add(c, b), sub(c, a), sub(c, b), add(c, a)].forEach((p, k) => { m.pos[v + k * 3] = p[0]; m.pos[v + k * 3 + 1] = p[1]; m.pos[v + k * 3 + 2] = p[2]; });
            }
        }
    }
    // a leafy shoot's end on the tree's +x side at mid height: where to stand to look at the leaves
    let focus = st.tips[0], best = -1e9;
    for (const t of st.tips) { const v = t[0] - 0.5 * Math.abs(t[1] - 0.55 * st.top) - 0.3 * Math.abs(t[2]); if (v > best) { best = v; focus = t; } }
    let top = 0; for (let i = 1; i < m.pos.length; i += 3) if (m.pos[i] > top) top = m.pos[i];   // (as drawn: the leaves may stand over the stems)
    return { kind, name: S.name, layer: S.layer || 'tree', top, positions: new Float32Array(m.pos), colors: new Float32Array(m.col), pads: m.pads, padTo: m.padTo, crown: st.crown || [0.6 * st.top, 0.3 * st.top, 0.3 * st.top, 0], leaf: new Float32Array(m.leaf), card: new Float32Array(m.card), axisOf: new Int32Array(m.own), axes: st.axes.map((a) => [a.order, a.r, a.len, a.prop ? 1 : 0]), height: st.top, focus, close: S.close, radius: S.radius,
        traits: tr, stats: { leaves: m.leaves, leafTriangles: m.leafTris, woodTriangles: m.wood, axes: m.axes.slice(), starved: st.starved, coarser: st.coarser || 1, fitted: st.fitted || 1, pads: st.pads ? st.pads.length : 0, ribbon: st.used ? st.used.ribbon : 0, twig: st.twig || 1, lights: st.axes.filter((a) => a.leafSeed !== null).map((a) => a.light) } };
}
// A stand: n x n trees of a kind (or kinds, turn about by their own numbers) about `spacing` m apart, each off its
// lattice point by up to 0.35 of the spacing, each its own seed and size. -> [{ kind, seed, x, z, size, yaw }]
// under: { kinds, spacing }: a lower layer between them on its own closer lattice, each smaller (0.5 .. 0.8) and marked under.
export function stand(kinds, n, spacing, seed = 1, under = null) {
    const rnd = counter(seed * 2654435761 + 17), out = [];
    if (under) { const u = stand(under.kinds, Math.round(n * spacing / under.spacing), under.spacing, seed + 7919); for (const o of u) { o.size = 0.5 + 0.3 * (o.size - 0.8) / 0.35; o.under = true; out.push(o); } }
    for (let j = 0; j < n; j++) for (let i = 0; i < n; i++) out.push({ kind: kinds[Math.floor(rnd() * kinds.length)], seed: 1 + Math.floor(rnd() * 1e6),
        x: (i - (n - 1) / 2 + 0.7 * (rnd() - 0.5)) * spacing, z: (j - (n - 1) / 2 + 0.7 * (rnd() - 0.5)) * spacing, size: 0.8 + 0.35 * rnd(), yaw: rnd() * 2 * Math.PI });
    return out;
}
export default { SPECIES, KINDS, TREES, LEVELS, VARY, traits, build, reference, stand, pieceAttributes, PIECE_GLSL, SUN_GLSL, sprayUniforms, LEAF_SPRAY_GLSL };
