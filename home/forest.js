// The forest from near to the edge of the island: crowns placed and drawn on
// the GPU, so every wooded slope in view wears trees out to the horizon at a
// cost of two triangles per crown and no work on the CPU.
//
// Where crowns stand: once, at load, the baked ground is drawn from straight
// above into two island-wide textures (the top view): the height of the top
// surface, and the 3D ecology's tree cover and baked light (sky, sun) on it,
// exactly as the mesh carries them (surface.py). The ecology's island-wide
// tree image (build-tiles.py: eco-trees.png) gives the tree layer's colour and
// dominant type; eco-cover.png the stand height.
//
// How: rings of candidate spots around the viewer, each `cells` x `cells`,
// each ring's spacing twice the one inside it. A spot holds a crown with
// probability = tree cover (fixed hash of the spot: no seed, the same crowns
// every time), of the dominant type's shape (crown width and depth as shares
// of the tree's height, so crowns are as tall as the trees are), standing on
// the top view's ground. Far rings keep fewer, slightly larger crowns
// (`growth`); where the rings overlap each crown of the inner ring fades out
// at its own distance while the outer ring's fade in (no band, no pop).
// Crowns smaller than `minPixels` on screen are left to the ground's colour
// (terrain.js), which carries the forest from there.
//
// What a crown looks like: a card that faces the viewer, sized to the crown
// seen from the viewer's elevation (a tall ellipse from the side, a disc from
// above), drawn as a cluster of leaf tufts: each tuft a lit dome with its own
// normal, the crown as a whole lit as a ball, its underside and inside darker,
// its edge the tufts' outline. Lit by the scene's sun and sky, times the light
// baked where it stands (terrain shadows, hidden sky).
import * as THREE from 'three';
import { createStand, LEAF_GLSL, STAND_DEFAULTS } from './stand.js';
import { createWoods, WOODS_DEFAULTS } from './woods.js';
import F from './flora.js';

// angular crowns: how a kind of tree's triangles are laid (types[].form; ANG_BEGIN_VERTEX)
const FORMS = ['dome', 'tiers', 'fronds', 'weeping', 'layers', 'flames'];
export const FOREST_DEFAULTS = Object.freeze({
    topMeters: 20,          // resolution of the top view (ground height, tree cover, light)
    topMeshesPerFrame: 6,   // the top view is drawn this many of the ground's cells a frame
    spacing: 8,             // ring 0: one candidate crown per this many metres (a closed laurel canopy's crowns)
    cells: 160,             // each ring is cells x cells candidate spots around the viewer
    rings: 4,               // each ring doubles the spacing of the one inside it (4: ~5 km; past that the canopy skin, terrain.js)
    growth: 1.12,           // crowns stand this much taller per ring (skyline bumps stay visible far off)
    fill: 1.25,             // a crown is up to this share of its ring's spacing wide (times sqrt(tree
                            // cover)): it stands for the patch of canopy around it, so the forest covers
                            // as much ground from above at any range as the ecology says
    groundRings: 2,         // from this ring out a crown reaches down to the ground: it stands for the
                            // whole patch (trunks, understorey), so from the side it is a band of forest
    innerRadius: 0,         // crowns start here (0: at the viewer's feet; until the close-up trees exist) ...
    innerFadeMeters: 0,     // ... growing in over this distance
    ringFade: 0.3,          // share of a ring's radius over which it hands over to the next
    minPixels: 0.7,         // crowns narrower than this (radius, px) are left to the ground's colour
    minTrees: 0.05,         // no crowns where tree cover is below this
    sink: 0.08,             // trees sit this share of their height into the ground (slopes)
    sizeJitter: 0.5,        // height varies by this share around the stand's
    shadeJitter: 0.25,      // brightness varies by this share, per crown
    tuftShade: 0.18,        // and per tuft
    angular: true,          // leaves as triangles: a clump is one flat triangle (crown cards: one per clump, cut in the shader; close
                            // trees: each tuft's own triangle, whole). false: the round lobes. Address: ?round
    kindMix: [40, 0.2],     // kinds mix: each tree takes its kind from up to this many m away; this share of trees is a companion kind (types: mates)
    shadowMeters: [420, 620], // crowns' shadows on the ground end here (where single trees end: past it the shapes carry the colour)
    // level 4: canopy units for closed forest (UNIT_BEGIN_VERTEX): lattice m; tree cover from which a stand is closed;
    // metres: units come in between the first two (the closed stand's single trees go there), out between the last two;
    // edge: the fall of cover across a unit that makes a treeline face; peak, drop: the crown mass's top and its rim's
    // dip, x stand height
    units: { spacing: 16, cover: 0.55, meters: [300, 420, 1000, 1250], edge: 0.3, peak: 1.15, drop: 0.28 },
    stand: true,            // level 1: the generator's trees nearest the viewer (stand.js; an object: its settings; false: none)
    standMeters: [[90, 130], [240, 320], [540, 620]], // level 1 (stand, ~50 triangles) out to the first, level 2 (slope, ~20) to the second, level 3 (ridge, ~9) to the third: each tree hands over at its own distance in the band
    lowerMeters: [220, 420],  // a tree's lower triangles (trunk, skirt, lower tiers) are dropped past here, each tree at its own distance between
    farTrees: [0.5, 2.5, 0.12],   // the far rings' standing pixel-trees are drawn where the tree cover is under [0], or on an edge:
                            // the ground [1] ring cells behind the tree lies under the sight line over its top by [2] of its height
    fringe: null,           // (was [0.9, 0.55]: held, it thinned the trees)
    fringe_: [0.9, 0.55],    // angular: leaves along a triangle's edges: how deep they cut (m) and how far apart their points are (m);
                            // null: straight edges. Address: ?fringe=0 off, ?fringe=depth,apart
    fringeShare: 0.22,      // ... and never deeper than this share of the triangle's narrowest width
    fringePx: [2, 4],       // ... from where a leaf is this many pixels wide (growing in to the second value)
    onlyType: null,         // every tree drawn as this type (a look at one kind; address: ?tree=palm)
    crownTriangles: [7, 6, 5, 4],   // angular: triangles a crown is made of, by ring (single trees: one of them the trunk)
    angularTuft: 0.6,       // angular: a tuft's triangle against the one the round tuft was drawn inside (which it only half filled)
    tuftRelief: 0.65,       // how much each tuft's own dome shows in the lighting (0: the crown as one ball)
    underShade: 0.22,       // the crown's underside and inside are darker by up to this
    hotspot: 0.45,          // looking down-sun the canopy is brighter (no shadows seen: the hotspot)
    maxAspect: 3,           // seen from the side a crown is at most this many times wider than deep
    trunkWidth: 0.045,      // trunk diameter as a share of the tree's height
    trunkColor: 0x2e2419,
    translucency: 0.25,     // sun shining through the leaves at the crown's edge, looking toward the sun
    shadow: 0.85,           // how much sun a crown's shadow takes from the ground (the inner three rings)
    shadowSoftness: 0.45,   // share of the shadow's radius over which its edge fades
    // per tree type: crown width and crown depth as shares of the tree's height; leader: the trunk goes on
    // up through the crown (side branches in uneven tiers along it, shorter toward the top) instead of forking
    // (laurel: 18 m tall, ~9 m wide, crown down to ~5 m; pine: narrow, high crown on a clear trunk)
    types: {
        // form (angular crowns): dome: a cap of long triangles across the top and a skirt down the sides (laurel forest's
        //   closed, rounded crowns); tiers: triangles on end stacked up the trunk (pine: the sawtooth); fronds: long narrow
        //   triangles arching out from the trunk's top and drooping (palm); weeping: a small cap and long narrow triangles
        //   hanging to below the crown (willow); layers: wide, nearly level triangles one above another (the flat, spreading
        //   crowns of dry woodland and mangrove); flames: narrow triangles standing side by side, uneven tops (tree heath)
        laurel:      { width: 0.5, depth: 0.72, form: 'dome', mates: ['heath', 'thermophile'], tall: 15 },
        heath:       { width: 0.55, depth: 0.75, form: 'flames', mates: ['laurel', 'pine'], tall: 6 },
        pine:        { width: 0.36, depth: 0.5, leader: true, form: 'tiers', mates: ['heath', 'thermophile'], tall: 23 },   // leader: the trunk runs up through the crown
        thermophile: { width: 0.9, depth: 0.6, form: 'layers', mates: ['palm', 'heath'], tall: 8 },
        palm:        { width: 0.55, depth: 0.22, form: 'fronds', mates: ['thermophile', 'willow'], tall: 14 },
        willow:      { width: 0.7, depth: 0.75, form: 'weeping', mates: ['laurel', 'palm'], tall: 12 },
        mangrove:    { width: 0.95, depth: 0.65, form: 'layers', tall: 7 },  // low, wide, closed canopy on tidal mud
    },
    defaultType: { width: 0.5, depth: 0.7 },
    // Close up (ring 0, within `nearMeters`): the same crowns as trees that branch. The trunk is only
    // the first branch: it forks (low in some trees, high in others) into `mains` limbs, each of which
    // forks again into `subs` branches out toward the crown's edge; the leaves are tufts (one card each)
    // clustered at the branch tips, so the crown is clumps with gaps, not one ball. Every member is two
    // triangles crossed at a right angle along it (tapering to its tip; no turning to the viewer); every
    // tuft one triangle facing the viewer with the tuft drawn inside it. Each crown hands over from card
    // to tree at its own distance between the two values (m).
    nearMeters: [150, 230],
    mains: 3,
    subs: 3,
    tuftsPerTip: 4,
    forkHeight: [0.08, 0.6], // the trunk forks this high (share of the tree's height), anywhere between, per tree
    tuftSize: 0.4,          // a tuft's half-width as a share of the crown's mean radius
    clump: 0.45,            // the tufts at a tip spread this far round it (share of the crown's mean radius)
    // Level of detail of the close-up trees, by the crown's radius on screen (px): full detail from lodPx[1],
    // least at lodPx[0] (about where the card takes over, at nearMeters). lod: 'drop' (fewer, larger tufts,
    // down to one per main limb) or 'merge' (tufts merge into one per branch tip, then one per main limb)
    lodPx: [14, 60],
    lod: 'drop',
    leafPx: [4, 7],         // single leaves drawn from leafPx[0] px wide, fully from leafPx[1] (smaller: a sub-pixel dither)
    limbWidth: 0.6,         // a main limb's width as a share of the trunk's; a branch's half that
    // how a tuft is drawn, shares by style (per tuft, hashed): leaves (a clump of round leaves), clumps
    // (lobes with a ragged outline), sprays (long leaves fanning out from the middle)
    tuftStyles: [0.4, 0.35, 0.25],
    // Shrubs (the ecology's shrub layer: eco-shrubs.png): the same make, many stems from the ground, near
    // the viewer only (from afar they are the ground's colour). Lit by what the trees above leave them.
    shrubs: {
        spacing: 3,             // one candidate shrub per this many metres (present by the layer's cover)
        nearMeters: [80, 120],  // shown within (each at its own distance between the two)
        farMeters: [300, 420],  // then as one tuft each out to here (null: none; past it, the ground's colour)
        mains: 3, subs: 2, tuftsPerTip: 2,
        forkHeight: [0, 0.08],
        width: 1.3,             // crown width as a share of the shrub's height
        treeShade: 0.75,        // under full tree cover a shrub gets this much less sun
    },
    // The shrubs and the ground layer's plants as the suite's plants (flora.js), by the woods' machinery (woods.js),
    // where the woods are on: each layer from its image (eco-shrubs.png, eco-ground.png: cover, height, dominant
    // type), a candidate spot every `spacing` m (present by the cover), its own ladder (`px`: the heights in pixels
    // at which a plant steps down; `levels`: triangles, a chunk's side in cells, chunks each way), ending between
    // `endMeters` or under `minPx` pixels tall. Past its end a layer is the ground's colour (terrain.js lodGround:
    // by these same numbers). least: a kind's least height (m), where the bake's height steps are coarser than the plant.
    // (a layer's colour comes into the ground as its plants end, by the plants' own numbers: terrain.js plantLook, layerGone)
    // (the trees: the canopy skin rises between these: a 10 m tree at 1.2 km and at 3 km. Seen from far the gaps
    // between crowns close, which single trees of a few triangles do not show)
    treeFill: [6, 2.5],
    kindWarp: [22, 16],     // kinds meet along a ragged line: read up to [1] m off, by a field [0] m across (KIND_WARP_GLSL)
    // a kind's width over its height, as flora.js draws it (the 90 % radius of its points x 2 / its top; four seeds)
    spread: { spurge: 1.2, saltscrub: 1.05, cistus: 0.95, broom: 1.0, grass: 1.4, herb: 1.5, fern: 1.1, reed: 0.5, moss: 4.8, lichen: 1.6 },
    layers: {
        // (a level's chunks reach as far as a 2.5 m shrub is at it: the layer's tallest, bar a few)
        shrub: { spacing: 1.5, salt: 900, px: [150, 60, 25, 12, 6], cells: 512, snap: 32, endMeters: [330, 380], minPx: 3, crowd: 0, pad: 5,
            levels: [{ tris: 1500, block: 4, half: 3 }, { tris: 480, block: 4, half: 6 }, { tris: 150, block: 8, half: 8 }, { tris: 48, block: 16, half: 8 }, { tris: 12, block: 32, half: 8 }, { tris: 3, block: 64, half: 4 }],
            least: { default: 0.3 } },
        // (a tuft of grass is whole at 480 triangles: the ground layer's ladder starts there)
        ground: { spacing: 0.75, salt: 950, px: [60, 25, 12], cells: 256, snap: 16, endMeters: [70, 90], minPx: 7, crowd: 0, pad: 2.5,
            // (small chunks: one is drawn only as far as its own tallest plant is at its level, so few of them are; a level's
            // chunks reach as far as the layer's tallest plants need, 1.25 m)
            levels: [{ tris: 480, block: 4, half: 8 }, { tris: 150, block: 8, half: 8 }, { tris: 48, block: 16, half: 8 }, { tris: 12, block: 32, half: 4 }],
            least: { default: 0.25, moss: 0.05, lichen: 0.045 } },
    },
});
// Which kind grows at a place is read from the layer's image a little way off (kindWarp: up to `mix` m, by a smooth
// irregular field `patch` m across), by the plants (the sheet) and by the ground's colour (terrain.js) alike: kinds
// meet along a ragged line, not along the image's 30 m cells.
export const KIND_WARP_GLSL = `
float kwHash(ivec2 c) { uvec2 q = uvec2(c) * uvec2(1597334673u, 3812015801u); return float((q.x ^ q.y) * 1597334673u) * (1.0 / 4294967295.0); }
float kwNoise(vec2 p) {
    p = mat2(0.8, -0.6, 0.6, 0.8) * p;
    vec2 c = floor(p), f = p - c; f = f * f * (3.0 - 2.0 * f);
    return mix(mix(kwHash(ivec2(c)), kwHash(ivec2(c) + ivec2(1, 0)), f.x), mix(kwHash(ivec2(c) + ivec2(0, 1)), kwHash(ivec2(c) + ivec2(1, 1)), f.x), f.y);
}
vec2 kindWarp(vec2 xz, vec2 warp) {   // warp: patch (m), mix (m)
    vec2 a = xz / warp.x, b = xz / (0.31 * warp.x);
    return xz + warp.y * (1.4 * (vec2(kwNoise(a), kwNoise(a + 43.7)) - 0.5) + 0.6 * (vec2(kwNoise(b + 11.3), kwNoise(b + 71.9)) - 0.5));
}
`;
// a cell's plant of a layer, for woods.js's sheet: from the layer's image. As many plants as cover the ground the
// layer covers: a plant of height H hides a disc `spread` x H across (the kind's width over its height, as drawn:
// measured), so a spot bears one by cover x the spot's ground / the disc (where that is over 1, small plants in
// dense cover, every spot bears one and the plants cover less than the bake says: a finer grid would be needed).
const LAYER_SHEET = {
    pars: KIND_WARP_GLSL + `
uniform vec2 kindWarpBy;
uniform float typeSpread[${32}];
uniform sampler2D layerTex;
uniform float layerHeight, treeShade;
uniform vec3 typeColor[${32}];
uniform float typeRow[${32}], typeLeast[${32}];
`,
    body: `
    vec2 xz = (cell + 0.1 + 0.8 * vec2(fRand(cell, ringP.y), fRand(cell, ringP.y + 1.0))) * ringP.x;
    vec2 uv = (xz + 0.5 * fEcoMeters) / (fEcoSize * fEcoMeters);
    vec4 sl = texture2D(layerTex, uv);
    int type = int(texelFetch(layerTex, clamp(ivec2(floor(kindWarp(xz, kindWarpBy) / fEcoMeters + 0.5)), ivec2(0), ivec2(fEcoSize) - 1), 0).b * 255.0 + 0.5);
    bool known = type < 32;
    float row = known ? typeRow[type] : -1.0;
    float H = max(sl.g * layerHeight, known ? typeLeast[type] : 0.0), across = (known ? typeSpread[type] : 1.0) * H;
    float height = H * (1.0 + sizeJitter * (fRand(cell, ringP.y + 4.0) - 0.5));
    vec4 light = texture2D(topL, xz / topExtent);
    float trees = texture2D(fCover, uv).g;
    // (not on water)
    float grow = (row >= 0.0 && fRand(cell, ringP.y + 2.0) < sl.r * ringP.x * ringP.x / max(0.785 * across * across, 1e-4) && light.a >= 0.5) ? 1.0 : 0.0;
    oA = vec4(xz, topHeight(xz) - sink * height, height);
    oB = vec4(grow, max(row, 0.0) / 255.0, light.g * (1.0 - 0.5 * treeShade * trees), light.b * (1.0 - treeShade * trees));   // (under trees: what they leave of the light)
    oC = vec4(typeColor[known ? type : 0], sl.r);`,
};



// --- The top view: the baked ground seen from straight above ---
const TOP_VERT = `
uniform vec2 extent;      // island size x, z (m)
uniform vec2 heightRange; // min, max height (m)
attribute vec4 surf;
varying float vY;
varying vec4 vSurf;
void main() {
    vec3 p = (modelMatrix * vec4(position, 1.0)).xyz;   // (the ground's cells keep their points as steps from their corner)
    vY = p.y;
    vSurf = surf;
    // x, z straight to the target; higher ground nearer (it wins the depth test)
    gl_Position = vec4(p.x / extent.x * 2.0 - 1.0, p.z / extent.y * 2.0 - 1.0,
                       1.0 - 2.0 * (p.y - heightRange.x) / (heightRange.y - heightRange.x), 1.0);
}`;
const TOP_HEIGHT_FRAG = `
varying float vY;
void main() { gl_FragColor = vec4(vY, 0.0, 0.0, 1.0); }`;
const TOP_LIGHT_FRAG = `
uniform float water, hasSurf;
varying vec4 vSurf;
void main() {
    // trees, sky, sun (without the baked surface, sky and sun 1 and trees from the images); alpha: dry land
    // (water and off the island 0: nothing grows there, and filtered, nothing within about a texel of it)
    gl_FragColor = water > 0.5 ? vec4(0.0, 1.0, 1.0, 0.0) : (hasSurf > 0.5 ? vec4(vSurf.y, vSurf.z, vSurf.w, 1.0) : vec4(-1.0, 1.0, 1.0, 1.0));
}`;

// meshes: the whole island at one level of detail (terrain.topMeshes()) and the water. Drawn a few meshes a
// frame (topMeshesPerFrame), so the frame it happens in is no longer than the others.
async function renderTopView(renderer, meshes, man, cfg) {
    const ext = [man.samples[0] * man.metersPerSample, man.samples[1] * man.metersPerSample];
    const W = Math.ceil(ext[0] / cfg.topMeters), H = Math.ceil(ext[1] / cfg.topMeters);
    const extent = new THREE.Vector2(W * cfg.topMeters, H * cfg.topMeters);
    const heightRange = new THREE.Vector2(man.minHeight - 10, man.maxHeight + 10);
    const opts = { minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter, depthBuffer: true, generateMipmaps: false };
    const tH = new THREE.WebGLRenderTarget(W, H, { ...opts, type: THREE.FloatType, format: THREE.RedFormat });
    const tL = new THREE.WebGLRenderTarget(W, H, { ...opts, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter });
    const hasSurf = !!man.lighting && meshes.some(m => !m.userData.water && m.geometry.attributes.surf);
    const mat = (frag, water) => new THREE.ShaderMaterial({
        vertexShader: TOP_VERT, fragmentShader: frag, side: THREE.DoubleSide,
        uniforms: { extent: { value: extent }, heightRange: { value: heightRange },
            water: { value: water ? 1 : 0 }, hasSurf: { value: hasSurf ? 1 : 0 } },
    });
    const scene = new THREE.Scene(), cam = new THREE.Camera();
    const mats = [mat(TOP_HEIGHT_FRAG, false), mat(TOP_HEIGHT_FRAG, true), mat(TOP_LIGHT_FRAG, false), mat(TOP_LIGHT_FRAG, true)];
    const wire = mat(TOP_LIGHT_FRAG, true);
    wire.wireframe = true;
    const proxy = new THREE.Mesh(meshes[0].geometry, mats[0]);
    proxy.frustumCulled = false;
    proxy.matrixAutoUpdate = false;
    proxy.matrixWorldAutoUpdate = false;
    scene.add(proxy);
    const color = new THREE.Color();
    // one batch of (mesh, material) draws onto a target, the renderer's state put back after
    const draw = (target, list, clear) => {
        const prevTarget = renderer.getRenderTarget(), prevAlpha = renderer.getClearAlpha(), autoClear = renderer.autoClear;
        renderer.getClearColor(color);
        renderer.setClearColor(0x000000, 0);
        renderer.setRenderTarget(target);
        renderer.autoClear = false;
        if (clear) renderer.clear();
        for (const [m, material] of list) {
            proxy.geometry = m.geometry; proxy.material = material; proxy.matrixWorld.copy(m.matrixWorld);
            renderer.render(scene, cam);
        }
        renderer.autoClear = autoClear;
        renderer.setRenderTarget(prevTarget);
        renderer.setClearColor(color, prevAlpha);
    };
    draw(tH, [], true); draw(tL, [], true);
    const nextFrame = () => new Promise(r => setTimeout(r, 0));
    for (let i = 0; i < meshes.length; i += cfg.topMeshesPerFrame) {
        const batch = meshes.slice(i, i + cfg.topMeshesPerFrame);
        draw(tH, batch.map(m => [m, mats[m.userData.water ? 1 : 0]]), false);
        draw(tL, batch.map(m => [m, mats[2 + (m.userData.water ? 1 : 0)]]), false);
        await nextFrame();
    }
    // the water once more, over whatever the ground of this level does (simplified, it stands above a river lying a metre
    // or two over its bed, and trees stood in the rivers): wet wherever a water mesh is, seen from above. And as lines,
    // for rivers narrower than a texel: every texel a ribbon crosses is wet
    const wet = mat(TOP_LIGHT_FRAG, true);
    wet.depthTest = false; wire.depthTest = false;
    draw(tL, meshes.filter(m => m.userData.river).flatMap(m => [[m, wet], [m, wire]]), false);   // (a lake's mesh reaches a square past its shore: the ground cuts it)
    wet.dispose();
    wire.dispose();
    mats.forEach(m => m.dispose());
    return { height: tH.texture, light: tL.texture, size: new THREE.Vector2(W, H), extent, hasSurf };
}

// --- The crowns ---
// Shared by the crowns (vertex shader) and the ground (their shadows): where
// the crown of a ring's cell stands and how big it is. The same function on
// both sides, so every shadow belongs to a crown.
// plant types the shaders can tell apart (the ecology's type index; 255: none)
const MAX_TYPES = 32;   // (two uniform arrays of it in the shrub shader: well inside WebGL2's 256 vertex vectors)
const CROWN_COMMON = `
uniform sampler2D topH, topL, fTrees, fCover;
uniform vec2 topSize, topExtent, fEcoSize;
uniform float fEcoMeters, fEcoHeight, useTopTrees;
uniform float minTrees, sink, sizeJitter, fill;
uniform vec4 typeShape[${MAX_TYPES}], typeMate[${MAX_TYPES}];   // typeMate: companion kinds a, b (-1: none), stature
uniform vec3 kindColor[${MAX_TYPES}];
uniform vec2 kindMix;
uniform float forceType;   // >= 0: every tree is of this type (a look at one kind: ?tree=palm)
uint fHash(uvec3 v) {
    uint h = v.x * 0x9E3779B1u ^ v.y * 0x85EBCA77u ^ v.z * 0xC2B2AE3Du;
    h ^= h >> 15; h *= 0x2C1B3C6Du; h ^= h >> 12; h *= 0x297A2D39u; h ^= h >> 15;
    return h;
}
float fRand(vec2 cell, float salt) { return float(fHash(uvec3(ivec3(ivec2(cell), int(salt))))) / 4294967296.0; }
float topHeight(vec2 xz) {
    vec2 p = xz / topExtent * topSize - 0.5;
    vec2 f = fract(p);
    ivec2 i = ivec2(floor(p)), mx = ivec2(topSize) - 1;
    float a = texelFetch(topH, clamp(i, ivec2(0), mx), 0).r;
    float b = texelFetch(topH, clamp(i + ivec2(1, 0), ivec2(0), mx), 0).r;
    float c = texelFetch(topH, clamp(i + ivec2(0, 1), ivec2(0), mx), 0).r;
    float d = texelFetch(topH, clamp(i + ivec2(1, 1), ivec2(0), mx), 0).r;
    return mix(mix(a, b, f.x), mix(c, d, f.x), f.y);
}
struct Crown { vec2 xz; float base, height, halfW, halfD, grow, leader, form, wide, cover, kind; vec4 light, tint; };
// ring: spacing, salt, ground (0: single trees .. 1: patches down to the ground), scale; fade: in0, in1, out0, out1
Crown crownAt(vec2 cell, vec4 ring, vec4 fade, vec2 viewer) {
    Crown c;
    c.xz = (cell + 0.1 + 0.8 * vec2(fRand(cell, ring.y), fRand(cell, ring.y + 1.0))) * ring.x;
    // where rings overlap, a crown of the outer ring (a group) and the crowns of the inner ring inside its
    // cell (its members) swap at one moment, its own point in the band (hashed per group): never both, never
    // neither. Distances from cell centres, so a group and its members agree.
    vec2 parent = floor(cell * 0.5);
    float hIn = fRand(cell, ring.y + 2.0), hOut = fRand(parent, ring.y + 12.0);
    bool inOn = smoothstep(fade.x, fade.y, distance((cell + 0.5) * ring.x, viewer)) > hIn;
    bool outOn = smoothstep(fade.z, fade.w, distance((parent + 0.5) * 2.0 * ring.x, viewer)) <= hOut;
    c.grow = (inOn && outOn) ? 1.0 : 0.0;
    c.light = texture2D(topL, c.xz / topExtent);
    if (c.light.a < 0.5) c.grow = 0.0;   // not on water
    vec4 cov = texture2D(fCover, (c.xz + 0.5 * fEcoMeters) / (fEcoSize * fEcoMeters));
    float trees = useTopTrees > 0.5 ? c.light.r : cov.g;
    c.cover = trees;
    // single trees: one per spot, as often as the cover says; patches: every wooded spot, its area the cover
    bool isPatch = ring.z > 0.0;
    if (trees < minTrees || (!isPatch && fRand(cell, ring.y + 3.0) >= trees)) c.grow = 0.0;
    float height = cov.b * fEcoHeight * (1.0 + sizeJitter * (fRand(cell, ring.y + 4.0) - 0.5));
    if (height < 1.0) c.grow = 0.0;
    // Kinds mix (trees do not grow in monocultures, and no line runs between two kinds of forest):
    //  - each tree takes its kind and colour from the bake a little way off (up to kindMix.x m, its own hash), so
    //    across a boundary between two kinds the share of each runs from all to none over twice that distance;
    //  - a share of the trees (kindMix.y) is one of its kind's companions (typeMate), at the companion's own
    //    stature beside its neighbours.
    vec2 off = (vec2(fRand(cell, ring.y + 50.0), fRand(cell, ring.y + 51.0)) - 0.5) * 2.0 * kindMix.x;
    c.tint = texelFetch(fTrees, clamp(ivec2(floor((c.xz + off) / fEcoMeters + 0.5)), ivec2(0), ivec2(fEcoSize) - 1), 0);
    if (c.tint.a * 255.0 > float(${MAX_TYPES}) - 0.5)   // (no trees there: its own spot's)
        c.tint = texelFetch(fTrees, clamp(ivec2(floor(c.xz / fEcoMeters + 0.5)), ivec2(0), ivec2(fEcoSize) - 1), 0);
    int type = forceType >= 0.0 ? int(forceType) : int(c.tint.a * 255.0 + 0.5);
    if (type >= ${MAX_TYPES}) type = 0;
    if (forceType < 0.0 && fRand(cell, ring.y + 52.0) < kindMix.y) {
        vec4 mate = typeMate[type];
        float m = fRand(cell, ring.y + 53.0) < 0.66 ? mate.x : mate.y;
        if (m >= 0.0) {
            int mt = int(m);
            height *= pow(typeMate[mt].z / mate.z, 0.43);
            c.tint.rgb = kindColor[mt] * (0.85 + 0.3 * fRand(cell, ring.y + 54.0));
            type = mt;
        }
    }
    vec4 shape = typeShape[type >= ${MAX_TYPES} ? 0 : type];
    c.leader = shape.z;
    c.kind = float(type);
    c.form = shape.w;
    // crowns spread into the room they have: in a dense stand they fill the gaps (as real crowns do),
    // in an open one they keep their own shape
    c.halfW = 0.5 * (isPatch ? max(shape.x * height, fill * ring.x) * sqrt(trees) : max(shape.x * height, fill * ring.x * sqrt(trees)));
    height *= ring.w;
    c.height = height;
    c.wide = shape.x * height;   // the tree's own crown width (halfW: spread into the room it has)
    c.halfD = 0.5 * mix(shape.y, 1.0, clamp(ring.z, 0.0, 1.0)) * height;
    c.base = topHeight(c.xz) - sink * height;
    return c;
}
`;
// The tree's skeleton (GLSL, after CROWN_COMMON): shared by the close-up trees and the cards.
const TREE_SKELETON = `
// the tree's skeleton, all from hashes of its spot: fork, main limbs' ends, branches' tips
uniform float mains, subs, clump;
uniform vec2 forkHeight;
struct Tree { vec2 cell; vec3 C, rad, fork; float seed; bool leader; };
vec3 mainStart(Tree t, float m) {   // where main limb m leaves the trunk: the fork, or (leader) a tier along it
    if (!t.leader) return t.fork;
    float r = fRand(t.cell, 303.0 + 7.0 * m);
    return vec3(t.fork.x, mix(t.C.y - 0.85 * t.rad.y, t.C.y + 0.45 * t.rad.y, (m + 0.15 + 0.7 * r) / mains), t.fork.z);
}
vec4 mainEnd(Tree t, float m) {     // xyz: where main limb m ends; w: its heading
    float r1 = fRand(t.cell, 300.0 + 7.0 * m), r2 = fRand(t.cell, 301.0 + 7.0 * m), r3 = fRand(t.cell, 302.0 + 7.0 * m);
    if (t.leader) {
        // out sideways and a little up, shorter the higher it leaves the trunk (a narrowing crown)
        float phi = 6.2832 * t.seed + m * 2.39996 + 0.8 * (r1 - 0.5);
        vec3 S = mainStart(t, m);
        float rel = clamp((S.y - (t.C.y - t.rad.y)) / (2.0 * t.rad.y), 0.0, 1.0);
        float reach = (0.55 + 0.4 * r2) * (1.0 - 0.5 * rel);
        return vec4(S + vec3(cos(phi) * reach * t.rad.x, (0.05 + 0.15 * r3) * t.rad.y, sin(phi) * reach * t.rad.z), phi);
    }
    float phi = 6.2832 * (t.seed + m / mains + 0.3 * (r1 - 0.5));
    float out_ = 0.25 + 0.4 * r2;
    return vec4(t.C + vec3(cos(phi) * out_ * t.rad.x, (-0.25 + 0.5 * r3) * t.rad.y, sin(phi) * out_ * t.rad.z), phi);
}
vec3 tipOf(Tree t, vec4 me, float m, float j) {   // where branch j of main limb m ends: near the crown's edge
    float q = 400.0 + 11.0 * (m * subs + j);
    float r1 = fRand(t.cell, q), r2 = fRand(t.cell, q + 1.0), r3 = fRand(t.cell, q + 2.0);
    if (t.leader) {
        // a spray round the limb's end, flat-ish (needle clumps in a tier)
        float phi = me.w + (j - 0.5 * (subs - 1.0)) * 0.9 + 0.6 * (r1 - 0.5);
        return me.xyz + vec3(cos(phi) * (0.2 + 0.25 * r3) * t.rad.x, (-0.1 + 0.3 * r2) * t.rad.y, sin(phi) * (0.2 + 0.25 * r3) * t.rad.z);
    }
    float phi = me.w + (j - 0.5 * (subs - 1.0)) * 0.8 + 0.6 * (r1 - 0.5);
    float y = -0.3 + 1.1 * r2;
    float sy = sqrt(max(0.0, 1.0 - y * y));
    return t.C + vec3(sy * cos(phi), y, sy * sin(phi)) * t.rad * (0.78 + 0.22 * r3);
}
Tree treeOf(Crown c, vec2 cell, float salt) {
    Tree t;
    t.cell = cell;
    t.seed = fRand(cell, salt + 6.0);
    t.C = vec3(c.xz.x, c.base + c.height - c.halfD, c.xz.y);
    t.rad = vec3(c.halfW, c.halfD, c.halfW);
    float lowest = (c.height - 2.0 * c.halfD) / c.height + 0.1;     // the crown's foot, as a share of the height
    float fh = mix(forkHeight.x, min(forkHeight.y, lowest), pow(fRand(cell, 290.0), 0.8));
    t.fork = vec3(c.xz.x, c.base + fh * c.height, c.xz.y);
    t.fork.xz += (vec2(fRand(cell, 291.0), fRand(cell, 292.0)) - 0.5) * 0.12 * fh * c.height;
    t.leader = c.leader > 0.5;
    if (t.leader) t.fork = vec3(t.fork.x, t.C.y + 0.75 * c.halfD, t.fork.z);   // the trunk to near the top
    return t;
}
// the clump of leaves a main limb carries (its branches' tips and their tufts): centre, radius
vec4 limbClump(Tree t, float m, float meanR) {
    vec4 me = mainEnd(t, m);
    vec3 sum = vec3(0.0);
    for (int j = 0; j < 8; j++) { if (float(j) >= subs) break; sum += tipOf(t, me, m, float(j)); }
    vec3 ctr = sum / subs;
    float r = 0.0;
    for (int j = 0; j < 8; j++) { if (float(j) >= subs) break; r = max(r, distance(tipOf(t, me, m, float(j)), ctr)); }
    return vec4(ctr, r + 0.8 * clump * meanR);
}
`;

// A card is one triangle facing the viewer. Ring 0 (single trees): the tree's own
// limb clumps (limbClump(), what the close-up tree merges into), its trunk and
// limbs as strokes. Outer rings (groups): the crowns of the four cells of the
// ring inside that this cell holds, each a clump of lobes, so a group looks like
// the trees it replaces. Blobs in vB0..vB3: centre (m, in the card's plane),
// radii (m, across and up).
const CROWN_VERT_PARS = `
attribute vec2 cellIJ;
uniform vec2 ringOrigin;
uniform vec4 ringParams, ringFade, childRing;
uniform float pxPerRad, minPx, shadeJitter, maxAspect, trunkWidth;
uniform vec2 nearCut;
varying vec2 vQ;
varying vec3 vR, vU, vF;
varying vec3 vTint;
varying vec2 vLight;
varying float vSeed, vTrunkW;
varying vec4 vB0, vB1, vB2, vB3, vFork;
` + CROWN_COMMON + TREE_SKELETON;
const CROWN_BEGIN_VERTEX = `
vec3 transformed = vec3(0.0);
{
    vec2 cell = ringOrigin + cellIJ;
    Crown c = crownAt(cell, ringParams, ringFade, cameraPosition.xz);
    bool single = childRing.x <= 0.0;
    float grow = c.grow;
    // ring 0 near the viewer: the close-up tree stands here instead (TREE_BEGIN_VERTEX, the same cut)
    if (single && distance(c.xz, cameraPosition.xz) < mix(nearCut.x, nearCut.y, fRand(cell, ringParams.y + 7.0))) grow = 0.0;
    vec3 center = vec3(c.xz.x, c.base + c.height - c.halfD, c.xz.y);
    vec3 toCam = cameraPosition - center;
    float dist = max(length(toCam), 1e-3);
    vec3 F = toCam / dist;
    vec3 R = normalize(abs(F.y) > 0.999 ? vec3(1.0, 0.0, 0.0) : cross(vec3(0.0, 1.0, 0.0), F));
    vec3 U = cross(F, R);
    float sinE = abs(F.y), cosE = sqrt(max(0.0, 1.0 - sinE * sinE));
    vec4 B[4];
    float lo = 1e9, hi = -1e9, left = 1e9, right = -1e9;
    vFork = vec4(0.0);
    vTrunkW = 0.0;
    if (single) {
        Tree t = treeOf(c, cell, ringParams.y);
        float meanR = 0.5 * (c.halfW + c.halfD);
        for (int m = 0; m < 4; m++) {
            B[m] = vec4(0.0);
            if (float(m) >= mains) continue;
            vec4 lc = limbClump(t, float(m), meanR);
            vec3 d = lc.xyz - center;
            B[m] = vec4(dot(d, R), dot(d, U), lc.w, lc.w);
        }
        vec3 fk = t.fork - center, bs = vec3(c.xz.x, c.base, c.xz.y) - center;
        vFork = vec4(dot(fk, R), dot(fk, U), dot(bs, R), dot(bs, U));
        vTrunkW = 0.5 * trunkWidth * c.height;
        lo = vFork.w;
    } else {
        // the members: the four cells of the ring inside, as that ring would draw them
        vec2 c0 = cell * 2.0;
        for (int i = 0; i < 4; i++) {
            Crown ch = crownAt(c0 + vec2(float(i & 1), float(i >> 1)), childRing, vec4(-2.0, -1.0, 1e9, 2e9), cameraPosition.xz);
            B[i] = vec4(0.0);
            if (ch.grow <= 0.0) continue;
            vec3 d = vec3(ch.xz.x, ch.base + ch.height - ch.halfD, ch.xz.y) - center;
            // seen from the side a crown is never wider than maxAspect times its depth
            float hw = mix(min(ch.halfW, maxAspect * ch.halfD), ch.halfW, sinE);
            float hv = sqrt(ch.halfD * ch.halfD * cosE * cosE + hw * hw * sinE * sinE);
            B[i] = vec4(dot(d, R), dot(d, U), hw, hv);
        }
    }
    for (int i = 0; i < 4; i++) {
        if (B[i].z <= 0.0) continue;
        left = min(left, B[i].x - B[i].z); right = max(right, B[i].x + B[i].z);
        lo = min(lo, B[i].y - B[i].w); hi = max(hi, B[i].y + B[i].w);
    }
    if (right <= left || (right - left) * 0.5 / dist * pxPerRad < minPx) grow = 0.0;
    // the triangle round the rectangle [left, right] x [lo, hi]: base twice as wide, apex twice as high
    float cx = 0.5 * (left + right), hx = 0.5 * (right - left);
    vec2 q = position.y < 0.5 ? vec2(cx + 2.0 * position.x * hx, lo) : vec2(cx, lo + 2.0 * (hi - lo));
    transformed = grow > 0.0 ? center + q.x * R + q.y * U : vec3(0.0);
    vQ = q;
    vB0 = B[0]; vB1 = B[1]; vB2 = B[2]; vB3 = B[3];
    vR = R; vU = U; vF = F;
    vTint = pow(c.tint.rgb, vec3(2.2)) * (1.0 + shadeJitter * (fRand(cell, ringParams.y + 5.0) - 0.5));
    vLight = c.light.gb;
    vSeed = fRand(cell, ringParams.y + 6.0);
}
`;
// The crowns' shadows on the ground (terrain.js adds this to the ground's shader):
// for the inner rings, the crowns of the cells around the point, each casting
// an ellipse down-sun; the strongest wins.
const SHADOW_RINGS = 3;
const SHADOW_PARS = `
uniform vec4 shRing[${SHADOW_RINGS}], shFade[${SHADOW_RINGS}];
uniform vec3 shSun;
uniform float shStrength, shSoft;
uniform vec2 shEnd;
` + CROWN_COMMON + `
// p: the ground point, py its height. A crown's shadow lands where the ray from it down-sun meets the ground
// at p's height (on a slope falling away from the sun, further than on level ground; on one rising, nearer)
float crownShadow(vec2 p, float py, vec2 viewer) {
    float sh = 0.0;
    vec2 back = shSun.xz / max(shSun.y, 0.15);           // a point h up casts its shadow h * back away from the sun
    vec2 ax = normalize(shSun.xz + vec2(1e-6));
    float sinE = shSun.y, cosE = sqrt(max(0.0, 1.0 - sinE * sinE));
    float typical = texture2D(fCover, (p + 0.5 * fEcoMeters) / (fEcoSize * fEcoMeters)).b * fEcoHeight;
    float dv = distance(p, viewer);
    float shNear = 1.0 - smoothstep(shEnd.x, shEnd.y, dv);
    if (shNear <= 0.0) return 0.0;
    for (int k = 0; k < ${SHADOW_RINGS}; k++) {
        vec4 ring = shRing[k], fade = shFade[k];
        if (dv < fade.x - 2.0 * ring.x || dv > fade.w + 2.0 * ring.x) continue;
        // the crowns whose shadows can reach p stand up-sun of it
        float up = 0.6 * typical * ring.w;
        up += max(0.0, topHeight(p - back * up) - py);   // ground up-sun higher: its crowns stand further away
        vec2 q = (p + back * up) / ring.x;
        vec2 c0 = floor(q - 1.5);
        for (int j = 0; j < 4; j++) for (int i = 0; i < 4; i++) {
            Crown c = crownAt(c0 + vec2(i, j), ring, fade, viewer);
            if (c.grow <= 0.0) continue;
            float hc = c.base + c.height - c.halfD - py;    // the crown's middle above p
            if (hc <= 0.0) continue;
            vec2 d = p - (c.xz - back * hc);
            float a = sqrt(c.halfW * c.halfW * sinE * sinE + c.halfD * c.halfD * cosE * cosE) / max(sinE, 0.15);
            float along = dot(d, ax), across = dot(d, vec2(-ax.y, ax.x));
            float e = (along * along) / (a * a) + (across * across) / (c.halfW * c.halfW);
            sh = max(sh, c.grow * (1.0 - smoothstep(1.0 - shSoft, 1.0, e)));
        }
    }
    return sh * shStrength * shNear;
}
`;


// --- Crowns of a few real triangles (cfg.angular) ---
// A tree is crownTriangles[ring] flat triangles, placed by its kind (no shape cut in the shader, nothing see-through):
//   leader (pine): triangles standing on end, point up, stacked up the trunk and narrowing: the sawtooth outline;
//   the rest: long triangles draped over the crown: a cap of them across the top, nearly flat, and a skirt of
//   them hanging from under the cap down the sides, hems uneven.
// Single trees (ring 0) spend the first triangle on the trunk. Each triangle is lit as the flat face it is (the sun on
// its own facing, brighter looking down-sun, sun through the leaves looking up-sun).
const ANG_VERT_PARS = `
attribute vec2 cellIJ;
uniform vec2 ringOrigin;
uniform vec4 ringParams, ringFade, childRing;
uniform float pxPerRad, minPx, shadeJitter, trunkWidth, triCount, underShade, tuftShade;
uniform vec2 nearCut;
varying vec3 vTint, vF, vNw;
varying vec2 vLight;
varying float vKind;
uniform vec2 fringe, fringePx, viewPx;
uniform vec3 farTrees;
uniform vec2 lowerMeters;
uniform vec4 unitMeters, unitShape;   // unitShape: closed cover, the cover's fall that makes an edge, peak and rim drop (x stand height)
uniform float fringeShare;
uniform vec3 pixelAt, pixelPx;
varying float vPix;
varying vec3 vBary, vAlt, vLen;
varying vec3 vFringe;
varying vec3 vWp;
` + CROWN_COMMON + `
float unitCoverAt(vec2 p) {
    return useTopTrees > 0.5 ? texture2D(topL, p / topExtent).r : texture2D(fCover, (p + 0.5 * fEcoMeters) / (fEcoSize * fEcoMeters)).g;
}
vec3 onCrown(vec3 center, vec3 rad, float theta, float phi) {   // a point of the crown's ellipsoid: theta from straight up
    return center + rad * vec3(sin(theta) * cos(phi), cos(theta), sin(theta) * sin(phi));
}
`;
const ANG_BEGIN_VERTEX = `
vec3 transformed = vec3(0.0);
vNw = vec3(0.0, 1.0, 0.0); vKind = 0.0;
{
    vec2 cell = ringOrigin + cellIJ;
    Crown c = crownAt(cell, ringParams, ringFade, cameraPosition.xz);
    bool single = childRing.x <= 0.0;
    float grow = c.grow;
    if (single && distance(c.xz, cameraPosition.xz) < mix(nearCut.x, nearCut.y, fRand(cell, ringParams.y + 7.0))) grow = 0.0;
    vec3 top = vec3(c.xz.x, c.base + c.height, c.xz.y);
    vec3 center = top - vec3(0.0, c.halfD, 0.0);
    vec3 rad = vec3(c.halfW, c.halfD, c.halfW);
    vec3 toCam = cameraPosition - center;
    float dist = max(length(toCam), 1e-3);
    vec3 F = toCam / dist;
    if (c.halfW / dist * pxPerRad < minPx) grow = 0.0;
    vec3 Rh = normalize(abs(F.y) > 0.999 ? vec3(1.0, 0.0, 0.0) : cross(vec3(0.0, 1.0, 0.0), F));   // level, across the view
    vec3 Fh = cross(Rh, vec3(0.0, 1.0, 0.0));                                                     // level, toward the viewer
    float seed = fRand(cell, ringParams.y + 6.0);
    float k = position.y;
    float n = single ? triCount - 1.0 : triCount, i = single ? k - 1.0 : k;
    float salt = 700.0 + 13.0 * k;
    float r1 = fRand(cell, salt), r2 = fRand(cell, salt + 1.0), r3 = fRand(cell, salt + 2.0), r4 = fRand(cell, salt + 3.0);
    vec3 A, B, C, N;
    float shade = 1.0;
    bool lower = false;
    int form = int(c.form + 0.5);
    if (single && k < 0.5) {
        // the trunk: from the ground to inside the crown, across the view
        float w = 0.5 * trunkWidth * c.height;
        vec3 foot = vec3(c.xz.x, c.base, c.xz.y);
        A = foot - Rh * w; B = foot + Rh * w;
        C = form == 1 ? top - vec3(0.0, 0.3 * c.halfD, 0.0) : form == 2 ? center + vec3(0.0, 0.6 * c.halfD, 0.0) : center;
        N = Fh; vKind = 1.0; lower = true;
    } else if (form == 2) {
        // a frond: a long narrow triangle from the trunk's top, out and over, its tip drooping
        vec3 hub = center + vec3(0.0, 0.6 * c.halfD, 0.0);
        float phi = 6.2832 * (seed + (i + 0.6 * (r1 - 0.5)) / n);
        vec3 out_ = vec3(cos(phi), 0.0, sin(phi)), side = vec3(-out_.z, 0.0, out_.x);
        float w = c.halfW * (0.16 + 0.08 * r2);
        A = hub - side * w + out_ * 0.1 * c.halfW; B = hub + side * w + out_ * 0.1 * c.halfW;
        C = hub + out_ * c.halfW * (0.85 + 0.35 * r3) + vec3(0.0, c.halfD * (0.7 - 2.4 * r4), 0.0);
        A.y += 0.35 * c.halfD; B.y += 0.35 * c.halfD;   // (it rises from the hub before it falls)
        N = normalize(cross(B - A, C - A)); if (N.y < 0.0) N = -N;
        shade = 1.0 - 0.8 * underShade * r4;
    } else if (form == 4) {
        // a layer: a wide, nearly level triangle, each higher than the last and off to its own side
        float f = (i + 0.5) / n;
        float phi = 6.2832 * (seed + i * 0.381966 + 0.2 * (r1 - 0.5));
        vec3 mid = center + vec3(cos(phi), 0.0, sin(phi)) * c.halfW * 0.38 * (1.0 - 0.6 * f) + vec3(0.0, c.halfD * (-0.15 + 1.0 * f), 0.0);
        float R0 = c.halfW * (0.95 - 0.35 * f) * (0.8 + 0.4 * r2), a0 = 6.2832 * r3;
        A = mid + R0 * vec3(cos(a0), 0.0, sin(a0)) + vec3(0.0, (r4 - 0.5) * 0.3 * c.halfD, 0.0);
        B = mid + R0 * (0.75 + 0.5 * r1) * vec3(cos(a0 + 2.0944 + (r2 - 0.5)), 0.0, sin(a0 + 2.0944 + (r2 - 0.5))) + vec3(0.0, (r1 - 0.5) * 0.3 * c.halfD, 0.0);
        C = mid + R0 * (0.75 + 0.5 * r4) * vec3(cos(a0 + 4.1888 + (r3 - 0.5)), 0.0, sin(a0 + 4.1888 + (r3 - 0.5))) + vec3(0.0, (r2 - 0.5) * 0.3 * c.halfD, 0.0);
        N = normalize(cross(B - A, C - A)); if (N.y < 0.0) N = -N;
        shade = mix(1.0 - 2.0 * underShade, 1.0, 0.3 + 0.7 * f);
        lower = f < 0.45;
    } else if (form == 5) {
        // a flame: a narrow triangle on end, its foot somewhere in the crown's lower half, side by side with the others
        float phi = 6.2832 * (seed + i * 0.381966);
        float off = (i < 0.5 ? 0.0 : 0.3 + 0.35 * r1);
        vec3 foot = center + vec3(cos(phi), 0.0, sin(phi)) * c.halfW * off - vec3(0.0, c.halfD * (0.55 + 0.4 * r2), 0.0);
        float w = c.halfW * (0.3 + 0.2 * r3);
        float h = c.halfD * (1.55 + 0.45 * r4) * (1.0 - 0.45 * off) + (center.y - c.halfD * 0.0 - foot.y) * 0.0;
        vec3 up = normalize(mix(vec3(0.0, 1.0, 0.0), cross(F, Rh), F.y * F.y));
        A = foot - Rh * w; B = foot + Rh * w; C = foot + up * h + Rh * (r1 - 0.5) * 0.5 * w;
        N = normalize(Fh + Rh * (r2 - 0.5) * 1.4 + vec3(0.0, 0.4, 0.0));
        shade = 1.0 - 1.2 * underShade * (1.0 - r4);
    } else if (form == 1) {
        // a tier: its foot f of the way up the crown, wide below and narrow above, its point well into the next
        float f = (i + 0.6 * r1) / n;
        float y0 = top.y - 2.0 * c.halfD * (1.0 - 0.9 * f);
        float w = c.halfW * (1.0 - 0.72 * f) * (0.75 + 0.5 * r2);
        float h = 2.0 * c.halfD / n * (1.5 + 0.8 * r3);
        vec3 foot = vec3(c.xz.x, y0, c.xz.y) + Rh * (r4 - 0.5) * 0.3 * w;
        vec3 up = normalize(mix(vec3(0.0, 1.0, 0.0), cross(F, Rh), F.y * F.y));   // (from above the tiers lie open, not edge-on)
        A = foot - Rh * w; B = foot + Rh * w; C = foot + up * min(h, top.y + 0.15 * c.halfD - y0) + Rh * (r1 - 0.5) * 0.25 * w;
        N = normalize(Fh + Rh * (r2 - 0.5) * 1.2 + vec3(0.0, 0.55, 0.0));
        shade = mix(1.0 - 2.0 * underShade, 1.0, 0.35 + 0.65 * f);
        lower = f < 0.45;
    } else {
        bool weep = form == 3;   // (weeping: a small cap, and the skirt's triangles long, narrow and down past the crown's foot)
        float caps = weep ? 2.0 : ceil(n * 0.5), skirts = n - caps;
        if (i < caps) {
            // the cap: from a little past the top on the far side, down to the shoulders on this one
            float phi = 6.2832 * (seed + (i + 0.5 * (r1 - 0.5)) / caps), d = 3.1416 / caps * (0.9 + 0.5 * r2);
            A = onCrown(center, rad, 0.15 + 0.3 * r3, phi + 3.1416 + (r4 - 0.5));
            B = onCrown(center, rad, 0.85 + 0.45 * r1, phi - d);
            C = onCrown(center, rad, 0.85 + 0.45 * r4, phi + d);
        } else {
            // the skirt: hung from under the cap down the side
            float j = i - caps;
            float phi = 6.2832 * (seed + 0.37 + (j + 0.5 * (r1 - 0.5)) / max(skirts, 1.0)), d = 3.1416 / max(skirts, 1.0) * (0.85 + 0.5 * r2) * (weep ? 0.3 : 1.0);
            A = onCrown(center, rad, 0.45 + 0.3 * r3, phi + (r4 - 0.5) * 0.6);
            B = onCrown(center, rad, 1.45 + 0.5 * r1, phi - d);
            C = onCrown(center, rad, 1.45 + 0.5 * r4, phi + d);
            if (weep) { B.y = center.y - c.halfD * (0.5 + 0.6 * r1); C.y = B.y - c.halfD * 0.25 * (r4 - 0.5); }   // (a strip: its hem near level)
            shade = 1.0 - 1.2 * underShade;
            lower = true;
        }
        N = normalize(cross(B - A, C - A));
        if (dot(N, (A + B + C) / 3.0 - center) < 0.0) N = -N;
    }
    // The tree's lower triangles (lower: the trunk, the skirt, the lower tiers and layers) go before its top: each
    // tree at its own distance between lowerMeters' two values. The canopy skin, rising round the trees from about
    // there (terrain.js skinMeters), takes their place: from afar a tree is its top standing out of the canopy.
    if (lower && dist > mix(lowerMeters.x, lowerMeters.y, fRand(cell, ringParams.y + 31.0))) grow = 0.0;
    vec3 P = position.x < 0.5 ? A : position.x < 1.5 ? B : C;
    // where each pixel is in its triangle (vBary), in metres (vAlt: each corner's height over the edge across from
    // it; vLen: that edge's length)
    vBary = position.x < 0.5 ? vec3(1.0, 0.0, 0.0) : position.x < 1.5 ? vec3(0.0, 1.0, 0.0) : vec3(0.0, 0.0, 1.0);
    vLen = vec3(distance(B, C), distance(C, A), distance(A, B));
    float area2 = length(cross(B - A, C - A));
    vAlt = area2 / max(vLen, vec3(1e-4));
    // In pixels with distance (pixelAt, as the wooded ground): past pixelAt.x the triangle is drawn in blocks 2 pixels
    // wide, then 4, then 8: a block is leaf if its middle is in the triangle. The triangle is drawn a block's half
    // larger all round (about its middle), so the blocks on its edge are whole.
    float depthV = max(-(viewMatrix * vec4(center, 1.0)).z, 1.0);
    vPix = depthV < pixelAt.x ? 1.0 : depthV < pixelAt.y ? pixelPx.x : depthV < pixelAt.z ? pixelPx.y : pixelPx.z;
    if (vPix > 1.5) {
        float inPx = area2 / max(vLen.x + vLen.y + vLen.z, 1e-4) * pxPerRad / depthV;   // the circle inside it, pixels
        float sc = min(1.0 + 0.75 * vPix / max(inPx, 0.25), 4.0);
        P = (A + B + C) / 3.0 + (P - (A + B + C) / 3.0) * sc;
        vBary = vec3(1.0 / 3.0) + sc * (vBary - 1.0 / 3.0);
    }
    transformed = grow > 0.0 && k < triCount ? P : vec3(0.0);
    // the fringe (ANG_FRINGE): how deep the leaves cut, none where a leaf is under fringePx
    // (never deeper than a share of the triangle's own narrowest width: a frond or a small tree keeps its body)
    float cut = min(fringe.x, fringeShare * min(vAlt.x, min(vAlt.y, vAlt.z)));
    float apart = fringe.y * cut / max(fringe.x, 1e-4);
    vFringe = vec3(vKind > 0.5 ? 0.0 : cut * smoothstep(fringePx.x, fringePx.y, apart * pxPerRad / dist), apart, r2);
    vNw = N;
    vF = F;
    vTint = pow(c.tint.rgb, vec3(2.2)) * (1.0 + shadeJitter * (seed - 0.5)) * shade * (1.0 + tuftShade * (r3 - 0.5));
    vLight = c.light.gb;
}
`;

// Level 4, closed forest from the middle distance: canopy units. Where tree cover is closed (units.cover) single trees
// stop early and the canopy is built of units on a lattice (units.spacing): each unit a CROWN CANOPY (four triangles
// about a peak: a crown mass with shoulders, its rim dipping into the seams between neighbours) and, where the stand
// ends (cover falling off across the unit), a TREELINE FACE (two triangles hung from the canopy's rim to the ground on
// the open side). Colour, light and pixels: the forest's one rule (as the trees). Each unit comes in and goes out at
// its own distance in units.meters' bands, as the trees it replaces go at theirs: the levels mix, no line.
const UNIT_BEGIN_VERTEX = `
vec3 transformed = vec3(0.0);
vNw = vec3(0.0, 1.0, 0.0); vKind = 0.0;
{
    vec2 cell = ringOrigin + cellIJ;
    float U = ringParams.x;
    Crown c = crownAt(cell, ringParams, ringFade, cameraPosition.xz);
    float grow = c.grow;
    float h1 = fRand(cell, ringParams.y + 7.0), dv = distance(c.xz, cameraPosition.xz);
    if (c.cover < unitShape.x) grow = 0.0;
    if (dv < mix(unitMeters.x, unitMeters.y, h1) || dv > mix(unitMeters.z, unitMeters.w, h1)) grow = 0.0;
    float k = position.y, seed = fRand(cell, ringParams.y + 6.0);
    float salt = 700.0 + 13.0 * k;
    float r1 = fRand(cell, salt), r2 = fRand(cell, salt + 1.0), r3 = fRand(cell, salt + 2.0), r4 = fRand(cell, salt + 3.0);
    float H = c.height;
    vec3 center = vec3(c.xz.x, c.base + 0.8 * H, c.xz.y);
    vec3 toCam = cameraPosition - center;
    float dist = max(length(toCam), 1e-3);
    vec3 F = toCam / dist;
    // on a ridgeline (the ground a little way behind lower than the sight line over the unit's top: sky or far country
    // behind it) the unit is drawn in single pixels, not blocks: the outline against the sky is the finest thing in view
    float D0 = max(dv, 1.0), topY = c.base + H * unitShape.z, back = farTrees.y * U;
    bool ridge = topHeight(c.xz + (c.xz - cameraPosition.xz) / D0 * back) + H < cameraPosition.y + (topY - cameraPosition.y) * (D0 + back) / D0 - farTrees.z * H;
    vec3 A, B, C, N;
    float shade = 1.0;
    if (k < 3.5) {
        // crown canopy: the peak, and two of the four points of its rim
        A = vec3(c.xz.x, c.base + H * (unitShape.z + 0.3 * (seed - 0.5)), c.xz.y)
            + vec3(fRand(cell, 751.0) - 0.5, 0.0, fRand(cell, 752.0) - 0.5) * 0.5 * U;
        float j0 = k, j1 = mod(k + 1.0, 4.0);
        float a0 = 6.2832 * (seed + (j0 + 0.6 * (fRand(cell, 760.0 + j0) - 0.5)) / 4.0), a1 = 6.2832 * (seed + (j1 + 0.6 * (fRand(cell, 760.0 + j1) - 0.5)) / 4.0);
        float d0 = U * (0.6 + 0.35 * fRand(cell, 770.0 + j0)), d1 = U * (0.6 + 0.35 * fRand(cell, 770.0 + j1));
        float y0 = c.base + H * (unitShape.z - unitShape.w * (0.5 + fRand(cell, 780.0 + j0))), y1 = c.base + H * (unitShape.z - unitShape.w * (0.5 + fRand(cell, 780.0 + j1)));
        B = vec3(c.xz.x + cos(a0) * d0, y0, c.xz.y + sin(a0) * d0);
        C = vec3(c.xz.x + cos(a1) * d1, y1, c.xz.y + sin(a1) * d1);
        N = normalize(cross(B - A, C - A)); if (N.y < 0.0) N = -N;
    } else {
        // treeline face: on the side the cover falls off to
        float e = 1.5 * U;
        vec2 gr = vec2(unitCoverAt(c.xz + vec2(e, 0.0)) - unitCoverAt(c.xz - vec2(e, 0.0)), unitCoverAt(c.xz + vec2(0.0, e)) - unitCoverAt(c.xz - vec2(0.0, e)));
        float fall = length(gr);
        if (fall < unitShape.y) grow = 0.0;
        vec2 o = -gr / max(fall, 1e-4), t = vec2(-o.y, o.x);
        vec2 m = c.xz + o * U * (0.5 + 0.2 * (seed - 0.5));
        float w = U * 0.75, yTop = c.base + H * (unitShape.z - unitShape.w);
        vec2 tl = m - t * w * (0.8 + 0.4 * r1), tr = m + t * w * (0.8 + 0.4 * r2);
        vec2 bl = tl + o * H * 0.25 * (0.5 + r3), br = tr + o * H * 0.25 * (0.5 + r4);
        vec3 TL = vec3(tl.x, yTop + 0.2 * H * (fRand(cell, 790.0) - 0.5), tl.y), TR = vec3(tr.x, yTop + 0.2 * H * (fRand(cell, 791.0) - 0.5), tr.y);
        vec3 BL = vec3(bl.x, topHeight(bl) + 0.12 * H * fRand(cell, 792.0), bl.y), BR = vec3(br.x, topHeight(br) + 0.12 * H * fRand(cell, 793.0), br.y);
        if (k < 4.5) { A = TL; B = TR; C = BL; } else { A = TR; B = BR; C = BL; }
        N = normalize(cross(B - A, C - A)); if (dot(N.xz, o) < 0.0) N = -N;
        shade = 1.0 - 1.2 * underShade;
    }
    vec3 P = position.x < 0.5 ? A : position.x < 1.5 ? B : C;
    // where each pixel is in its triangle (vBary), in metres (vAlt: each corner's height over the edge across from
    // it; vLen: that edge's length)
    vBary = position.x < 0.5 ? vec3(1.0, 0.0, 0.0) : position.x < 1.5 ? vec3(0.0, 1.0, 0.0) : vec3(0.0, 0.0, 1.0);
    vLen = vec3(distance(B, C), distance(C, A), distance(A, B));
    float area2 = length(cross(B - A, C - A));
    vAlt = area2 / max(vLen, vec3(1e-4));
    // In pixels with distance (pixelAt, as the wooded ground): past pixelAt.x the triangle is drawn in blocks 2 pixels
    // wide, then 4, then 8: a block is leaf if its middle is in the triangle. The triangle is drawn a block's half
    // larger all round (about its middle), so the blocks on its edge are whole.
    float depthV = max(-(viewMatrix * vec4(center, 1.0)).z, 1.0);
    vPix = ridge || depthV < pixelAt.x ? 1.0 : depthV < pixelAt.y ? pixelPx.x : depthV < pixelAt.z ? pixelPx.y : pixelPx.z;
    if (vPix > 1.5) {
        float inPx = area2 / max(vLen.x + vLen.y + vLen.z, 1e-4) * pxPerRad / depthV;   // the circle inside it, pixels
        float sc = min(1.0 + 0.75 * vPix / max(inPx, 0.25), 4.0);
        P = (A + B + C) / 3.0 + (P - (A + B + C) / 3.0) * sc;
        vBary = vec3(1.0 / 3.0) + sc * (vBary - 1.0 / 3.0);
    }
    transformed = grow > 0.0 ? P : vec3(0.0);
    vWp = P;
    // the fringe (ANG_FRINGE): how deep the leaves cut, none where a leaf is under fringePx
    // (never deeper than a share of the triangle's own narrowest width: a frond or a small tree keeps its body)
    float cut = min(fringe.x, fringeShare * min(vAlt.x, min(vAlt.y, vAlt.z)));
    float apart = fringe.y * cut / max(fringe.x, 1e-4);
    vFringe = vec3(vKind > 0.5 ? 0.0 : cut * smoothstep(fringePx.x, fringePx.y, apart * pxPerRad / dist), apart, r2);
    vNw = N;
    vF = F;
    vTint = pow(c.tint.rgb, vec3(2.2)) * (1.0 + shadeJitter * (seed - 0.5)) * shade * (1.0 + tuftShade * (r3 - 0.5));
    vLight = c.light.gb;
}
`;

// (terrain.js uses it for the far canopy's blocks, the canopy units here for their triangles: one tone for both)
export const CANOPY_TONE_GLSL = `
// The far canopy in one function: the tone (x the canopy's colour) of a block of pixels, from its size on the ground
// and where it is. Fitted to a photograph of laurel canopy from above (Garajonay, La Gomera) cut into blocks
// (tools: S:/island-lod/study; LABS): the spread of block brightness about the mean falls with block size s (in
// crowns) as 0.13 s^-0.37 up to one crown and 0.13 s^-1.6 past it; a fifth of small blocks are dark seams between
// crowns, none once a block is half a crown. Built of what makes that: each crown its own level (nearest point of
// a jittered lattice), each lobe of a crown its own, dark seams where crowns and lobes meet, and block-by-block
// leaves for the rest of the measured spread; each part fades as blocks grow past it. In steps (canopyLook.w).
uniform float blockCrown;
uniform vec4 canopyLook;    // lobe size (crowns), a crown's level, a lobe's level (spreads), tone step
uniform vec2 canopySeam;    // seam width (crowns), darkness
uniform vec3 canopyCalm;    // the spread falls from the first distance to the second, to this share of itself
vec2 canopyVor(vec2 p, int salt) {   // x: the nearest point's own number 0..1; y: how far inside its border (0: on it)
    vec2 c = floor(p);
    float f1 = 9.0, f2 = 9.0, own = 0.0;
    for (int j = -1; j <= 1; j++) for (int i = -1; i <= 1; i++) {
        ivec2 q = ivec2(c) + ivec2(i, j);
        vec2 h = ecoHash2(q + ivec2(salt, 7 * salt));
        float d = distance(p, vec2(q) + 0.15 + 0.7 * h);
        if (d < f1) { f2 = f1; f1 = d; own = fract(h.x * 17.31 + h.y * 5.71); } else f2 = min(f2, d);
    }
    return vec2(own, f2 - f1);
}
// low: how low the view is over the canopy (0: straight down; 1: along it). Seen from above in flat light the spread is
// the Garajonay photograph's; seen at an angle in sun (photographs of rainforest from a tower, of spruce from a drone,
// of a sunlit crown) it is two to three times that at every block size (0.30 s^-0.42 to one crown, s^-0.8 past it), and
// lopsided: most blocks a little under the mean, a sixth of them sunlit at 1.5 to 2.5 times it: the tone is the
// exponential of the sum, which gives that shape.
float canopyTone(vec2 xz, float m, float low, float dist) {
    float s = m / blockCrown;
    float calm = mix(1.0, canopyCalm.z, smoothstep(canopyCalm.x, canopyCalm.y, dist));   // (far off the air evens the canopy out)
    vec2 x = (floor(xz / m) + 0.5) * m / blockCrown;
    vec2 cr = canopyVor(x, 11), lb = canopyVor(x / canopyLook.x, 23);
    float A = mix(0.13, 0.30, low) * calm;
    float sig = s <= 1.0 ? min(A * pow(s, -mix(0.37, 0.42, low)), mix(0.56, 0.9, low)) : A * pow(s, -mix(1.6, 0.8, low));
    float k = A / 0.13;
    float wc = canopyLook.y * k * min(1.0, pow(s, -mix(1.5, 0.8, low))), wl = canopyLook.z * k * min(1.0, canopyLook.x / s);
    float fine = sqrt(max(sig * sig - wc * wc - wl * wl, 0.0));
    float leaf = ecoHash2(ivec2(floor(xz / m)) + ivec2(3 * int(m) + 5, 91)).x;
    float g = 3.46 * (wc * (cr.x - 0.5) + wl * (lb.x - 0.5) + fine * (leaf - 0.5));
    float sl = sqrt(log(1.0 + sig * sig));
    float v = exp(g * sl / max(sig, 1e-4) - 0.5 * sl * sl);
    float dark = canopySeam.y * (1.0 - 0.5 * low) * calm;
    float seam = clamp(1.0 - cr.y / (canopySeam.x + 0.6 * s), 0.0, 1.0) * clamp(1.0 - s / 0.5, 0.0, 1.0);
    float lseam = clamp(1.0 - lb.y / ((0.6 * canopySeam.x + 0.6 * s) / canopyLook.x), 0.0, 1.0) * clamp(1.0 - s / 0.15, 0.0, 1.0);
    v *= (1.0 - dark * seam) * (1.0 - 0.5 * dark * lseam);
    return max(floor(v / canopyLook.w + 0.5) * canopyLook.w, 0.05);
}
`;

// The units' triangles take the far canopy's tone (CANOPY_TONE_GLSL), block by block as the canopy behind them does:
// the unit gives the outline, the tone the crowns, lobes and seams on it.
const UNIT_TONE_PARS = `
uniform float pxPerRad;
vec2 ecoHash2(ivec2 c) {
    uvec2 q = uvec2(c) * uvec2(1597334673u, 3812015801u);
    uint n = (q.x ^ q.y) * 1597334673u;
    uvec2 r = uvec2(n, n * 3812015801u);
    return vec2(r) * (1.0 / 4294967295.0);
}
` + CANOPY_TONE_GLSL + LEAF_GLSL;
const UNIT_TONE = `
{
    vec2 po = (floor(gl_FragCoord.xy / vPix) + 0.5) * vPix - gl_FragCoord.xy;
    vec3 wp = vWp + dFdx(vWp) * po.x + dFdy(vWp) * po.y;
    float m = exp2(floor(log2(clamp(vPix / (gl_FragCoord.w * pxPerRad), 0.05, 2048.0))));
    diffuseColor.rgb *= canopyTone(wp.xz, m, 1.0 - abs(vF.y), 1.0 / gl_FragCoord.w);
    diffuseColor.rgb *= leafField(vWp, 1.0 / (gl_FragCoord.w * pxPerRad), 1.0).x;   // (the leaf clumps of the near trees, as far as they show)
}
`;

// Far trees as pixels (the rings past the first): one tree of each ring cell, standing, drawn as a block of the
// distance's pixel size (pixelAt): as wide and tall as the tree comes to in whole blocks, never under one, set on
// the blocks' grid. They stand up from the canopy skin: the treeline on a ridge, the lone trees on a bare slope.
const BLOCK_BEGIN_VERTEX = `
vec3 transformed = vec3(0.0);
vNw = vec3(0.0, 1.0, 0.0); vKind = 0.0; vPix = 1.0; vBary = vec3(1.0); vAlt = vec3(1.0); vLen = vec3(1.0); vFringe = vec3(0.0);
vec4 blockClip = vec4(0.0, 0.0, 2.0, 1.0);   // (nowhere)
{
    vec2 cell = ringOrigin + cellIJ;
    Crown c = crownAt(cell, ringParams, ringFade, cameraPosition.xz);
    vec3 mid = vec3(c.xz.x, c.base + c.height - c.halfD, c.xz.y);
    vec4 cc = projectionMatrix * viewMatrix * vec4(mid, 1.0);
    transformed = mid;   // (the haze and the light are worked out from here; the corners are set after: blockClip)
    vec3 F = normalize(cameraPosition - mid);
    // Only where a tree shows as a tree: in open stands (cover under farTrees.x), and on edges: where the ground
    // a little way behind it (farTrees.y cells on, with trees as tall on it) is below the line from the eye over its
    // top: a ridge, a brow, the rim of a stand above a drop. Inside closed canopy facing the eye the canopy's own
    // blocks carry it (terrain.js blockAt) and no tree is drawn.
    float D0 = max(distance(c.xz, cameraPosition.xz), 1.0), topY = c.base + c.height;
    float back = farTrees.y * ringParams.x;
    float sight = cameraPosition.y + (topY - cameraPosition.y) * (D0 + back) / D0;
    bool edge = topHeight(c.xz + (c.xz - cameraPosition.xz) / D0 * back) + c.height < sight - farTrees.z * c.height;
    if (c.grow > 0.0 && cc.w > 1.0 && position.y < 1.5 && (c.cover < farTrees.x || edge)) {
        float n = edge ? 1.0 : cc.w < pixelAt.y ? pixelPx.x : cc.w < pixelAt.z ? pixelPx.y : pixelPx.z;   // (on a ridgeline: single pixels)
        vec2 want = vec2(c.wide, 2.0 * c.halfD) * pxPerRad / cc.w;
        vec2 sz = max(floor(want / n + 0.5), vec2(1.0)) * n;
        // (a tree smaller than a block is not every time a whole block: as often as its share of one, so open
        // stands do not fill up with distance)
        if (fRand(cell, ringParams.y + 60.0) >= (want.x * want.y) / (sz.x * sz.y)) sz = vec2(0.0);
        vec2 at = (cc.xy / cc.w * 0.5 + 0.5) * viewPx;
        vec2 lo = floor((at - 0.5 * sz) / n + 0.5) * n;
        vec2 uv = position.y < 0.5 ? (position.x < 0.5 ? vec2(0.0) : position.x < 1.5 ? vec2(1.0, 0.0) : vec2(1.0))
                                   : (position.x < 0.5 ? vec2(0.0) : position.x < 1.5 ? vec2(1.0) : vec2(0.0, 1.0));
        blockClip = vec4(((lo + uv * sz) / viewPx * 2.0 - 1.0) * cc.w, cc.z, cc.w);
    }
    float seed = fRand(cell, ringParams.y + 6.0);
    vec3 Fh = normalize(vec3(F.x, 0.0, F.z) + vec3(1e-5, 0.0, 0.0));
    vNw = normalize(Fh * 0.5 + vec3(0.0, 0.85, 0.0));
    vF = F;
    vTint = pow(c.tint.rgb, vec3(2.2)) * (1.0 + shadeJitter * 1.5 * (seed - 0.5));
    vLight = c.light.gb;
}
`;
const ANG_FRAG_PARS = `
uniform float translucency, hotspot, skyFloor;
uniform vec3 sunDir, sunTint, trunkColor;
varying vec3 vTint, vF, vNw;
varying vec2 vLight;
varying float vKind, vPix;
varying vec3 vBary, vAlt, vLen;
varying vec3 vFringe;
varying vec3 vWp;
`;
const ANG_PIXELS = `
if (vPix > 1.5) {
    vec2 po = (floor(gl_FragCoord.xy / vPix) + 0.5) * vPix - gl_FragCoord.xy;
    vec3 pb = vBary + dFdx(vBary) * po.x + dFdy(vBary) * po.y;
    if (min(pb.x, min(pb.y, pb.z)) < 0.0) discard;
}
`;
// The fringe: a triangle's edge is not a straight cut but leaves: within fringe.x metres of an edge the triangle is
// cut back between points fringe.y apart, each point a leaf reaching out to the edge, of its own length. Only pixels
// in that band do the work (the inside of a triangle: one comparison), and only on trees near enough for a leaf to
// show. Every edge gets it, not only the ones with sky or ground behind: what is behind is not known while drawing,
// and where it is more leaves the cut shows little.
const ANG_FRINGE = `
if (vFringe.x > 0.0) {
    vec3 de = vBary * vAlt;   // metres to the edges across from A, B, C
    float d, t, e;
    if (de.x < de.y && de.x < de.z) { d = de.x; t = vBary.y / max(vBary.y + vBary.z, 1e-4) * vLen.x; e = 1.0; }
    else if (de.y < de.z) { d = de.y; t = vBary.z / max(vBary.z + vBary.x, 1e-4) * vLen.y; e = 2.0; }
    else { d = de.z; t = vBary.x / max(vBary.x + vBary.y, 1e-4) * vLen.z; e = 3.0; }
    if (d < vFringe.x) {
        float sd = floor(vFringe.z * 4096.0 + 0.5) / 4096.0;
        float u = t / vFringe.y + e * 7.31 + sd * 31.0;
        float r = fract(sin((floor(u) + e * 53.0) * 91.7 + sd * 47.3) * 43758.5453);
        float leaf = vFringe.x * (0.3 + 0.7 * r) * (1.0 - abs(2.0 * fract(u) - 1.0));
        if (d < vFringe.x - leaf) discard;
    }
}
`;

export const PIXEL_GLSL = `
// Foliage in pixels (main.js foliagePixels): past pixelAt.x metres the leaves are drawn in blocks 2 picture pixels wide,
// past .y in 4, past .z in 8. Every pixel of a block takes the pattern's place of the block's middle (its own, moved
// there along the surface it is on), so shapes cut in the shader come out in squares. No extra drawing: the ground,
// trunks' and the rest of the picture stay at full resolution.
uniform vec3 pixelAt, pixelPx;   // pixelPx: the blocks' widths in pixels in the three zones (1, 1, 1: everything in single pixels)
float pixelZone = 0.0;   // 1 past pixelAt.x: where foliage is drawn by density (terrain.js blockAt), whatever the block's width
float pixelN = 1.0;   // the block's width in pixels, once pixelOffset has run
vec2 pixelOffset() {
    float d = 1.0 / gl_FragCoord.w;
    float n = d < pixelAt.x ? 1.0 : d < pixelAt.y ? pixelPx.x : d < pixelAt.z ? pixelPx.y : pixelPx.z;
    pixelN = n; pixelZone = d < pixelAt.x ? 0.0 : 1.0;
    return (floor(gl_FragCoord.xy / n) + 0.5) * n - gl_FragCoord.xy;
}
`;
const CROWN_FRAG_PARS = `
uniform float tuftShade, tuftRelief, underShade, translucency, hotspot, skyFloor;
uniform vec3 sunDir, sunTint, trunkColor;
varying vec2 vQ;
varying vec3 vR, vU, vF;
varying vec3 vTint;
varying vec2 vLight;
varying float vSeed, vTrunkW;
varying vec4 vB0, vB1, vB2, vB3, vFork;
// s is a per-plant seed handed down as a varying: interpolation jitters it by a few ulps per pixel, which the sine hash
// blows up into per-pixel noise (a speckled fringe); snap it to a grid first
float tRand(float s, float k) { s = floor(s * 4096.0 + 0.5) / 4096.0; return fract(sin(s * 91.7 + k * 47.3) * 43758.5453); }
float segDist(vec2 p, vec2 a, vec2 b) { vec2 ab = b - a; float h = clamp(dot(p - a, ab) / max(dot(ab, ab), 1e-6), 0.0, 1.0); return length(p - a - ab * h); }
` + PIXEL_GLSL;
// each blob a clump of lobes; the nearest-to-viewer lobe wins for the normal
const CROWN_COLOR = `
vec2 po = pixelOffset();
vec2 pQ = vQ + dFdx(vQ) * po.x + dFdy(vQ) * po.y;
vec4 B[4] = vec4[4](vB0, vB1, vB2, vB3);
float edge = -1e9, best = -1e9, tj = 0.0, ao = 1.0;
vec3 tn = vec3(0.0, 0.0, 1.0);
for (int i = 0; i < 4; i++) {
    vec4 b = B[i];
    if (b.z <= 0.0) continue;
    float s = vSeed * 7.0 + float(i) * 1.37;
    vec2 d = (pQ - b.xy) / b.zw;
#ifdef ANGULAR
    // a clump of leaves is one triangle: inside three edges at uneven angles and distances from its middle
    float e = 1e9;
    for (int l = 0; l < 3; l++) {
        float fl = float(l);
        float a = 6.2832 * (fl / 3.0 + 0.22 * (tRand(s, fl) - 0.5) + tRand(s, 3.0));
        e = min(e, 0.3 + 0.16 * tRand(s, fl + 5.0) - dot(d, vec2(cos(a), sin(a))));
    }
#else
    float e = 0.6 - length(d);
    for (int l = 0; l < 3; l++) {
        float fl = float(l);
        float a = 6.2832 * (fl / 3.0 + 0.3 * tRand(s, fl));
        e = max(e, 0.42 + 0.1 * tRand(s, fl + 5.0) - length(d - (0.4 + 0.1 * tRand(s, fl + 9.0)) * vec2(cos(a), sin(a))));
    }
#endif
    e *= min(b.z, b.w);                     // in metres
    edge = max(edge, e);
    if (e > 0.0) {
#ifdef ANGULAR
        // (flat: one facing for the whole triangle, tipped a little its own way)
        float fa = 6.2832 * tRand(s, 17.0);
        d = 0.45 * vec2(cos(fa), sin(fa));
#endif
        float z = sqrt(max(0.0, 1.0 - dot(d, d)));
        float top = z * min(b.z, b.w) + 0.3 * b.y;
        if (top > best) { best = top; tn = normalize(vec3(d, z + 0.2)); tj = tRand(s, 29.0); ao = clamp(0.55 + 0.45 * (0.5 + 0.5 * d.y) + 0.2 * z, 0.0, 1.0); }
    }
}
// single trees: the trunk up to the fork and a limb out to each clump
float bark = -1e9;
if (vTrunkW > 0.0) {
    bark = vTrunkW - segDist(pQ, vFork.zw, vFork.xy);
    for (int i = 0; i < 4; i++) if (B[i].z > 0.0) bark = max(bark, 0.6 * vTrunkW - segDist(pQ, vFork.xy, B[i].xy));
}
float aa = max(length(fwidth(vQ)), 1e-4);
bool trunk = edge <= 0.0 && bark > 0.0;
float cover = clamp(0.5 + max(edge, bark) / aa, 0.0, 1.0);
if (po != vec2(0.0)) cover = step(0.5, cover);   // (in blocks: no soft edge)
if (cover <= 0.0) discard;
vec3 nLocal = trunk ? vec3(0.0, 0.0, 1.0) : normalize(mix(vec3(tn.xy * 0.6, 1.0), tn, tuftRelief));
vec3 nWorld = normalize(nLocal.x * vR + nLocal.y * vU + nLocal.z * vF);
vec3 crownN = (viewMatrix * vec4(nWorld, 0.0)).xyz;
diffuseColor.rgb = trunk ? trunkColor : vTint * mix(1.0 - 2.0 * underShade, 1.0, ao) * (1.0 + tuftShade * (tj - 0.5));
diffuseColor.a = cover;
`;

// --- The close-up trees ---
// One instance per ring-0 spot near the viewer; the instance's template is a
// trunk, `mains` limbs, `mains` x `subs` branches and `tuftsPerTip` tufts per
// branch tip (attribute part: kind 0 trunk, 1 limb, 2 branch, 3 tuft; index; corner). Everything about the tree comes from crownAt() and
// hashes of its spot, as for its card.
const TREE_VERT_PARS = `
attribute vec2 cellIJ;
attribute vec4 part;
uniform vec2 ringOrigin, nearCut, farCut, lodPx;
uniform vec4 ringParams, ringFade;
uniform float shadeJitter, trunkWidth, limbWidth, tuftSize, perTip, pxPerRad, lodMode;
uniform vec3 tuftStyles;
varying vec2 vQ;
varying float vKind, vAO, vSeed, vStyle;
varying vec3 vN, vR, vU, vF;
varying vec3 vTint;
varying vec2 vLight;
` + CROWN_COMMON + `
#ifdef SHRUBS
uniform sampler2D fShrubs;
uniform float shrubHeight, shrubWidth, treeShade;
uniform vec3 typeColor[${MAX_TYPES}];
// a shrub at a spot of the shrub grid (ringParams.x apart), from the ecology's shrub layer
Crown shrubAt(vec2 cell) {
    Crown c;
    c.xz = (cell + 0.1 + 0.8 * vec2(fRand(cell, 900.0), fRand(cell, 901.0))) * ringParams.x;
    vec2 uv = (c.xz + 0.5 * fEcoMeters) / (fEcoSize * fEcoMeters);
    vec4 sl = texture2D(fShrubs, uv);
    int type = int(texelFetch(fShrubs, clamp(ivec2(floor(c.xz / fEcoMeters + 0.5)), ivec2(0), ivec2(fEcoSize) - 1), 0).b * 255.0 + 0.5);
    float height = sl.g * shrubHeight * (1.0 + sizeJitter * (fRand(cell, 904.0) - 0.5));
    // as for the trees' crowns: they cover as much ground as the layer's cover says (present at sqrt(cover)
    // of the spots, each spreading to ~spacing * cover^0.25), but never flatter than a quarter as tall as wide
    c.grow = (type < ${MAX_TYPES} && fRand(cell, 902.0) < sqrt(sl.r) && height > 0.2) ? 1.0 : 0.0;
    c.tint = vec4(typeColor[type < ${MAX_TYPES} ? type : 0], 1.0);
    c.light = texture2D(topL, c.xz / topExtent);
    if (c.light.a < 0.5) c.grow = 0.0;   // not on water
    float trees = texture2D(fCover, uv).g;
    c.light.g *= 1.0 - treeShade * trees;
    c.height = height;
    c.halfW = 0.5 * min(4.0 * height, max(shrubWidth * height, 1.1 * ringParams.x * sqrt(sqrt(sl.r)))) * (0.8 + 0.4 * fRand(cell, 905.0));
    c.halfD = 0.45 * height;
    c.base = topHeight(c.xz) - sink * height;
    c.leader = 0.0;
    return c;
}
#define CROWN_HERE shrubAt(cell)
#else
#define CROWN_HERE crownAt(cell, ringParams, ringFade, cameraPosition.xz)
#endif
` + TREE_SKELETON;
const TREE_BEGIN_VERTEX = `
vec3 transformed = vec3(0.0);
{
    vec2 cell = ringOrigin + cellIJ;
    Crown c = CROWN_HERE;
    float dCut = distance(c.xz, cameraPosition.xz), nearHere = mix(nearCut.x, nearCut.y, fRand(cell, ringParams.y + 7.0));
#ifdef FAR
    // the far level: from where this plant's detailed self stops (same cell, same hash) out to farCut
    bool on = c.grow > 0.5 && dCut >= nearHere && dCut < mix(farCut.x, farCut.y, fRand(cell, ringParams.y + 8.0));
#else
    bool on = c.grow > 0.5 && dCut < nearHere;
#endif
    Tree t = treeOf(c, cell, ringParams.y);
    float meanR = 0.5 * (c.halfW + c.halfD);
    // detail by size on screen: 1 at lodPx.y px (crown radius) and more, 0 at lodPx.x (where the card takes over)
    float lod = clamp((meanR / max(distance(cameraPosition, t.C), 1e-3) * pxPerRad - lodPx.x) / (lodPx.y - lodPx.x), 0.0, 1.0);
    float kind = part.x, k = part.y;
    float w0 = trunkWidth * c.height;
    vec3 P, N, R, U, toCam;
    if (kind > 2.5) {
        // a tuft, in the clump round a branch tip, more on its outer side
        float tip = floor(k / perTip), m = floor(tip / subs), j = tip - m * subs, i = k - tip * perTip;
        vec3 T = tipOf(t, mainEnd(t, m), m, j);
        float q = 600.0 + 5.0 * k;
        vec3 h3 = vec3(fRand(cell, q), fRand(cell, q + 1.0), fRand(cell, q + 2.0)) - 0.5;
        float spread = clump * meanR, scale = 1.0;
        float tips = mains * subs, total = tips * perTip;
        if (lodMode < 0.5) {
            // drop: fewer tufts as the tree shrinks on screen (one per tip first, the limbs taking turns),
            // each larger so the crown keeps its area; down to one per main limb
            float rank = i * tips + j * mains + m;
            float keep = max(mains, floor(total * lod + 0.5));
            if (rank >= keep) on = false;
            scale = min(sqrt(total / keep), 3.0);
        } else if (lod < 0.66) {
            // merge: below 2/3 one tuft per tip, covering its clump; below 1/3 one per main limb
            if (i > 0.5) on = false;
            spread = 0.0;
            scale = (tuftSize + clump) / tuftSize;
            if (lod < 0.33) {
                if (j > 0.5) on = false;
                vec4 lc = limbClump(t, m, meanR);
                T = lc.xyz;
                scale = lc.w / (tuftSize * meanR);
            }
        }
#ifdef FAR
        T = t.C; spread = 0.0; scale = 1.0 / tuftSize;   // one tuft, the whole plant
#endif
        vec3 outw = normalize((T - t.C) / t.rad + vec3(0.0, 1e-3, 0.0));
        vec3 off = normalize(h3 + 0.45 * outw + vec3(0.0, 0.2, 0.0));
        P = T + off * spread * (0.35 + 0.65 * fRand(cell, q + 3.0));
        N = normalize(mix(outw, off, 0.5));
        toCam = normalize(cameraPosition - P);
        R = normalize(abs(toCam.y) > 0.999 ? vec3(1.0, 0.0, 0.0) : cross(vec3(0.0, 1.0, 0.0), toCam));
        U = cross(toCam, R);
        float a = 6.2832 * fRand(cell, q + 4.0);
        vec2 qq = mat2(cos(a), sin(a), -sin(a), cos(a)) * part.zw;
        P += (R * qq.x + U * qq.y) * tuftSize * meanR * scale * TUFT_SHRINK * (0.75 + 0.5 * fRand(cell, q + 1.5));
        float rel = length((P - t.C) / t.rad);
        vAO = clamp(0.45 + 0.45 * rel + 0.2 * outw.y, 0.0, 1.0);
        float st = fRand(cell, q + 5.0) * (tuftStyles.x + tuftStyles.y + tuftStyles.z);
        vStyle = st < tuftStyles.x ? 0.0 : (st < tuftStyles.x + tuftStyles.y ? 1.0 : 2.0);
    } else {
        // the trunk to the fork; a main limb from the fork; a branch from along its main limb
        vec3 A = vec3(c.xz.x, c.base, c.xz.y), B = t.fork;
        float w = w0;
        if (kind > 1.5 && lod < 0.4) on = false;
        if (kind > 0.5) {
            float m = kind > 1.5 ? floor(k / subs) : k;
            vec4 me = mainEnd(t, m);
            A = mainStart(t, m); B = me.xyz; w = limbWidth * w0 * (t.leader ? 0.6 : 1.0);
            if (kind > 1.5) {
                float j = k - m * subs;
                A = mix(A, me.xyz, 0.45 + 0.55 * j / max(subs - 1.0, 1.0));
                B = tipOf(t, me, m, j);
                w = 0.5 * limbWidth * w0;
            }
        }
        // each member runs on a little past where the next ones start (they grow out of it, not off its tip)
        B = A + (B - A) * (kind < 0.5 ? (t.leader ? 1.05 : 1.5) : (kind < 1.5 ? 1.3 : 1.0));
        vec3 ax = normalize(B - A + vec3(0.0, 1e-4, 0.0));
        vec3 S1 = normalize(cross(ax, abs(ax.y) < 0.9 ? vec3(0.0, 1.0, 0.0) : vec3(1.0, 0.0, 0.0)));
        vec3 S2 = cross(ax, S1);
        float a = 6.2832 * fRand(cell, 800.0 + k + 20.0 * kind);
        vec3 Sa = cos(a) * S1 + sin(a) * S2, Sb = cross(ax, Sa);
        bool second = abs(part.z) > 1.5;
        vec3 S = second ? Sb : Sa;
        P = mix(A, B, part.w) + S * sign(part.z) * 0.5 * w;
        toCam = normalize(cameraPosition - P);
        N = second ? Sa : Sb;
        N *= sign(dot(N, toCam) + 1e-6);
        R = S; U = ax;
        vAO = 0.7;
    }
    transformed = on ? P : vec3(0.0);
    vQ = part.zw;
    if (kind < 2.5) vStyle = 0.0;
    vN = N; vR = R; vU = U; vF = toCam;
    vKind = kind;
    vTint = pow(c.tint.rgb, vec3(2.2)) * (1.0 + shadeJitter * (fRand(cell, ringParams.y + 5.0) - 0.5));
    vLight = c.light.gb;
    vSeed = fRand(cell, 700.0 + k + 50.0 * kind);
}
`;
const TREE_FRAG_PARS = `
uniform vec2 leafPx;
uniform float tuftShade, tuftRelief, underShade, translucency, hotspot, skyFloor;
uniform vec3 sunDir, sunTint, trunkColor;
varying vec2 vQ;
varying float vKind, vAO, vSeed, vStyle;
varying vec3 vN, vR, vU, vF;
varying vec3 vTint;
varying vec2 vLight;
// s is a per-plant seed handed down as a varying: interpolation jitters it by a few ulps per pixel, which the sine hash
// blows up into per-pixel noise (a speckled fringe); snap it to a grid first
float tRand(float s, float k) { s = floor(s * 4096.0 + 0.5) / 4096.0; return fract(sin(s * 91.7 + k * 47.3) * 43758.5453); }
uint fHashT(uvec2 v) { uint h = v.x * 0x9E3779B1u ^ v.y * 0x85EBCA77u; h ^= h >> 15; h *= 0x2C1B3C6Du; h ^= h >> 12; return h; }
float vHash(vec2 i) { return float(fHashT(uvec2(ivec2(i) + 4096))) / 4294967296.0; }
float vNoise(vec2 p) {
    vec2 i = floor(p), f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    return mix(mix(vHash(i), vHash(i + vec2(1.0, 0.0)), f.x), mix(vHash(i + vec2(0.0, 1.0)), vHash(i + vec2(1.0)), f.x), f.y);
}
` + PIXEL_GLSL;
const TREE_COLOR = `
vec2 po = pixelOffset();
vec2 pQ = vQ + dFdx(vQ) * po.x + dFdy(vQ) * po.y;
vec3 treeN = normalize(vN);
float cover = 1.0;
if (vKind > 2.5) {
    // a tuft (drawn inside its triangle, whose incircle is the unit disc)
    float edge = -1.0;
    float aa = max(length(fwidth(vQ)), 1e-4);
    float detail = smoothstep(leafPx.x, leafPx.y, 1.0 / (6.0 * aa));   // single leaves (1/6 of a tuft) only once they are leafPx wide
#ifdef ANGULAR
    edge = 1.0;   // a clump of leaves is its triangle, whole
    if (edge > 0.0) {
    } else if (vStyle < 1.5) {
#else
    if (vStyle < 1.5) {
#endif
        // a few clusters round a middle one
        edge = 0.5 - length(pQ);
        for (int k = 0; k < 4; k++) {
            float fk = float(k);
            float a = 6.2832 * (fk / 4.0 + 0.2 * tRand(vSeed, fk));
            vec2 c = (0.4 + 0.15 * tRand(vSeed, fk + 4.0)) * vec2(cos(a), sin(a));
            edge = max(edge, 0.36 + 0.12 * tRand(vSeed, fk + 8.0) - length(pQ - c));
        }
        if (vStyle < 0.5) {
            // leaves: toward the outline the clusters break up into single round leaves
            vec2 g = pQ * 6.0 + vSeed * 13.0;
            float leaf = 0.45 - length(fract(g) - 0.5) + 0.25 * (vHash(floor(g)) - 0.5);
            edge = mix(edge, edge > 0.18 ? edge : min(edge + 0.2, leaf) - 0.02, detail);
        } else {
            // clumps: the outline ragged at the scale of single leaves (value noise, two octaves)
            // each octave only once its grain is leafPx wide on screen (finer: a dither through alpha-to-coverage)
            float d5 = smoothstep(leafPx.x, leafPx.y, 1.0 / (5.0 * aa)), d11 = smoothstep(leafPx.x, leafPx.y, 1.0 / (11.0 * aa));
            edge -= 0.2 * (d5 * 0.67 * (vNoise(pQ * 5.0 + vSeed * 31.0) - 0.45) + d11 * 0.33 * (vNoise(pQ * 11.0 + vSeed * 17.0) - 0.45));
        }
    } else {
        // a spray: long leaves fanning out from the middle
        for (int k = 0; k < 7; k++) {
            float fk = float(k);
            float a = 6.2832 * (fk / 7.0 + 0.08 * tRand(vSeed, fk));
            vec2 d = vec2(cos(a), sin(a));
            float L = 0.55 + 0.4 * tRand(vSeed, fk + 3.0), W = 0.13 + 0.06 * tRand(vSeed, fk + 6.0);
            vec2 e = vec2((dot(pQ, d) - 0.5 * L) / (0.5 * L), dot(pQ, vec2(-d.y, d.x)) / W);
            edge = max(edge, (1.0 - length(e)) * W);
        }
    }
    cover = clamp(0.5 + edge / aa, 0.0, 1.0);
    if (po != vec2(0.0)) cover = step(0.5, cover);
    if (cover <= 0.0) discard;
#ifndef ANGULAR
    vec3 dome = vR * pQ.x + vU * pQ.y + vF * sqrt(max(0.0, 1.0 - 0.8 * dot(pQ, pQ)));
    treeN = normalize(mix(treeN, normalize(dome), tuftRelief * 0.6));
#else
    treeN = normalize(treeN + 0.5 * (vR * (tRand(vSeed, 21.0) - 0.5) + vU * (tRand(vSeed, 22.0) - 0.5)));
#endif
    diffuseColor.rgb = vTint * mix(1.0 - 2.0 * underShade, 1.0, clamp(vAO, 0.0, 1.0)) * (1.0 + tuftShade * (vSeed - 0.5));
} else {
    diffuseColor.rgb = trunkColor * (0.85 + 0.3 * vSeed);
}
diffuseColor.a = cover;
`;

// (resolves once the top view is drawn: the whole island at terrain.topMeshes()'s level has to load first)
export async function createForest({ scene, renderer, terrain, overrides = {} }) {
    const cfg = { ...FOREST_DEFAULTS, ...overrides };
    const man = terrain.manifest, eco = man.ecology, tex = eco?.texture;
    if (!tex || !tex.trees) {
        console.warn('[forest] no tree image in the data (run tools/island/build-tiles.py after bake-ecology.py)');
        return { update() {}, get stats() { return {}; } };
    }
    const top = await renderTopView(renderer, await terrain.topMeshes(), man, cfg);
    const loader = new THREE.TextureLoader();
    const load = (n) => {
        const t = loader.load(`${terrain.config.baseUrl}${n}?b=${man.build}`);
        t.colorSpace = THREE.NoColorSpace;   // decoded in the shader
        t.flipY = false;                      // row 0 is the north edge (z = 0)
        t.minFilter = THREE.LinearFilter; t.generateMipmaps = false;
        t.wrapS = t.wrapT = THREE.ClampToEdgeWrapping;
        return t;
    };
    const fTrees = load(tex.trees), fCover = load(tex.cover);
    fTrees.minFilter = fTrees.magFilter = THREE.NearestFilter;
    if (eco.types.length > MAX_TYPES) console.warn(`forest: ${eco.types.length} plant types, the shaders tell ${MAX_TYPES} apart`);
    const typeShape = Array.from({ length: MAX_TYPES }, (_, i) => {
        const t = eco.types[i];
        if (t && t.layer === 'tree' && !cfg.types[t.name]) console.warn(`forest: no crown shape for plant type ${t.name}: the default`);
        const s = (t && cfg.types[t.name]) ?? cfg.defaultType;
        return new THREE.Vector4(s.width, s.depth, s.leader ? 1 : 0, Math.max(0, FORMS.indexOf(s.form ?? (s.leader ? 'tiers' : 'dome'))));
    });
    const typeIndex = (name) => eco.types.findIndex(t => t.name === name && t.layer === 'tree');
    const typeMate = Array.from({ length: MAX_TYPES }, (_, i) => {
        const s = (eco.types[i] && cfg.types[eco.types[i].name]) ?? cfg.defaultType, m = s.mates ?? [];
        return new THREE.Vector4(m[0] ? typeIndex(m[0]) : -1, m[1] ? typeIndex(m[1]) : (m[0] ? typeIndex(m[0]) : -1), s.tall ?? 12, 0);
    });
    const kindColor = Array.from({ length: MAX_TYPES }, (_, i) => {
        const c = eco.types[i]?.color ?? '808080';
        return new THREE.Vector3(...[0, 2, 4].map(k => parseInt(c.slice(k, k + 2), 16) / 255));
    });
    const sunDir = new THREE.Vector3(...(man.lighting?.sunDirection ?? [-0.5, 0.6, -0.4])).normalize();

    // one quad, instanced over each ring's cells
    const N = cfg.cells;
    const ij = new Float32Array(N * N * 2);
    for (let j = 0; j < N; j++) for (let i = 0; i < N; i++) { ij[2 * (j * N + i)] = i; ij[2 * (j * N + i) + 1] = j; }
    const cellAttr = new THREE.InstancedBufferAttribute(ij, 2);
    const geo = new THREE.InstancedBufferGeometry();
    geo.setAttribute('position', new THREE.Float32BufferAttribute([-1, 0, 0, 1, 0, 0, 0, 1, 0], 3));
    geo.setAttribute('normal', new THREE.Float32BufferAttribute([0, 0, 1, 0, 0, 1, 0, 0, 1], 3));
    geo.setIndex([0, 1, 2]);
    geo.setAttribute('cellIJ', cellAttr);
    geo.instanceCount = N * N;

    // (angular: a crown is K triangles; position = corner, triangle)
    const angGeos = {};
    const angGeo = (K) => {
        if (angGeos[K]) return angGeos[K];
        const g = new THREE.InstancedBufferGeometry(), pos = [];
        for (let t = 0; t < K; t++) for (let c = 0; c < 3; c++) pos.push(c, t, 0);
        g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
        g.setAttribute('normal', new THREE.Float32BufferAttribute(pos.map((_, q) => q % 3 === 2 ? 1 : 0), 3));
        g.setAttribute('cellIJ', cellAttr);
        g.instanceCount = N * N;
        return angGeos[K] = g;
    };
    const shared = {
        pixelAt: terrain.uniforms.pixelAt, pixelPx: terrain.uniforms.pixelPx,
        topH: { value: top.height }, topL: { value: top.light }, fTrees: { value: fTrees }, fCover: { value: fCover },
        topSize: { value: top.size }, topExtent: { value: top.extent },
        fEcoSize: { value: new THREE.Vector2(...tex.size) }, fEcoMeters: { value: tex.metersPerPixel },
        fEcoHeight: { value: tex.heightMeters }, useTopTrees: { value: top.hasSurf ? 1 : 0 },
        pxPerRad: { value: 1000 }, minPx: { value: cfg.minPixels }, minTrees: { value: cfg.minTrees },
        sink: { value: cfg.sink }, fill: { value: cfg.fill }, maxAspect: { value: cfg.maxAspect }, trunkWidth: { value: cfg.trunkWidth },
        hotspot: { value: cfg.hotspot }, trunkColor: { value: new THREE.Color(cfg.trunkColor) }, sizeJitter: { value: cfg.sizeJitter }, shadeJitter: { value: cfg.shadeJitter },
        fringe: { value: new THREE.Vector2(...(cfg.fringe || [0, 1])) }, fringePx: { value: new THREE.Vector2(...cfg.fringePx) }, fringeShare: { value: cfg.fringeShare },
        viewPx: { value: new THREE.Vector2(1, 1) }, farTrees: { value: new THREE.Vector3(...cfg.farTrees) }, lowerMeters: { value: new THREE.Vector2(...cfg.lowerMeters) },
        unitMeters: { value: new THREE.Vector4(...(cfg.units?.meters ?? [0, 0, 0, 0])) }, unitShape: { value: new THREE.Vector4(cfg.units?.cover ?? 2, cfg.units?.edge ?? 1, cfg.units?.peak ?? 1, cfg.units?.drop ?? 0.3) },
        typeShape: { value: typeShape }, blockCrown: terrain.uniforms.blockCrown, canopyLook: terrain.uniforms.canopyLook, canopySeam: terrain.uniforms.canopySeam, canopyCalm: terrain.uniforms.canopyCalm, typeMate: { value: typeMate }, kindColor: { value: kindColor }, kindMix: { value: new THREE.Vector2(...cfg.kindMix) }, forceType: { value: eco.types.findIndex(t => t.name === cfg.onlyType) }, skyFloor: { value: terrain.config.skyFloor ?? 0 },
        nearCut: { value: new THREE.Vector2(...cfg.nearMeters) },
        mains: { value: cfg.mains }, subs: { value: cfg.subs }, clump: { value: cfg.clump },
        forkHeight: { value: new THREE.Vector2(...cfg.forkHeight) },
        lodPx: { value: new THREE.Vector2(...cfg.lodPx) }, leafPx: { value: new THREE.Vector2(...cfg.leafPx) }, lodMode: { value: cfg.lod === 'drop' ? 0 : 1 },
        tuftShade: { value: cfg.tuftShade }, tuftRelief: { value: cfg.tuftRelief }, underShade: { value: cfg.underShade },
        translucency: { value: cfg.translucency }, sunDir: { value: sunDir }, sunTint: { value: new THREE.Color(0xfff0da) },
    };
    const group = new THREE.Group();   // (joins the scene once its programs are compiled: below)
    const layers = { crowns: [], trees: [], shrubs: [] };   // the meshes by kind (main.js shows what the machine affords)
    const rings = [];
    const plantStats = {};
    const size = new THREE.Vector2();
    for (let k = 0; k < cfg.rings; k++) {
        const s = cfg.spacing * 2 ** k;
        const outer = 0.5 * (N - 2) * s;                         // the ring's inscribed circle (less a cell for snapping)
        const prevOuter = k === 0 ? 0 : 0.5 * (N - 2) * s / 2;
        const fade = k === 0
            ? (cfg.innerRadius > 0 ? [cfg.innerRadius, cfg.innerRadius + cfg.innerFadeMeters] : [-2, -1])
            : [prevOuter * (1 - cfg.ringFade), prevOuter];
        const ringParams = new THREE.Vector4(s, 100 + 10 * k, k === 0 ? 0 : Math.min(1, k / cfg.groundRings), cfg.growth ** k);
        const ringFade = new THREE.Vector4(fade[0], fade[1], outer * (1 - cfg.ringFade), outer);   // (the last fades out too: the skin carries on)
        const uniforms = {
            ...shared,
            ringOrigin: { value: new THREE.Vector2() }, ringParams: { value: ringParams }, ringFade: { value: ringFade },
            childRing: { value: k === 0 ? new THREE.Vector4(0, 0, 0, 0) : rings[k - 1].params },
        };
        const K = cfg.crownTriangles[Math.min(k, cfg.crownTriangles.length - 1)];
        const blocks = cfg.angular && k > 0;   // the far rings: one standing tree a cell, as a block of pixels
        const units = cfg.angular && cfg.stand && cfg.units && k === 0;   // (ring 0's single trees are stand.js's: its place is the canopy units')
        const su = units ? cfg.units.spacing : s;
        if (units) { uniforms.ringParams = { value: new THREE.Vector4(su, 150, 1, 1) }; uniforms.ringFade = { value: new THREE.Vector4(-2, -1, 1e9, 2e9) }; }
        if (cfg.angular) uniforms.triCount = { value: K };
        if (blocks) uniforms.ringParams = { value: new THREE.Vector4(ringParams.x, ringParams.y, 0, 1) };   // (single trees, their own size)
        const material = new THREE.MeshLambertMaterial(cfg.angular ? { side: THREE.DoubleSide } : { side: THREE.DoubleSide, alphaToCoverage: true });
        material.onBeforeCompile = cfg.angular ? (sh) => {
            Object.assign(sh.uniforms, uniforms);
            sh.vertexShader = sh.vertexShader
                .replace('#include <common>', '#include <common>\n' + ANG_VERT_PARS)
                .replace('#include <begin_vertex>', blocks ? BLOCK_BEGIN_VERTEX : units ? UNIT_BEGIN_VERTEX : ANG_BEGIN_VERTEX);
            if (blocks) sh.vertexShader = sh.vertexShader.replace('#include <project_vertex>', '#include <project_vertex>\ngl_Position = blockClip;');
            sh.fragmentShader = sh.fragmentShader
                .replace('#include <common>', '#include <common>\n' + ANG_FRAG_PARS + (units ? UNIT_TONE_PARS : ''))
                .replace('#include <color_fragment>', '#include <color_fragment>\n' + (blocks ? '' : ANG_PIXELS + (cfg.fringe ? ANG_FRINGE : '')) + 'diffuseColor.rgb = vKind > 0.5 ? trunkColor : vTint;' + (units ? UNIT_TONE : ''))
                .replace('#include <normal_fragment_maps>', '#include <normal_fragment_maps>\nnormal = normalize((viewMatrix * vec4(vNw, 0.0)).xyz);')
                .replace('#include <lights_fragment_end>', '#include <lights_fragment_end>\n' +
                    'reflectedLight.directDiffuse *= vLight.y * (1.0 + hotspot * pow(max(0.0, dot(vF, sunDir)), 6.0));\n' +
                    'reflectedLight.indirectDiffuse *= max(vLight.x, skyFloor);\n' +
                    'if (vKind < 0.5) reflectedLight.directDiffuse += diffuseColor.rgb * sunTint * translucency * vLight.y *\n' +
                    '    pow(max(0.0, dot(-vF, sunDir)), 4.0) * (1.0 - clamp(dot(normalize(vNw), vF), 0.0, 1.0));');
        } : (sh) => {
            Object.assign(sh.uniforms, uniforms);
            sh.vertexShader = sh.vertexShader
                .replace('#include <common>', '#include <common>\n' + CROWN_VERT_PARS)
                .replace('#include <begin_vertex>', CROWN_BEGIN_VERTEX);
            sh.fragmentShader = sh.fragmentShader
                .replace('#include <common>', '#include <common>\n' + (cfg.angular ? '#define ANGULAR\n' : '') + CROWN_FRAG_PARS)
                .replace('#include <color_fragment>', '#include <color_fragment>\n' + CROWN_COLOR)
                .replace('#include <normal_fragment_maps>', '#include <normal_fragment_maps>\nnormal = normalize(crownN);')
                // baked light where the crown stands; sun through the leaves at the edge when looking toward it
                .replace('#include <lights_fragment_end>', '#include <lights_fragment_end>\n' +
                    'reflectedLight.directDiffuse *= vLight.y * (1.0 + hotspot * pow(max(0.0, dot(vF, sunDir)), 6.0));\n' +
                    'reflectedLight.indirectDiffuse *= max(vLight.x, skyFloor);\n' +
                    'reflectedLight.directDiffuse += diffuseColor.rgb * sunTint * translucency * vLight.y *\n' +
                    '    pow(max(0.0, dot(-vF, sunDir)), 4.0) * (1.0 - clamp(dot(nWorld, vF), 0.0, 1.0));');
        };
        material.customProgramCacheKey = () => cfg.angular ? (blocks ? 'forest-crowns-blocks' : units ? 'forest-crowns-units' : 'forest-crowns-angular') : 'forest-crowns';
        const mesh = new THREE.Mesh(cfg.angular ? angGeo(blocks ? 2 : units ? 6 : K) : geo, material);
        mesh.frustumCulled = false;
        mesh.matrixAutoUpdate = false;
        mesh.onBeforeRender = (r, sc, camera) => {
            uniforms.ringOrigin.value.set(Math.floor(camera.position.x / su) - N / 2, Math.floor(camera.position.z / su) - N / 2);
            r.getDrawingBufferSize(size);
            shared.pxPerRad.value = size.y / (camera.fov * Math.PI / 180);
            shared.viewPx.value.copy(size);
        };
        group.add(mesh);
        layers.crowns.push(mesh);
        rings.push({ spacing: s, outer, params: ringParams, fade: ringFade });
    }

    // the close-up trees and shrubs: one template each, instanced over the spots near the viewer
    // far: [from, to] m: instead, one tuft per plant from where its detailed self stops (near) out to far
    const addPlants = ({ key, spacing, near, far = null, mains, subs, tuftsPerTip, forkHeight, params, fade, extra = {}, defines = {} }) => {
        const pos = [], part = [], index = [];
        // part: kind, index, corner (member: side, -1/1 first triangle, -2/2 second, 0 tip; tuft: x), corner (member: 0 base, 1 tip; tuft: y)
        const tri = (kind, k, corners) => {
            for (const [x, y] of corners) { index.push(part.length / 4); part.push(kind, k, x, y); pos.push(0, 0, 0); }
        };
        const member = (kind, k) => { tri(kind, k, [[-1, 0], [1, 0], [0, 1]]); tri(kind, k, [[-2, 0], [2, 0], [0, 1]]); };
        const r3 = Math.sqrt(3);
        if (far) {
            tri(3, 0, [[0, 2], [-r3, -1], [r3, -1]]);
            defines = { ...defines, FAR: '' };
        } else {
            member(0, 0);
            for (let k = 0; k < mains; k++) member(1, k);
            for (let k = 0; k < mains * subs; k++) member(2, k);
            for (let k = 0; k < mains * subs * tuftsPerTip; k++) tri(3, k, [[0, 2], [-r3, -1], [r3, -1]]);
        }
        const s = spacing, M = 2 * Math.ceil((far ? far[1] : near[1]) / s) + 2;
        const cij = new Float32Array(M * M * 2);
        for (let j = 0; j < M; j++) for (let i = 0; i < M; i++) { cij[2 * (j * M + i)] = i; cij[2 * (j * M + i) + 1] = j; }
        const tg = new THREE.InstancedBufferGeometry();
        tg.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
        tg.setAttribute('normal', new THREE.Float32BufferAttribute(pos.map((_, i) => i % 3 === 1 ? 1 : 0), 3));
        tg.setAttribute('part', new THREE.Float32BufferAttribute(part, 4));
        tg.setIndex(index);
        tg.setAttribute('cellIJ', new THREE.InstancedBufferAttribute(cij, 2));
        tg.instanceCount = M * M;
        const uniforms = {
            ...shared, ringOrigin: { value: new THREE.Vector2() }, ringParams: { value: params }, ringFade: { value: fade },
            nearCut: { value: new THREE.Vector2(...near) }, farCut: { value: new THREE.Vector2(...(far ?? [0, 0])) },
            limbWidth: { value: cfg.limbWidth }, tuftSize: { value: cfg.tuftSize }, clump: { value: cfg.clump },
            mains: { value: mains }, subs: { value: subs }, perTip: { value: tuftsPerTip },
            forkHeight: { value: new THREE.Vector2(...forkHeight) }, tuftStyles: { value: new THREE.Vector3(...cfg.tuftStyles) },
            ...extra,
        };
        const material = new THREE.MeshLambertMaterial({ side: THREE.DoubleSide, alphaToCoverage: true });
        material.defines = defines;
        material.onBeforeCompile = (sh) => {
            Object.assign(sh.uniforms, uniforms);
            sh.vertexShader = sh.vertexShader
                .replace('#include <common>', `#include <common>\n#define TUFT_SHRINK ${cfg.angular ? cfg.angularTuft.toFixed(3) : '1.0'}\n` + TREE_VERT_PARS)
                .replace('#include <begin_vertex>', TREE_BEGIN_VERTEX);
            sh.fragmentShader = sh.fragmentShader
                .replace('#include <common>', '#include <common>\n' + (cfg.angular ? '#define ANGULAR\n' : '') + TREE_FRAG_PARS)
                .replace('#include <color_fragment>', '#include <color_fragment>\n' + TREE_COLOR)
                .replace('#include <normal_fragment_maps>', '#include <normal_fragment_maps>\nnormal = normalize((viewMatrix * vec4(treeN, 0.0)).xyz);')
                .replace('#include <lights_fragment_end>', '#include <lights_fragment_end>\n' +
                    'reflectedLight.directDiffuse *= vLight.y * (1.0 + hotspot * pow(max(0.0, dot(vF, sunDir)), 6.0));\n' +
                    'reflectedLight.indirectDiffuse *= max(vLight.x, skyFloor);\n' +
                    'reflectedLight.directDiffuse += diffuseColor.rgb * sunTint * translucency * vLight.y *\n' +
                    '    pow(max(0.0, dot(-vF, sunDir)), 4.0) * (1.0 - clamp(dot(treeN, vF), 0.0, 1.0));');
        };
        material.customProgramCacheKey = () => 'forest-' + key + (far ? '-far' : '');
        const mesh = new THREE.Mesh(tg, material);
        mesh.frustumCulled = false;
        mesh.matrixAutoUpdate = false;
        mesh.onBeforeRender = (r, sc, camera) => {
            uniforms.ringOrigin.value.set(Math.floor(camera.position.x / s) - M / 2, Math.floor(camera.position.z / s) - M / 2);
            r.getDrawingBufferSize(size);
            shared.pxPerRad.value = size.y / (camera.fov * Math.PI / 180);
        };
        group.add(mesh);
        layers[key].push(mesh);
        plantStats[key + (far ? 'Far' : '')] = { instances: M * M, triangles: M * M * index.length / 3, vertices: M * M * index.length };
    };
    addPlants({ key: 'trees', spacing: cfg.spacing, near: cfg.nearMeters, mains: cfg.mains, subs: cfg.subs, tuftsPerTip: cfg.tuftsPerTip,
        forkHeight: cfg.forkHeight, params: rings[0].params, fade: rings[0].fade });
    if (tex.shrubs && cfg.shrubs) {
        const sc = cfg.shrubs;
        const fShrubs = load(tex.shrubs);
        const typeColor = Array.from({ length: MAX_TYPES }, (_, i) => {
            const c = eco.types[i]?.color ?? '808080';
            return new THREE.Vector3(...[0, 2, 4].map(k => parseInt(c.slice(k, k + 2), 16) / 255));
        });
        const shrubArgs = { spacing: sc.spacing, near: sc.nearMeters, mains: sc.mains, subs: sc.subs, tuftsPerTip: sc.tuftsPerTip,
            forkHeight: sc.forkHeight, params: new THREE.Vector4(sc.spacing, 900, 0, 1), fade: new THREE.Vector4(-2, -1, 1e9, 2e9),
            defines: { SHRUBS: '' },
            extra: { fShrubs: { value: fShrubs }, shrubHeight: { value: tex.shrubHeightMeters ?? 8 }, shrubWidth: { value: sc.width },
                treeShade: { value: sc.treeShade }, typeColor: { value: typeColor } } };
        addPlants({ key: 'shrubs', ...shrubArgs });
        if (sc.farMeters) addPlants({ key: 'shrubs', ...shrubArgs, far: sc.farMeters });
    }

    // the crowns' shadows on the ground
    if (cfg.shadow > 0 && terrain.addGroundShading) {
        const nr = Math.min(SHADOW_RINGS, rings.length);
        const shRing = Array.from({ length: SHADOW_RINGS }, (_, k) => k < nr ? rings[k].params : new THREE.Vector4(1, 0, 0, 1));
        const shFade = Array.from({ length: SHADOW_RINGS }, (_, k) => k < nr ? rings[k].fade : new THREE.Vector4(-2, -1, -1, 0));
        terrain.addGroundShading({
            key: 'forest-shadows',
            uniforms: { ...shared, shRing: { value: shRing }, shFade: { value: shFade }, shSun: { value: sunDir },
                shStrength: { value: cfg.shadow }, shEnd: { value: new THREE.Vector2(...cfg.shadowMeters) }, shSoft: { value: cfg.shadowSoftness } },
            pars: SHADOW_PARS,
            // the sun only: sky light still reaches the ground beside a crown
            lights: 'reflectedLight.directDiffuse *= 1.0 - crownShadow(vWorldXZ, vWorldY, cameraPosition.xz);',
        });
    }

    // level 1, nearest the viewer: the generator's trees (stand.js), where ring 0 says trees stand
    // (the near levels blend as the woods' do: stand.js reads the band from its flora settings)
    if (cfg.stand && cfg.stand !== true && cfg.stand.flora && cfg.stand.flora.woods) { cfg.stand.flora.band = cfg.band ?? WOODS_DEFAULTS.band; cfg.stand.flora.fit = cfg.fit; }
    const stand = cfg.angular && cfg.stand ? createStand({
        renderer, shared, crownCommon: CROWN_COMMON, ring: { spacing: rings[0].spacing, salt: rings[0].params.y }, sunDir,
        kinds: eco.types.map(t => t.layer === 'tree' ? t.name : null), nearMeters: cfg.standMeters, group,
        closed: cfg.units ? { cover: cfg.units.cover, meters: cfg.units.meters } : null, overrides: cfg.stand === true ? {} : cfg.stand,
    }) : null;
    // past them, where the stand's trees are the suite's (flora.js): every tree out to a few pixels (woods.js), in place of
    // the crown rings, the canopy units and the far trees as blocks
    const fl = cfg.stand && cfg.stand !== true ? cfg.stand.flora : null;
    const woods = stand && fl && fl.woods ? createWoods({
        renderer, shared, crownCommon: CROWN_COMMON, ring: { spacing: rings[0].spacing, salt: rings[0].params.y }, sunDir,
        kinds: eco.types.filter(t => t.layer === 'tree').map(t => t.name), group, px: fl.woods.px, first: fl.tris.length, lens: fl,
        lights: { ...STAND_DEFAULTS.close, ...(cfg.stand.close || {}) }, overrides: { fit: cfg.fit, ...(cfg.band != null ? { band: cfg.band, endBand: cfg.band > 0.01 ? WOODS_DEFAULTS.endBand : 0.001 } : {}), ...(fl.woods.overrides || {}) },
    }) : null;
    // the shrubs and the ground layer's plants: the same machinery, each layer from its own image
    const layerWoods = {};
    // (the shrubs and the ground's plants keep their steps at every level of the budget: cheap, and coarser they show as a lattice)
    const layerLens = fl ? { get perRadMax() { return fl.perRadMax; }, detail: 1 } : null;
    if (woods && cfg.layers) for (const [layer, lc] of Object.entries(cfg.layers)) {
        const image = layer === 'shrub' ? tex.shrubs : tex[layer];
        const names = eco.types.filter(t => t.layer === layer && F.SPECIES[t.name]).map(t => t.name);
        if (!image || !names.length || !lc) continue;
        const per = (f) => Array.from({ length: 32 }, (_, i) => f(eco.types[i]));
        layerWoods[layer] = createWoods({
            renderer, shared, crownCommon: CROWN_COMMON, ring: { spacing: lc.spacing, salt: lc.salt }, sunDir, kinds: names, group, px: lc.px, first: 0, lens: layerLens, byTop: true,
            lights: { ...STAND_DEFAULTS.close, ...(cfg.stand.close || {}) },
            overrides: { fit: cfg.fit, ...(cfg.band != null ? { band: cfg.band, endBand: cfg.band > 0.01 ? WOODS_DEFAULTS.endBand : 0.001 } : {}), cells: lc.cells, snap: lc.snap, sum: 4, exact: true, pad: lc.pad, padUp: 10, levels: lc.levels, endMeters: lc.endMeters, minPx: lc.minPx, crowd: lc.crowd },
            sheet: { ...LAYER_SHEET, uniforms: {
                layerTex: { value: load(image) }, layerHeight: { value: (layer === 'shrub' ? tex.shrubHeightMeters : tex[layer + 'HeightMeters']) ?? 8 }, treeShade: { value: cfg.shrubs ? cfg.shrubs.treeShade : 0.75 },
                typeColor: { value: per(t => new THREE.Vector3(...[0, 2, 4].map(k => parseInt((t?.color ?? '808080').slice(k, k + 2), 16) / 255))) },
                kindWarpBy: { value: new THREE.Vector2(...cfg.kindWarp) }, typeSpread: { value: per(t => t ? cfg.spread[t.name] ?? 1 : 1) },
                typeRow: { value: per(t => t ? names.indexOf(t.name) : -1) }, typeLeast: { value: per(t => t ? lc.least[t.name] ?? lc.least.default : 0) } } },
        });
    }
    // where each layer's plants end, for the ground's colour (terrain.js lodGround): the same numbers, each frame
    const lodTo = terrain.uniforms && terrain.uniforms.lodTrees ? terrain.uniforms : null;
    if (lodTo && cfg.layers) {
        lodTo.kindWarpBy.value.set(...cfg.kindWarp);
        eco.types.forEach((t, i) => { const lc = cfg.layers[t.layer]; if (lc && i < 32) { lodTo.typeLeast.value[i] = lc.least[t.name] ?? lc.least.default; lodTo.typeAcross.value[i] = cfg.spread[t.name] ?? 1; } });
        if (cfg.layers.shrub) lodTo.lodSpacing.value.x = cfg.layers.shrub.spacing;
        if (cfg.layers.ground) lodTo.lodSpacing.value.y = cfg.layers.ground.spacing;
        const lit = { ...STAND_DEFAULTS.close, ...(cfg.stand.close || {}) };
        lodTo.lodSunDir.value.copy(sunDir); lodTo.lodSunCol.value.set(lit.sun[0]).multiplyScalar(lit.sun[1]); lodTo.lodSkyCol.value.set(lit.sky[0]).multiplyScalar(lit.sky[1]); lodTo.lodGroundCol.value.set(lit.ground).multiplyScalar(lit.sky[1]);
        lodTo.lodTreeShade.value = cfg.shrubs ? cfg.shrubs.treeShade : 0.75; lodTo.lodStandShade.value = WOODS_DEFAULTS.standShade;
        lodTo.lodBands.value.set(cfg.band ?? WOODS_DEFAULTS.band, (cfg.band ?? 1) > 0.01 ? WOODS_DEFAULTS.endBand : 0.001);
        // Each kind's whole plant as one piece, for the ground's colour where its plants are no longer drawn (terrain.js
        // plantLook): the same individuals the layers draw, grown at the budget rule's last step, their numbers averaged,
        // the plant's top as 1 (a piece's middle and spread, its leaves' mean facing: level and up, its crown)
        if (typeof Worker !== 'undefined') {
            const grower = new Worker(new URL('./flora-worker.js', import.meta.url), { type: 'module' }), jobs = [], sums = new Map();
            eco.types.forEach((t, i) => { const lc = cfg.layers[t.layer]; if (lc && i < 32 && F.SPECIES[t.name]) for (let q = 0; q < WOODS_DEFAULTS.seeds; q++) jobs.push({ i, kind: t.name, seed: WOODS_DEFAULTS.firstSeed + q, crowd: lc.crowd }); });
            grower.onmessage = (e) => {
                const { i } = jobs[e.data.id], w = e.data.whole;
                if (w) {
                    const T = w.top, a = sums.get(i) || sums.set(i, { n: 0, v: new Float64Array(13) }).get(i);
                    [w.c[1] / T, 0.5 * (w.cov[0] + w.cov[2]) / (T * T), w.cov[1] / (T * T), w.area / (T * T), Math.hypot(w.facing[0], w.facing[2]), w.facing[1], w.crown[0] / T, w.crown[1] / T, w.crown[2] / T, w.crown[3] * T, ...w.color].forEach((x, k) => { a.v[k] += x; });
                    a.n++;
                    const m = Array.from(a.v, (x) => x / a.n);
                    lodTo.kindPiece.value[i].set(m[0], m[1], m[2], m[3]); lodTo.kindFace.value[i].set(m[4], m[5], 0, 1); lodTo.kindCrown.value[i].set(m[6], m[7], m[8], m[9]); lodTo.kindLeaf.value[i].set(m[10], m[11], m[12]);
                }
                if (e.data.id === jobs.length - 1) grower.terminate();
            };
            jobs.forEach((j, id) => grower.postMessage({ id, whole: true, kind: j.kind, seed: j.seed, opts: { level: 'close', crowd: j.crowd, fit: cfg.fit } }));
        }
    }
    const tellGround = () => {
        if (!lodTo) return;
        const w = woods.lod;
        lodTo.lodPerRad.value = w[3];
        lodTo.lodTrees.value.set(w[0], w[1], ...cfg.treeFill);
        // (a layer that is not drawn is in the ground's colour everywhere)
        for (const [layer, u] of [['shrub', lodTo.lodShrubs], ['ground', lodTo.lodGroundL]]) {
            const l = layerWoods[layer];
            if (l) u.value.set(l.lod[0], l.lod[1], l.lod[2], 0); else u.value.set(-2, -1, 1e9, 0);
        }
    };
    // the programs compiled in the background before the first frame that draws them (no frame waits on a compile)
    await renderer.compileAsync(group, new THREE.PerspectiveCamera(), scene);
    scene.add(group);

    return {
        update(camera) {   // (the rest happens on the GPU, per frame: onBeforeRender)
            if (stand && camera) stand.update(camera);
            if (woods && camera) { const ys = [Math.max(man.minHeight, -5), man.maxHeight]; woods.update(camera, ys); for (const w of Object.values(layerWoods)) w.update(camera, ys); tellGround(); }
        },
        stand, woods, layerWoods,
        // as if the picture were k times finer: every plant steps down its ladder k times further off, and the ground's
        // colour with them (the measure of the steps holds the view and turns this: diag/pop-sweep.mjs)
        setDetail(k) { if (fl) { fl.detail = k; if (stand.stale) stand.stale(); } },
        top, group, layers,
        // what the machine affords (main.js, budget.js): without the close-up trees the cards stand in up to the viewer;
        // the last ring shown fades out where the canopy skin takes over (terrain.js skinMeters)
        setQuality(lv) {
            // the trees' detail by the level (budget.js treeDetail, treeTop): their steps nearer, the finest level left out
            if (fl && stand) { fl.detail = lv.treeDetail ?? 1; fl.top = lv.treeTop ?? 0; stand.restep?.(); }
            shared.nearCut.value.set(...(cfg.angular ? (stand ? cfg.standMeters[cfg.standMeters.length - 1] : [0, 0]) : lv.trees ? cfg.nearMeters : [0, 0]));
            if (cfg.angular) for (const m of layers.trees) m.visible = false;   // (the triangle crowns are the trees at every range)
            if (woods) for (const m of layers.crowns) m.visible = false;   // (the woods are the trees past the stand's)
            if (layerWoods.shrub) for (const m of layers.shrubs) m.visible = false;   // (and the suite's shrubs the shrubs)
        },
        // only the close trees (flora.js) of all the forest's layers: to see and time them alone (main.js ?only=close)
        onlyClose() { for (const m of group.children) if (!m.userData.close && !m.userData.woods) m.visible = false; },
        uniforms: shared,   // for tuning from the console (e.g. __world.forest.uniforms.lodMode.value = 0)
        get stats() { return { rings: rings.length, instances: rings.length * N * N, maxTriangles: rings.length * N * N * 2, plants: plantStats }; },
    };
}
