// The baked island: the solid volume's surface (the bake decides everything
// about its shape and colour), its lakes and rivers, and what lies on it.
// The surface is drawn in levels of detail (ground.js: the baked mesh near the
// viewer, the same surface simplified further off, so a frame's triangles are
// bounded), streamed as the viewer moves; this file is its shading, the water,
// the data tiles and the questions others ask of the ground (heightAt, ...).
//
// Formats: tools/island/build-lod.py (the ground's levels: assets/island/lod),
// bake-volume.py (ISL2: the water's meshes) and build-tiles.py (the data
// tiles: what lies on the ground, loaded near the player for what grows there).
// World space: x east, z south, metres.
import * as THREE from 'three';
import { createGround } from './ground.js';
import { PIXEL_GLSL, CANOPY_TONE_GLSL, KIND_WARP_GLSL } from './forest.js';
import { PLANT_END_GLSL } from './woods.js';
import F from './flora.js';

export const TERRAIN_DEFAULTS = Object.freeze({
    baseUrl: 'assets/island/',
    maxRequests: 6,         // data-tile downloads in flight at once
    dataRadius: 1100,       // data tiles (for plants) are loaded within this many metres
    collisionRadius: 80,    // the ground within this many metres of the player is solid (collision), taken in by
    collisionBinsPerFrame: 2,   // this many 64 m squares a frame (those underfoot at once)
    // The ground's levels of detail (ground.js: GROUND_DEFAULTS; pixelError there is the one that sets a frame's triangles)
    ground: {},
    lightCanopyScales: 1,   // the light variant of the ground's shading (quality.light) keeps this many of canopyMeters' scales
                            // (the largest first dropped) and leaves out the canopy skin's crown-sized relief
    shadowLevels: 2,        // crown shadows (forest.js) are drawn on the ground's levels up to this one (each level reaches
                            // twice as far; the shadows are the costliest part of the ground's shading), when quality.shadows
    // A river's water (lakes take the sea's surface, `lakeSurface`; the sea is a plane in main.js): the bed is seen
    // through it as the sea's bed is (light down to the bed and back up to the eye, each colour fading at its own
    // rate a metre: riverAbsorb; the water's own colour scattered back as the bed fades: riverScatter), from the
    // depth the ribbon carries (riverdrape.py), and the sky reflected as the view grazes it (riverSky). Drawn by
    // one opacity, so the bed's change of colour under the water is worked out for a bed of riverBed's colour.
    // A stream carries more than the sea does: it fades faster and greener.
    riverAbsorb: [0.9, 0.3, 0.4],
    riverScatter: 0x1a5258,
    riverBed: 0x6b6450,
    riverSky: 0xbfd3e6,
    // The falls (the bake's, found on the drawn ground: riverdrape.py falls): each a ribbon of white water down its
    // path, turned to face the eye, as wide as the stream (never under fallMinPixels on screen: thinner, it fades
    // instead). Its streaks fall as water does (a streak keeps the time since it left the lip).
    fallColor: 0xe9f1f3,
    fallOpacity: 0.9,
    fallMinPixels: 1.2,
    fallSpread: 0.035,      // the water spreads as it falls: wider by this much of the metres fallen (spray)
    riverDepth: 1.5,        // the depth taken where the water's file carries none (a file from before riverdrape.py's beds)
    // Far off, the ground is drawn simplified (ground.js: a level's tolerance is at most pixelError pixels on screen) and
    // would stand over a river lying a metre or two above its bed: a river's water is drawn higher by this many times
    // the tolerance the ground may have at its distance (nothing where the baked ground is drawn; 0: off)
    riverFarLift: 1.5,
    lakeMapMeters: 30,      // grid of the lake-surface map that the ground under a lake reads its depth from
    srgbVertexColors: true, // decode the bake's sRGB vertex colours (false: the old washed-out look)
    foliagePixelMeters: [200, 1e9, 1e9],   // (2 pixels everywhere past the first distance: the 4 and 8 pixel steps are off; were 1500, 12000)
    foliagePixelMeters_: [200, 1500, 12000],
    foliagePixels: [1, 1, 1],   // the blocks' widths in pixels in the three zones past foliagePixelMeters (was 2, 4, 8: now single pixels everywhere)   // leaves (crowns, close trees, the wooded ground) drawn in blocks 2, 4, 8 pixels wide past
                            // these distances (forest.js PIXEL_GLSL); [1e9, 1e9, 1e9]: off. Address: ?leafAt=200,1500,12000, ?leaf=0
    blockFoliagePixels: 2,  // where the leaves' blocks are this wide or wider the wooded ground is its density alone: each block
                            // leaf or the ground behind, by the cover (no crowns worked out: a block is a crown wide). 99: never
    blockShade: 0.42,        // one step of tone of the canopy's blocks (sunward +1, far side -1, gaps -2)
    blockCrown: 9,          // m: a crown's width in that pattern
    anisotropy: 4,          // of the plant images (1: cheapest; set before they load)
    plantColor: 1,          // how fully the plants' colour (from the ecology) covers the ground they hide
    // Canopy in the ground's shading, at three scales (crowns, groves, stands): one
    // jittered lump per cell of that size, lit in the middle and dark at the edges;
    // each fades to its mean where a pixel is bigger than its lumps, so the next
    // scale up carries the texture further out (forest texture to the horizon).
    canopyMeters: [8, 45, 220],
    canopyShade: [0.55, 0.35, 0.25],
    canopyLook: [0.22, 0.12, 0.2, 0.12],   // the far canopy's blocks (canopyTone): lobe size in crowns, a crown's level, a lobe's level, tone step
    canopyCalm: [300, 2500, 0.3],          // ... its spread falls from the first distance (m) to the second, to this share
    canopySeam: [0.05, 0.75],              // ... the seams between crowns: width in crowns, darkness
    shadeMeters: [420, 620], // ... out to here (no shadows past the single trees)
    crownGap: 0.5,          // overall darkening of tree cover (the forest floor in shadow between crowns), times tree cover
    // The least of the ground's own light left under trees by all the shades together (crownGap and the canopy's
    // pattern: deep shade under a closed canopy is about a tenth of the open's). Without it they summed past 1
    // under dense cover and the ground's colour went below nothing: pure black pixels between the trees.
    shadeFloor: 0.1,
    // Under trees the floor is their fallen leaves and needles more than grass: the ground's colour goes
    // toward this by `litter` times tree cover^1.5 (closed stands have little grass under them)
    litterColor: 0x4b3f2b,
    litter: 0.75,
    // Baked light (surface.py; manifest.lighting): terrain shadows and sky visibility.
    sunShadow: 1,           // 1: terrain shadows take the sun away fully
    skyOcclusion: 1,        // 1: sky light is cut by what hides the sky (ravines, overhangs)
    skyFloor: 0.35,         // ... but never below this: light bounced off the walls around still reaches a gorge's floor
    // Forest from afar (past where single crowns and their shadows can be told apart): the ground under
    // tree cover darkens by the shadow a canopy that dense casts, fading in between these distances (m)
    carpetShade: 0,     // (0: no shadow darkening from afar; was 0.45)
    carpetMeters: [1800, 4000],
    // The canopy skin (from afar the forest is a surface, not crowns): past skinMeters[0] (fully from [1]) the
    // ground rises by the trees' stand height (eco-cover B) times the share of the view the canopy fills: the
    // tree cover seen at the eye's angle. Seen from above, a stand with tree cover c shows the ground through
    // its gaps; obliquely, the crowns hide the gaps behind them and it closes: discrete crowns (Li & Strahler
    // 1992): c(theta) = 1 - (1 - c)^sec(theta'), tan(theta') = skinDepth x tan(theta), theta off the ground's normal, skinDepth the crowns'
    // depth over their width (canopy-research/lit-theory.md: 40 % at nadir is ~84 % at 60 deg for b/r = 2).
    // The skin is the same mesh, raised: it follows every ridge and edge of the ground, costs no geometry,
    // and puts the trees on the skyline. Forest edges stand as walls (skinWall darkens their foot: the
    // trunks and the shade under the crowns). Its surface: lumps of crown size (skinCrown x stand height
    // wide), lit by the sun as domes, fading to their mean where a pixel is bigger than a crown.
    skinMeters: [1200, 2600],
    skinDepth: 1.4,
    skinClump: 0.6,     // clumping index (Nilson): ~0.56 conifers .. 0.66-0.72 broadleaf evergreen (MODIS; lit-theory.md)
    skinCrown: 0.4,
    skinBump: 0.9,
    skinWall: 0.45,
    skinShadow: 0,      // (was 0.25)
    skinMix: 40,        // the canopy's colour is taken from up to this many m away, per crown (kinds mix: forest.js kindMix)
    skinShadow_: 0.25,   // the canopy's colour: the tree layer's (eco-trees), less the shadowed share of a canopy seen from afar
                        // (0.25 +- 0.12 in tropical forest, VHR imagery: Asner & Warner 2003)
    // The ground under the sea (below 0 m) is seen through the water: light goes down to the bed and back
    // up to the eye, each colour fading at its own rate per metre (red first: shallow sand shows turquoise,
    // deeper water blue), and the water scatters its own colour back as the bed fades. The sea's surface
    // (main.js) is nearly clear from above and reflects the sky at grazing angles.
    seaAbsorb: [0.35, 0.09, 0.055],
    seaScatter: 0x0b4f78,
    // The shore's bands (manifest.sea.shore: wave exposure and distance to the sea): on rock, an intertidal band
    // from the water to `wetMeters` [base, + per unit of exposure] dark and stained, a paler splash zone above it to
    // `splashMeters`; on gentle ground (beaches) the same band as darker wet sand; a ragged foam line where the
    // water meets the ground. Exposure: field_wave / 0.5 (open windward coast 1, a bay ~0.2). Only within
    // `shoreReach` m of the sea.
    shore: 1,
    shoreReach: 60,
    wetMeters: [0.6, 1.8],
    splashMeters: [2.5, 6.0],
    wetTint: [0.42, 0.37, 0.31],      // multiplies the rock's colour (linear): algae, barnacles, black lichen
    wetSand: 0.72,                    // multiplies the sand's colour below the run-up
    splashColor: [0.70, 0.69, 0.64], // salt-pale, mixed in by splashShare
    splashShare: 0.3,
    foam: 0.85,
    // Contacts: where plants cover part of the ground, the cover is drawn as patches with sharp edges (a fixed
    // noise threshold against the share they hide) instead of a smooth blend across the triangle; 0: the old blend.
    // The patches fade back to the blend where they would be smaller than a pixel.
    contactSharp: 0,                 // (0: off. With the paint fields the cover itself decides where plants and soil show: coverMeters)
    contactMeters: [0.9, 3.5, 12],   // the patches' three scales (weights 0.5, 0.3, 0.2): tufts, clumps, stands
    // The paint fields per vertex (paint.py -> manifest.paint: hardness, bed, loose depth, coarse share), for the
    // palettes. paintView (or ?paint=N in the page's address) shows one as false colour, to check them:
    // 0 off, 1 hardness, 2 bed (paint.y: the position in the flow stack mod 16, /16), 3 loose depth, 4 coarse share.
    paintView: 0,
    // With the paint fields: the plants' and the soil's colour only where the ground carries cover (loose depth over
    // coverMeters [from, to]); bare rock shows the rock. contacts.py cuts the mesh at the contact, so this is a line.
    coverMeters: [0.2, 0.35],
    // The ground's colour by the plants' levels of detail (with the suite's plants drawn: main.js sets it). Without
    // it the ground carries the colour of everything that grows on it at every distance. With it the ground near
    // the viewer is what it is, soil and litter, and the plants standing on it are drawn (forest.js, woods.js); a
    // layer's colour comes into the ground as that layer's plants go, by the very numbers that step them down and
    // end them (forest.js sets lodTrees, lodShrubs, lodGroundL from woods.js each frame; LOD_GLSL). The trees'
    // colour comes as the canopy skin, which rises by the same share (in place of skinMeters).
    // (which kind's colour: read as the plants' kinds are, forest.js kindWarp and layers.*.least, which forest.js sets here)
    lodGround: false,
    // ... the shrubs' and the ground layer's colour is the plants' own, by the plants' own rule (flora.js: a kind's
    // whole plant as one piece, lit as woods.js lights it, the same lines), on the share of the ground those plants
    // hide from where the eye is (as many as stand there, each its piece's area, through the slant of the ground),
    // times the share of them that have ended (woods.js plantOn: the same lines). So what is handed over is what was drawn.
    // lodThatch: under the ground layer the soil carries that layer's dead leaves: this share of its cover, the
    // kind's colour times this (a tussock's thatch, a fern's old fronds). A placed number: the bake has no litter of the ground layer.
    lodThatch: [0.8, 0.7],
});

// How far a layer's colour is in the ground at distance d, for plants H tall: by the plants' own measure (woods.js:
// a plant's height in the picture, H x lodPerRad / d; it steps down its ladder by it, and ends under a least height
// or between two distances). lod: the distances its plants end between (each at its own), and the heights in pixels
// between which the colour comes in (forest.js layers.*.fill: from where the plants are drawn too coarsely to hide
// the ground they stand for, to where they end).
const LOD_GLSL = `
uniform float lodPerRad;
float lodIn(vec4 lod, float H, float d) {
    float tall = H * lodPerRad / max(d, 1.0);
    return clamp(max((d - lod.x) / max(lod.y - lod.x, 1.0), (lod.z - tall) / max(lod.z - lod.w, 1e-3)), 0.0, 1.0);
}
`;

// Ground colour from the ecology (see createTerrain). uint hash: irregular, never periodic.
const ECO_GLSL = `
uniform sampler2D ecoColor;
uniform sampler2D ecoCover;
uniform vec2 ecoScale;
uniform vec2 shadeMeters;
uniform float ecoOffset, ecoStrength, crownGap, shadeFloor, carpetShade, litter, contactSharp, blockShade;
uniform vec3 contactMeters;
uniform vec3 litterColor;
uniform vec2 carpetMeters;
uniform vec3 canopyMeters, canopyShade;
#ifdef LOD_GROUND
uniform sampler2D ecoShrubs, ecoGroundL;
uniform vec4 lodShrubs, lodGroundL;
uniform vec3 typeColorLin[32];
uniform float typeLeast[32], shrubHeightM, groundHeightM;
uniform vec2 kindWarpBy;
uniform vec4 kindPiece[32], kindFace[32], kindCrown[32];   // a kind's whole plant as one piece, its top 1 (forest.js): its middle's height, its spread level and upright, its leaf area; its leaves' mean facing (level, up) and whether it is known; its crown (flora.js SUN_GLSL)
uniform vec3 kindLeaf[32];
uniform float typeAcross[32], lodTreeShade, lodStandShade;
uniform vec2 lodSpacing, lodBands, lodThatch;
uniform vec3 lodSunDir, lodSunCol, lodSkyCol, lodGroundCol;
vec3 layerDirect = vec3(0.0), layerIndirect = vec3(0.0);   // the plants' own light on the share of the ground they hide (added to the ground's after its lights)
float groundCos = 1.0;                                     // the view's angle on the ground's face (cosine)
` + LOD_GLSL + KIND_WARP_GLSL + F.PIECE_GLSL + F.SUN_GLSL + PLANT_END_GLSL + `
// the share of a layer's plants H tall that have ended at distance d (each ends at its own point: four of them)
float layerGone(vec4 lod, float H, float d) {
    float tall = H * lodPerRad / max(d, 1.0), s = 0.0;
    for (int i = 0; i < 4; i++) { float h = 0.125 + 0.25 * float(i); s += plantOn(tall * (0.8 + 0.4 * h), d, h, lod.xy, lod.z, lodBands); }
    return 1.0 - 0.25 * s;
}
// A kind's plants at P as the eye sees them: -> the share of the ground they hide; their light (direct: the sun's,
// indirect: the sky's and the ground's; before the bake's shadow and sky, as the ground's own). H: their height;
// perM2: how many stand on a square metre; cover: the layer's; trees: the tree cover over them.
float plantLook(int t, vec3 P, float H, float perM2, float cover, float trees, out vec3 direct, out vec3 indirect) {
    vec4 pc = kindPiece[t], fc = kindFace[t], cr = kindCrown[t];
    direct = vec3(0.0); indirect = vec3(0.0);
    if (fc.w < 0.5) return 0.0;
    vec3 mid = vec3(0.0, pc.x, 0.0), f = normalize((cameraPosition - P) / H - mid);
    // (the piece as the eye sees it: flora.js pieceAt, for a cloud the same all round)
    float up2 = f.y * f.y, E = 12.566 * sqrt(max(pc.y * (pc.y * up2 + pc.z * (1.0 - up2)), 1e-10)), A = E * (1.0 - exp(-0.5 * pc.w / E));
    float hid = 1.0 - exp(-perM2 * A * H * H / max(groundCos, 0.05));
    float sun = crownSun(mid + f * sqrt(max(pc.y * (1.0 - up2) + pc.z * up2, 0.0)), lodSunDir, cr, vec2(0.97, lodStandShade * cr.w * cover));
    // (the plants are turned every way: four of them)
    vec2 pl = 0.25 * (pieceLight(vec3(fc.x, fc.y, 0.0), f, lodSunDir) + pieceLight(vec3(-fc.x, fc.y, 0.0), f, lodSunDir) + pieceLight(vec3(0.0, fc.y, fc.x), f, lodSunDir) + pieceLight(vec3(0.0, fc.y, -fc.x), f, lodSunDir));
    vec3 leaf = typeColorLin[t] * kindLeaf[t] * 0.31831;
    direct = leaf * lodSunCol * sun * pl.x * (1.0 - lodTreeShade * trees);
    indirect = leaf * mix(lodGroundCol, lodSkyCol, pl.y) * (1.0 - 0.5 * lodTreeShade * trees);
    return hid;
}
#endif
float groundPxMax = 0.0;
float groundPxMin = 0.0;   // ... and across its narrow way (ground seen at a low angle: a pixel is long along the view, not wide)
float groundPx = 0.0;   // metres of ground across a pixel here (set first thing: the block-snapped place has no slope of its own)
// Where the leaves are in blocks of 4 pixels or more (BLOCK_FOLIAGE; forest.js PIXEL_GLSL), a block is as wide as a
// crown or wider: the forest there is its density and height alone. One number per block of ground (blockRand, the
// same from every pixel of the block and from frame to frame: the block's place on a grid of the block's size in
// metres) in place of the crowns' lattice (27 cells looked at): a block is leaf where the number is under the cover.
float blockRand = -1.0;   // < 0: not in blocks
// The canopy's texture from afar, in the same blocks (blockTone, in steps of blockShade): crowns as a pattern of
// pixels. The ground is cells a crown wide (blockCrown m; a block's width where that is wider), each with a crown
// somewhere in it: blocks on the crown's sunward side are a step lighter, on its far side a step darker, between
// crowns two steps darker (the gaps: shade), and every crown a level of its own. A few fixed tones, no gradients.
float blockTone = 0.0;
uniform vec2 blockSun;
vec2 ecoHash2(ivec2 c);
vec3 crownNear(vec2 p);
// Foliage density by area. The cover picture (eco-cover: R plants, G trees) is kept as a pyramid: each level the
// mean of the four cells under it (its mipmaps), so a zone's density is one lookup at the level of the zone's size,
// and a quarter of the zone is the same lookup one level down at the quarter's middle: the four quarters average to
// the zone. A block of pixels asks for the density of the ground it covers, at its own size, never finer.
vec4 zoneCover(vec2 xz, float size) {
    float cell = 1.0 / (ecoScale.x * float(textureSize(ecoCover, 0).x));
    vec2 mid = (floor(xz / size) + 0.5) * size;
    return textureLod(ecoCover, (mid + ecoOffset) * ecoScale, log2(max(size / cell, 1.0)));
}
` + CANOPY_TONE_GLSL + `
vec4 blockCover = vec4(0.0);
void blockAt(vec2 xz) {
    blockRand = -1.0; blockTone = 0.0;
    if (pixelZone < 0.5) return;
    // (ground seen edge-on has no pixel size to speak of: it takes the coarsest blocks, not infinity)
    // (the ground cell a block stands for is never larger than the block on the screen: its size by the footprint's narrow way,
    // rounded down; rounded up and by the long way, cells showed as squares several blocks across)
    float m = exp2(floor(log2(clamp((groundPxMin > 0.0 ? groundPxMin : groundPx) * pixelN, 1e-3, 2048.0))));
    if (!(m > 0.0)) m = 2048.0;
    blockRand = ecoHash2(ivec2(floor(xz / m)) + ivec2(int(m))).x;
    blockCover = zoneCover(xz, m);
    // (the tone at the block's narrow size: at a low angle crowns still show across the view, as in photographs of canopy
    // from a tower or a ridge; averaged over the pixel's long footprint the canopy would go flat)
    float mt = m;
    blockTone = (canopyTone(xz, mt > 0.0 ? mt : m, 1.0 - clamp(groundPxMin / max(groundPxMax, 1e-4), 0.0, 1.0), 1.0 / gl_FragCoord.w) - 1.0) / (0.6 * blockShade);   // (low view: a pixel's footprint long and narrow)   // (canopyAt gives blockShade x this; the skin's colour x (1 + 0.6 x that) = the tone)
}
vec2 ecoHash2(ivec2 c) {
    uvec2 q = uvec2(c) * uvec2(1597334673u, 3812015801u);
    uint n = (q.x ^ q.y) * 1597334673u;
    uvec2 r = uvec2(n, n * 3812015801u);
    return vec2(r) * (1.0 / 4294967295.0);
}
float contactNoise(vec2 p) {        // value noise 0..1 on a lattice turned off the axes
    p = mat2(0.8, -0.6, 0.6, 0.8) * p;
    vec2 c = floor(p), f = p - c; f = f * f * (3.0 - 2.0 * f);
    float a = ecoHash2(ivec2(c)).x, b = ecoHash2(ivec2(c) + ivec2(1, 0)).x, d = ecoHash2(ivec2(c) + ivec2(0, 1)).x, e = ecoHash2(ivec2(c) + ivec2(1, 1)).x;
    return mix(mix(a, b, f.x), mix(d, e, f.x), f.y);
}
vec3 crownNear(vec2 p) {            // the nearest crown of the jittered lattice: xy from the point to its middle, z that distance squared
    vec2 c = floor(p), f = p - c;
    vec3 best = vec3(0.0, 0.0, 9.0);
    for (int j = -1; j <= 1; j++) for (int i = -1; i <= 1; i++) {
        vec2 o = vec2(i, j);
        vec2 q = o + 0.15 + 0.7 * ecoHash2(ivec2(c + o)) - f;
        float d = dot(q, q);
        if (d < best.z) best = vec3(q, d);
    }
    return best;
}
float crownField(vec2 p) { return smoothstep(0.05, 0.55, crownNear(p).z); }   // 0 at a crown's middle .. 1 in the gaps
float canopyValue = 0.0;           // canopy() of this pixel, worked out once (canopyAt) and used by the ground and the skin
float canopyAt(vec2 xz) {          // 0 on average; lumps at three scales (CANOPY_SCALES: fewer on the light variant)
    if (blockRand >= 0.0) return blockShade * blockTone;
    float px = groundPx, s = 0.0;
    for (int k = 0; k < CANOPY_SCALES; k++) {
        float m = canopyMeters[k];
        float fade = 1.0 - smoothstep(0.25 * m, 1.2 * m, px);
#ifdef CANOPY_FAR_ONLY
        // (with no crowns drawn over it, the pattern close up is paving: it grows in where a crown is a few pixels)
        fade *= smoothstep(0.05 * m, 0.25 * m, px);
#endif
        if (fade > 0.0) s += canopyShade[k] * fade * (crownField(xz / m + float(k) * 17.31) - 0.4);
    }
    return s;
}
float canopy(vec2 xz) { return canopyValue; }
// plants: share of the ground they hide; trees: tree cover (from the 3D surface, or the images)
vec3 ecoGround(vec3 base, vec2 xz, float plants, float trees) {
    // (multisampling shades edge pixels a little outside the triangle, where vertex values extrapolate
    // below 0: sqrt or pow of that is NaN, a black dot no fog hides: the dots along ridges from afar)
    plants = clamp(plants, 0.0, 1.0); trees = clamp(trees, 0.0, 1.0);
    if (blockRand >= 0.0) {   // a block: the density of the zone it covers (not of the point at its middle)
        float here = max(texture2D(ecoCover, (xz + ecoOffset) * ecoScale).r, 0.02);
        plants = blockCover.r * clamp(plants / here, 0.0, 1.0);
        trees = blockCover.g;
    }
    canopyValue = trees > 0.004 ? canopyAt(xz) : 0.0;
    vec3 col = texture2D(ecoColor, (xz + ecoOffset) * ecoScale).rgb;
    col = mix(col, litterColor, litter * trees * sqrt(trees));
    float far = smoothstep(carpetMeters.x, carpetMeters.y, distance(xz, cameraPosition.xz));
    // (the floor's shade under crowns ends where single trees do: past it the canopy's shapes carry the colour)
    float nearShade = 1.0 - smoothstep(shadeMeters.x, shadeMeters.y, distance(xz, cameraPosition.xz));
    float shade = max(1.0 - trees * (crownGap * nearShade + canopy(xz) + far * carpetShade * (1.0 - 0.5 * trees)), shadeFloor);
    col *= shade;
    float p = clamp(plants * ecoStrength, 0.0, 1.0);
#ifdef LOD_GROUND
    {   // (in the blocks' zone too: the layers are blended there, not one or the other per block)
        // The ground as it is under the plants that are drawn: soil (litter under trees), and over it each layer's
        // colour by the share of its plants that are no longer drawn here. The layers' shares of the ground are the
        // images' (from the top down: what the shrubs leave, the ground layer covers), brought to the vertex's own
        // plant cover; the trees' share comes as the skin (skinColor).
        float d = distance(xz, cameraPosition.xz);
        vec2 uv = (xz + ecoOffset) * ecoScale, size = vec2(textureSize(ecoShrubs, 0));
        ivec2 tp = clamp(ivec2(floor(kindWarp(xz, kindWarpBy) * ecoScale * size + 0.5)), ivec2(0), ivec2(size) - 1);
        vec4 sl = texture2D(ecoShrubs, uv), gl = texture2D(ecoGroundL, uv);
        int st = int(texelFetch(ecoShrubs, tp, 0).b * 255.0 + 0.5), gt = int(texelFetch(ecoGroundL, tp, 0).b * 255.0 + 0.5);
        float S = st < 32 ? (1.0 - trees) * sl.r : 0.0, G = gt < 32 ? (1.0 - trees) * (1.0 - sl.r) * gl.r : 0.0;
        float k = min(p / max(trees + S + G, 0.02), 2.0);
        vec3 c = mix(base, litterColor, litter * trees * sqrt(trees) * min(p / max(trees, 0.02), 1.0));
        if (gt < 32) c = mix(c, typeColorLin[gt] * lodThatch.y, clamp(G * k / max(1.0 - trees - S, 0.05), 0.0, 1.0) * lodThatch.x);
        vec3 P = vec3(xz.x, vWorldY, xz.y), dG, iG, dS, iS;
        float hG = 0.0, hS = 0.0;
        if (gt < 32) {
            float H = max(gl.g * groundHeightM, typeLeast[gt]), across = typeAcross[gt] * H;
            hG = plantLook(gt, P, H, min(gl.r / max(0.785 * across * across, 1e-4), 1.0 / (lodSpacing.y * lodSpacing.y)), gl.r, trees, dG, iG) * layerGone(lodGroundL, H, d);
        }
        if (st < 32) {
            float H = max(sl.g * shrubHeightM, typeLeast[st]), across = typeAcross[st] * H;
            hS = plantLook(st, P, H, min(sl.r / max(0.785 * across * across, 1e-4), 1.0 / (lodSpacing.x * lodSpacing.x)), sl.r, trees, dS, iS) * layerGone(lodShrubs, H, d);
        }
        // (the shrubs stand before the ground layer's plants, and both before the ground)
        layerDirect = dG * hG * (1.0 - hS) + dS * hS; layerIndirect = iG * hG * (1.0 - hS) + iS * hS;
        return c * (1.0 - hG) * (1.0 - hS) * shade;
    }
#endif
    if (blockRand >= 0.0) return mix(base, col, step(fract(blockRand * 7.31), p));   // the block is plants, or the ground behind them
#ifdef CONTACT_SHARP
    {
        // patches: the share p against a fixed two-scale noise n: covered where p > n (so the covered area
        // still averages p), with an edge a pixel or so wide; blended back to p where a patch is sub-pixel
        float px = groundPx;
        float n = 0.5 * contactNoise(xz / contactMeters.x) + 0.3 * contactNoise(xz / contactMeters.y + 31.7)
                + 0.2 * contactNoise(xz / contactMeters.z + 71.3);
        n = clamp(0.5 + (n - 0.5) * 1.7, 0.0, 1.0);
        float w = 0.04 + 0.5 * px / contactMeters.x;
        float sharp = smoothstep(n - w, n + w, p);
        p = mix(p, sharp, contactSharp * (1.0 - smoothstep(0.5 * contactMeters.x, 2.0 * contactMeters.x, px)));
    }
#endif
    return mix(base, col, p);
}
vec4 ecoCoverAt(vec2 xz) { return texture2D(ecoCover, (xz + ecoOffset) * ecoScale); }
`;

// The canopy skin's vertex (createTerrain, cfg.skin*): -> (share of the view the canopy fills, x the fade-in;
// how far the ground rises; the stand height). trees: the vertex's tree cover.
const SKIN_VERT_GLSL = `
uniform sampler2D ecoCover;
uniform vec2 ecoScale, skinMeters, coverMeters;
uniform float ecoOffset, ecoHeight, skinDepth, skinClump;
#ifdef LOD_GROUND
uniform vec4 lodTrees;
` + LOD_GLSL + `
#endif
vec3 canopySkin(vec3 p, vec3 n, float trees) {
    trees = clamp(trees, 0.0, 1.0);
#ifdef LOD_GROUND
    // (the skin is the trees that are no longer drawn: it comes in as they go, by the same numbers)
    if (trees < 0.004 || distance(p.xz, cameraPosition.xz) < 0.5 * lodTrees.x) return vec3(0.0);
    float h = textureLod(ecoCover, (p.xz + ecoOffset) * ecoScale, 0.0).b * ecoHeight;
    float on = lodIn(lodTrees, h, distance(p.xz, cameraPosition.xz));
    if (on <= 0.0) return vec3(0.0);
#else
    float on = smoothstep(skinMeters.x, skinMeters.y, distance(p.xz, cameraPosition.xz));
    if (on <= 0.0 || trees < 0.004) return vec3(0.0);
    float h = textureLod(ecoCover, (p.xz + ecoOffset) * ecoScale, 0.0).b * ecoHeight;
#endif
    vec3 r = normalize(cameraPosition - p);
    float cn = abs(dot(r, n));                                      // the view's angle off the ground's normal:
    float tanT = sqrt(max(1.0 - cn * cn, 0.0)) / max(cn, 1e-3);    // a slope facing the eye is seen through its gaps
    float secP = sqrt(1.0 + skinDepth * skinDepth * tanT * tanT);  // through crowns deeper than wide (Li-Strahler)
    // clumped crowns (groves, clusters) hide each other obliquely, so the gaps close slower than for crowns at
    // random: the path's excess weighed by the clumping index (exact from straight on)
    float c = 1.0 - pow(max(1.0 - trees, 1e-4), 1.0 + skinClump * (secP - 1.0));
    return vec3(on * c, on * c * h, h);
}
`;
// The canopy skin's surface (fragment): crown-sized domes lit by the sun, fading where a pixel outgrows them.
const SKIN_FRAG_GLSL = `
uniform float skinCrown, skinBump, skinWall, skinShadow, skinMix;
uniform sampler2D ecoTrees;
// the skin's colour where it shows (share): the tree layer's, its shaded share and the crowns' lumps
vec3 skinColor(vec3 col, vec2 xz, float share) {
    if (share <= 0.0) return col;
#ifdef LOD_GROUND
    layerDirect *= 1.0 - share; layerIndirect *= 1.0 - share;   // (the skin is before them)
#endif
    // (kinds mix, as the trees do: each crown's colour from the bake a little way off: forest.js kindMix)
    vec2 mixOff = (ecoHash2(ivec2(floor(xz / 9.0)) + ivec2(91, 17)) - 0.5) * 2.0 * skinMix;
    vec3 t = texture2D(ecoTrees, (xz + mixOff + ecoOffset) * ecoScale).rgb * (1.0 - skinShadow) * (1.0 + 0.6 * canopy(xz));
    if (blockRand >= 0.0) return fract(blockRand * 3.77) < share ? t : col;   // leaf, or what is behind it
    return mix(col, t, share);
}
vec3 skinNormal(vec3 wn, vec2 xz, float h, float share) {
    float D = max(skinCrown * h, 2.0);
    if (blockRand >= 0.0) return wn;
    float px = groundPx;
    float fade = share * (1.0 - smoothstep(0.3 * D, 1.2 * D, px));
    if (fade <= 0.0) return wn;
    // height = 1 - crownField: the domes rise to the crowns' middles. The slope of that, from the nearest crown
    // alone (one look at the lattice; it was four, for a difference across 0.6 of a crown)
    vec3 c = crownNear(xz / D);
    float u = clamp((c.z - 0.05) / 0.5, 0.0, 1.0);
    vec2 g = -2.0 * c.xy * (6.0 * u * (1.0 - u) / 0.5);
    return normalize(wn + skinBump * fade * vec3(g.x, 0.0, g.y));
}
`;

// The surface of the lake over (x, z), or far below everything where there is none (createTerrain's lake map).
// The level is the highest of the four nearest cells (one lake's surface is flat); whether (x, z) is in the
// lake is their coverage, blended between the cells' centres and cut at half: the shore runs smoothly midway
// between lake and dry cells. (Any of the four was taken as lake: where ground beside a lake lies below its
// level, an oxbow's old channel, the bed's tint spread over it in 30 m squares.)
const LAKE_GLSL = `
uniform sampler2D lakeMap;
uniform vec2 lakeSize, lakeExtent;
uniform float lakeBase;
float lakeSurfaceAt(vec2 xz) {
    vec2 p = xz / lakeExtent * lakeSize - 0.5;
    ivec2 i = ivec2(floor(p)), mx = ivec2(lakeSize) - 1;
    vec2 f = p - floor(p);
    float a = texelFetch(lakeMap, clamp(i, ivec2(0), mx), 0).r, b = texelFetch(lakeMap, clamp(i + ivec2(1, 0), ivec2(0), mx), 0).r,
          c = texelFetch(lakeMap, clamp(i + ivec2(0, 1), ivec2(0), mx), 0).r, d = texelFetch(lakeMap, clamp(i + ivec2(1, 1), ivec2(0), mx), 0).r;
    float v = max(max(a, b), max(c, d));
    float cover = mix(mix(step(1e-6, a), step(1e-6, b), f.x), mix(step(1e-6, c), step(1e-6, d), f.x), f.y);
    return v > 0.0 && cover >= 0.5 ? v + lakeBase : -1e5;
}
`;

// Whether (x, z) is sea (the bake's mask, manifest.sea: flooded from the ocean at 0 m; ground below 0 m
// behind a rim is land or a lake). Off the mask, or with none (seaMaskOn 0): sea. The mask's samples lie at
// multiples of seaMaskMeters; between them their coverage is blended and cut at a quarter, so the shore
// runs smoothly, three quarters of the way from a sea sample to a land one (past a true shore the ground
// stands above 0 m anyway; short of it, the sea would leave a dry strip below its level). (Any of the four nearest was taken as sea: where ground
// behind the shore lay below 0 m, the sea and its tint ended in 15 m steps.)
// The shore (manifest.sea.shore: R wave exposure 0..1, G metres to the sea 0..255, per shoreMeters cell):
// the intertidal band dark and stained on rock (darker wet sand on gentle ground), a pale splash zone above,
// a ragged foam line at the water. y: the height (sea level 0); up: the world normal's y.
const SHORE_GLSL = `
uniform sampler2D shoreMap;
uniform vec2 shoreSize;
uniform float shoreMeters, shoreOn, shoreReach, shoreWetSand, shoreSplashShare, shoreFoam;
uniform vec4 shoreBand;
uniform vec3 shoreWet, shoreSplash;
float shoreNoise(vec2 p) {
    p = mat2(0.8, -0.6, 0.6, 0.8) * p;
    vec2 c = floor(p), f = p - c; f = f * f * (3.0 - 2.0 * f);
    vec4 h = fract(sin(vec4(dot(c, vec2(127.1, 311.7)), dot(c + vec2(1, 0), vec2(127.1, 311.7)),
                         dot(c + vec2(0, 1), vec2(127.1, 311.7)), dot(c + vec2(1, 1), vec2(127.1, 311.7)))) * 43758.5453);
    return mix(mix(h.x, h.y, f.x), mix(h.z, h.w, f.x), f.y);
}
vec3 shoreColor(vec3 col, vec2 xz, float y, float up) {
    if (shoreOn < 0.5 || y > shoreBand.z + shoreBand.w * 1.5 + 2.0 || y < -4.0) return col;
    vec4 t = texture2D(shoreMap, (xz / shoreMeters + 0.5) / shoreSize);
    float d = t.g * 255.0;
    float near = 1.0 - smoothstep(0.5 * shoreReach, shoreReach, d);
    if (near <= 0.0) return col;
    float k = clamp(t.r / 0.5, 0.15, 1.5);
    float n1 = shoreNoise(xz / 3.0), n2 = shoreNoise(xz / 11.0 + 17.0), n3 = shoreNoise(xz / 1.3 + 5.0);
    float top1 = shoreBand.x + shoreBand.y * k + 0.8 * (n1 - 0.5) + 0.6 * (n2 - 0.5);
    float wet = (1.0 - smoothstep(top1 - 0.15, top1 + 0.15, y)) * near;
    float top2 = shoreBand.z + shoreBand.w * k + 1.5 * (n2 - 0.5);
    float splash = smoothstep(top1, top1 + 0.4, y) * (1.0 - smoothstep(top2 - 0.8, top2 + 0.8, y)) * near;
    float steep = 1.0 - smoothstep(0.55, 0.85, up);          // rock faces (1) vs beaches (0)
    col = mix(col, mix(col * shoreWetSand, col * shoreWet, steep), wet);
    col = mix(col, mix(col, shoreSplash, shoreSplashShare), splash * steep);
    float fw = 0.15 + 0.45 * k;
    float foam = (1.0 - smoothstep(0.0, fw, abs(y - 0.1 - 0.35 * (n1 - 0.5)))) * near * smoothstep(0.3, 0.7, 0.6 * n3 + 0.4 * n2);
    return mix(col, vec3(0.9, 0.92, 0.93), foam * shoreFoam);
}
`;

export const SEA_MASK_GLSL = `
uniform sampler2D seaMask;
uniform vec2 seaMaskSize;
uniform float seaMaskMeters, seaMaskOn;
bool seaAt(vec2 xz) {
    if (seaMaskOn < 0.5) return true;
    vec2 p = xz / seaMaskMeters;
    ivec2 i = ivec2(floor(p)), n = ivec2(seaMaskSize);
    if (i.x < 0 || i.y < 0 || i.x + 1 >= n.x || i.y + 1 >= n.y) return true;
    vec2 f = p - floor(p);
    float c = mix(mix(texelFetch(seaMask, i, 0).r, texelFetch(seaMask, i + ivec2(1, 0), 0).r, f.x),
                  mix(texelFetch(seaMask, i + ivec2(0, 1), 0).r, texelFetch(seaMask, i + ivec2(1, 1), 0).r, f.x), f.y);
    return c >= 0.25;
}
`;

export async function createTerrain({ scene, collision, renderer = null, lakeSurface = null, overrides = {} }) {
    const cfg = { ...TERRAIN_DEFAULTS, ...overrides };
    { const q = typeof location !== 'undefined' ? new URLSearchParams(location.search).get('paint') : null; if (q !== null) cfg.paintView = +q; }
    const man = await (await fetch(cfg.baseUrl + 'manifest.json', { cache: 'no-cache' })).json();
    const N = man.tileCells, V = N + 3, mps = man.metersPerSample;
    const hScale = (man.maxHeight - man.minHeight) / 65535;
    const soilScale = man.soilMetersPerStep;

    // Ground: vertex colours from the bake; where a vertex is bare rock
    // (attribute rockFacet, 0..1) the shading uses each triangle's own face
    // normal, so rock is flat-faced.
    // Plants from afar: where the ecology is baked, the plants seen from
    // above (eco-color / eco-cover, build-tiles.py) cover the ground in
    // proportion to how much of it they hide (not on bare rock), and tree
    // cover gets crown-sized light and shade: one jittered crown per cell of
    // `crownMeters`, lit in the middle and dark in the gaps, fading to its
    // mean where a pixel is bigger than a crown.
    const ecoTex = man.ecology?.texture;
    const ecoUniforms = {};
    const lodGround = !!(cfg.lodGround && ecoTex && ecoTex.shrubs && ecoTex.ground && man.lighting);
    if (ecoTex) {
        const loader = new THREE.TextureLoader();
        const load = (n, srgb) => {
            const t = loader.load(`${cfg.baseUrl}${n}?b=${man.build}`);
            t.colorSpace = srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace;
            t.wrapS = t.wrapT = THREE.ClampToEdgeWrapping;
            t.flipY = false;   // row 0 is the north edge (z = 0), as in the tiles
            t.anisotropy = cfg.anisotropy;
            return t;
        };
        Object.assign(ecoUniforms, {
            ecoColor: { value: load(ecoTex.color, true) },
            ecoCover: { value: load(ecoTex.cover, false) },
            ecoScale: { value: new THREE.Vector2(1 / (ecoTex.metersPerPixel * ecoTex.size[0]), 1 / (ecoTex.metersPerPixel * ecoTex.size[1])) },
            ecoOffset: { value: 0.5 * ecoTex.metersPerPixel },
            ecoStrength: { value: cfg.plantColor },
            canopyMeters: { value: new THREE.Vector3(...cfg.canopyMeters) },
            canopyShade: { value: new THREE.Vector3(...cfg.canopyShade) },
            crownGap: { value: cfg.crownGap }, shadeFloor: { value: cfg.shadeFloor }, canopyLook: { value: new THREE.Vector4(...cfg.canopyLook) }, canopySeam: { value: new THREE.Vector2(...cfg.canopySeam) }, canopyCalm: { value: new THREE.Vector3(...cfg.canopyCalm) }, shadeMeters: { value: new THREE.Vector2(...cfg.shadeMeters) }, carpetShade: { value: cfg.carpetShade },
            litter: { value: cfg.litter }, litterColor: { value: new THREE.Color(cfg.litterColor) },
            carpetMeters: { value: new THREE.Vector2(...cfg.carpetMeters) },
            contactSharp: { value: cfg.contactSharp }, contactMeters: { value: new THREE.Vector3(...cfg.contactMeters) },
            pixelAt: { value: new THREE.Vector3(...cfg.foliagePixelMeters) }, pixelPx: { value: new THREE.Vector3(...cfg.foliagePixels) }, blockShade: { value: cfg.blockShade }, blockCrown: { value: cfg.blockCrown },
            blockSun: { value: (() => { const d = man.lighting?.sunDirection ?? [-0.5, 0.6, -0.4]; return new THREE.Vector2(d[0], d[2]).normalize(); })() },
            skinMeters: { value: new THREE.Vector2(...cfg.skinMeters) }, skinDepth: { value: cfg.skinDepth }, skinClump: { value: cfg.skinClump },
            skinCrown: { value: cfg.skinCrown }, skinBump: { value: cfg.skinBump }, skinWall: { value: cfg.skinWall },
            ecoHeight: { value: ecoTex.heightMeters ?? 32 },
            ecoTrees: { value: ecoTex.trees ? load(ecoTex.trees, true) : null }, skinShadow: { value: cfg.skinShadow }, skinMix: { value: cfg.skinMix },
        });
        if (lodGround) {
            const per = (f) => Array.from({ length: 32 }, (_, i) => f(man.ecology.types[i]));
            Object.assign(ecoUniforms, {
                ecoShrubs: { value: load(ecoTex.shrubs, false) }, ecoGroundL: { value: load(ecoTex.ground, false) },
                shrubHeightM: { value: ecoTex.shrubHeightMeters ?? 8 }, groundHeightM: { value: ecoTex.groundHeightMeters ?? 8 }, kindWarpBy: { value: new THREE.Vector2(22, 16) },
                typeColorLin: { value: per(t => new THREE.Vector3(...[0, 2, 4].map(k => Math.pow(parseInt((t?.color ?? '808080').slice(k, k + 2), 16) / 255, 2.2)))) },
                typeLeast: { value: per(() => 0.25) },
                // (until forest.js says where the plants end, none has: the ground is bare of their colour)
                lodTrees: { value: new THREE.Vector4(1e9, 2e9, 0, -1) }, lodShrubs: { value: new THREE.Vector4(1e9, 2e9, 0, -1) }, lodGroundL: { value: new THREE.Vector4(1e9, 2e9, 0, -1) }, lodPerRad: { value: 1000 },
                // (forest.js sets these: the kinds' plants as it grows them, its layers' numbers, the scene's lights as woods.js has them)
                kindPiece: { value: per(() => new THREE.Vector4()) }, kindFace: { value: per(() => new THREE.Vector4()) }, kindCrown: { value: per(() => new THREE.Vector4(0.5, 0.5, 0.5, 0)) }, kindLeaf: { value: per(() => new THREE.Vector3(1, 1, 1)) },
                typeAcross: { value: per(() => 1) }, lodTreeShade: { value: 0.75 }, lodStandShade: { value: 0.6 }, lodSpacing: { value: new THREE.Vector2(1.5, 0.75) }, lodBands: { value: new THREE.Vector2(0.3, 0.08) }, lodThatch: { value: new THREE.Vector2(...cfg.lodThatch) },
                lodSunDir: { value: new THREE.Vector3(0, 1, 0) }, lodSunCol: { value: new THREE.Color() }, lodSkyCol: { value: new THREE.Color() }, lodGroundCol: { value: new THREE.Color() },
            });
        }
    }
    // The 3D surface's plants and light, per vertex (surface.py; attribute surf =
    // plants, trees, sky, sun), when baked for this ground.bin.
    const lit = man.lighting ?? null;
    Object.assign(ecoUniforms, { sunShadow: { value: cfg.sunShadow }, skyOcclusion: { value: cfg.skyOcclusion }, skyFloor: { value: cfg.skyFloor } });
    // The same plant images on the CPU, island-wide (for plants drawn far
    // from the player, where no data tiles are loaded): ecoAt(x, z).
    let ecoPixels = null;
    if (ecoTex) (async () => {
        const read = async (n) => {
            const blob = await (await fetch(`${cfg.baseUrl}${n}?b=${man.build}`)).blob();
            const bmp = await createImageBitmap(blob, { colorSpaceConversion: 'none', premultiplyAlpha: 'none' });
            const cv = new OffscreenCanvas(bmp.width, bmp.height), ctx = cv.getContext('2d');
            ctx.drawImage(bmp, 0, 0);
            return ctx.getImageData(0, 0, bmp.width, bmp.height).data;
        };
        const [color, cover] = await Promise.all([read(ecoTex.color), read(ecoTex.cover)]);
        ecoPixels = { color, cover };
    })().catch(err => console.warn('[terrain] plant images failed', err));
    // What the plants are like around (x, z), from the island-wide images (null until loaded):
    // colour seen from above (sRGB 0..1), share of the ground they hide, tree cover, stand height (m).
    function ecoAt(x, z) {
        if (!ecoPixels) return null;
        const [w, h] = ecoTex.size, m = ecoTex.metersPerPixel;
        const i = Math.round(x / m), j = Math.round(z / m);
        if (i < 0 || j < 0 || i >= w || j >= h) return null;
        const k = 4 * (j * w + i), c = ecoPixels.color, v = ecoPixels.cover;
        return { color: [c[k] / 255, c[k + 1] / 255, c[k + 2] / 255], plants: v[k] / 255, trees: v[k + 1] / 255,
            height: v[k + 2] / 255 * ecoTex.heightMeters };
    }

    // Shading other modules add to the ground (addGroundShading): {key, uniforms, pars, lights}
    const extras = [];
    // The shore's bands (manifest.sea.shore, SHORE_GLSL): wave exposure and distance to the sea per 30 m cell
    const shoreUniforms = { shoreMap: { value: null }, shoreSize: { value: new THREE.Vector2(1, 1) }, shoreMeters: { value: 30 },
        shoreOn: { value: 0 }, shoreReach: { value: cfg.shoreReach },
        shoreBand: { value: new THREE.Vector4(...cfg.wetMeters, ...cfg.splashMeters) },
        shoreWet: { value: new THREE.Vector3(...cfg.wetTint) }, shoreWetSand: { value: cfg.wetSand },
        shoreSplash: { value: new THREE.Vector3(...cfg.splashColor) }, shoreSplashShare: { value: cfg.splashShare },
        shoreFoam: { value: cfg.foam } };
    if (man.sea?.shore && cfg.shore) {
        const t = await new THREE.TextureLoader().loadAsync(`${cfg.baseUrl}${man.sea.shore.file}?b=${man.build}`);
        t.colorSpace = THREE.NoColorSpace;
        t.flipY = false;
        t.minFilter = t.magFilter = THREE.LinearFilter;
        t.generateMipmaps = false;
        shoreUniforms.shoreMap.value = t;
        shoreUniforms.shoreSize.value.set(...man.sea.shore.size);
        shoreUniforms.shoreMeters.value = man.sea.shore.metersPerPixel;
        shoreUniforms.shoreOn.value = 1;
    }
    // The lakes' surface map (filled once the meshes are in; without one, no ground is under a lake)
    const lakeUniforms = { lakeMap: { value: null }, lakeSize: { value: new THREE.Vector2(1, 1) },
        lakeExtent: { value: new THREE.Vector2(1, 1) }, lakeBase: { value: -1e5 } };
    // Where the sea is (SEA_MASK_GLSL), for the ground here and the sea's surface (main.js)
    const seaMaskUniforms = { seaMask: { value: null }, seaMaskSize: { value: new THREE.Vector2(1, 1) },
        seaMaskMeters: { value: mps }, seaMaskOn: { value: 0 } };
    if (man.sea) {
        const t = await new THREE.TextureLoader().loadAsync(`${cfg.baseUrl}${man.sea.mask}?b=${man.build}`);
        t.colorSpace = THREE.NoColorSpace;
        t.flipY = false;   // row 0 is the north edge (z = 0)
        t.minFilter = t.magFilter = THREE.NearestFilter;
        t.generateMipmaps = false;
        seaMaskUniforms.seaMask.value = t;
        seaMaskUniforms.seaMaskSize.value.set(...man.sea.size);
        seaMaskUniforms.seaMaskMeters.value = man.sea.metersPerPixel;
        seaMaskUniforms.seaMaskOn.value = 1;
    }
    // The sea floor's depth (sea-depth.png, metres), for the deep water past the meshed ground (main.js)
    const seaDepthUniforms = { seaDepth: { value: null }, seaDepthSize: { value: new THREE.Vector2(1, 1) },
        seaDepthMeters: { value: 1 }, seaDepthOn: { value: 0 } };
    if (man.sea?.depth) {
        const t = await new THREE.TextureLoader().loadAsync(`${cfg.baseUrl}${man.sea.depth.file}?b=${man.build}`);
        t.colorSpace = THREE.NoColorSpace;
        t.flipY = false;
        t.minFilter = t.magFilter = THREE.LinearFilter;
        t.generateMipmaps = false;
        seaDepthUniforms.seaDepth.value = t;
        seaDepthUniforms.seaDepthSize.value.set(...man.sea.depth.size);
        seaDepthUniforms.seaDepthMeters.value = man.sea.depth.metersPerPixel;
        seaDepthUniforms.seaDepthOn.value = 1;
    }
    // The ground's material comes in variants, so no pixel pays for what its cell cannot show: `lake` (a lake lies
    // over the cell: the bed is seen through its water) and `near` (the shading other modules add, the crowns'
    // shadows: only on the levels near the viewer, shadowLevels).
    const compileGround = (variant) => (sh) => {
        const eco = !!ecoTex, surf = !!lit, paint = !!man.paint;
        sh.uniforms.paintView = { value: cfg.paintView };
        sh.uniforms.coverMeters = { value: new THREE.Vector2(...cfg.coverMeters) };
        Object.assign(sh.uniforms, ecoUniforms);
        sh.uniforms.seaAbsorb = { value: new THREE.Vector3(...cfg.seaAbsorb) };
        sh.uniforms.seaScatter = { value: new THREE.Color(cfg.seaScatter) };
        Object.assign(sh.uniforms, lakeUniforms, seaMaskUniforms, shoreUniforms);
        if (variant.near) for (const x of extras) {
            Object.assign(sh.uniforms, x.uniforms);
            sh.fragmentShader = sh.fragmentShader
                .replace('#include <common>', '#include <common>\n' + x.pars)
                .replace('#include <lights_fragment_end>', '#include <lights_fragment_end>\n' + x.lights);
        }
        const skin = eco && surf;
        const light = variant.light;   // the light variant: what the eye misses least, left out (quality.light: no GPU to spare)
        // What a setting switches off is left out of the program, not branched round: a software renderer works
        // every branch out for every pixel, taken or not (contactSharp 0, paintView 0, and on the light variant
        // the shore's bands and the skin's walls).
        if (lodGround) sh.vertexShader = '#define LOD_GROUND\n' + sh.vertexShader;
        sh.fragmentShader = (lodGround ? '#define LOD_GROUND\n' : '') + `#define CANOPY_SCALES ${light ? cfg.lightCanopyScales : 3}\n` + `#define BLOCK_FOLIAGE ${(+cfg.blockFoliagePixels).toFixed(1)}\n` + (cfg.contactSharp > 0 ? '#define CONTACT_SHARP\n' : '') + (light ? '#define CANOPY_FAR_ONLY\\n' : '') + sh.fragmentShader;
        sh.vertexShader = sh.vertexShader
            .replace('#include <common>', '#include <common>\nattribute float rockFacet, skirt;\nvarying float vRockFacet;\nvarying vec2 vWorldXZ;\nvarying float vWorldY;\n' +
                (surf ? 'attribute vec4 surf;\nvarying vec4 vSurf;\n' : '') + (paint ? 'attribute vec4 paint;\nvarying vec4 vPaint;\n' : '') +
                (skin ? 'varying vec3 vSkin;\n' + SKIN_VERT_GLSL : ''))
            // (a cell's points are steps from its corner: the model matrix makes them metres; a skirt's lower edge stays down)
            .replace('#include <begin_vertex>', '#include <begin_vertex>\nvec3 gw = (modelMatrix * vec4(transformed, 1.0)).xyz;\nvRockFacet = rockFacet;\nvWorldXZ = gw.xz;\nvWorldY = gw.y;\n' +
                (surf ? 'vSurf = surf;\nvRockFacet *= 1.0 - surf.x;\n' : '') + (paint ? 'vPaint = paint;\n' : '') +   // plants hide the rock's faces
                (skin ? (paint ? 'vSkin = canopySkin(gw, normalize(objectNormal), surf.y * smoothstep(coverMeters.x, coverMeters.y, paint.z * 25.5));\n'
                               : 'vSkin = canopySkin(gw, normalize(objectNormal), surf.y);\n') + 'if (skirt < 0.5) transformed.y += vSkin.y / modelMatrix[1][1];\n' : ''));
        sh.fragmentShader = sh.fragmentShader
            .replace('#include <common>', '#include <common>\nvarying float vRockFacet;\nvarying vec2 vWorldXZ;\nvarying float vWorldY;\nuniform vec3 seaAbsorb, seaScatter;\n' + LAKE_GLSL + SEA_MASK_GLSL + SHORE_GLSL +
                (surf ? 'varying vec4 vSurf;\nuniform float sunShadow, skyOcclusion, skyFloor;\n' : '') + PIXEL_GLSL + 'vec2 pXZ; vec4 pSurf; vec3 pSkin;\nuniform float ecoHeight;\n' + (eco ? ECO_GLSL : '') +
                (skin ? 'varying vec3 vSkin;\n' + SKIN_FRAG_GLSL : ''))
            .replace('#include <opaque_fragment>', '#include <opaque_fragment>\n' +
                // under the sea or a lake: the bed seen through the water (seaAbsorb, seaScatter): down to
                // the bed and back up along the eye's ray, each colour fading at its own rate; the water's
                // own colour scattered back as the bed fades. In linear light, before the output encoding
                // (it ran after it, at the fog: absorption acted on encoded values, ~2.2x too strong, and the
                // scattered colour came out far darker than seaScatter, so the bed never faded to the
                // deep water's colour and the ocean floor's edge at volume.seaFloorMeters showed as a sheet)
                (variant.lake ? '{ float wd = max(max(vWorldY < 0.0 && seaAt(vWorldXZ) ? -vWorldY : 0.0, lakeSurfaceAt(vWorldXZ) - vWorldY), 0.0);\n'
                              : '{ float wd = vWorldY < 0.0 && seaAt(vWorldXZ) ? -vWorldY : 0.0;\n') +
                '  if (wd > 0.0) {\n' +
                '    vec3 r = cameraPosition - vec3(vWorldXZ.x, vWorldY, vWorldXZ.y);\n' +
                '    float up = r.y > 1e-3 ? wd * length(r) / r.y : length(r);\n' +
                '    vec3 tDown = exp(-seaAbsorb * wd), tUp = exp(-seaAbsorb * min(up, 400.0));\n' +
                '    gl_FragColor.rgb = gl_FragColor.rgb * tDown * tUp + seaScatter * (1.0 - tUp);\n' +
                '  } }\n')
            .replace('#include <normal_fragment_begin>', '#include <normal_fragment_begin>\n' +
                // the face's own normal from screen derivatives. NaN guards (a NaN pixel stays black through
                // the fog: the dark dots along ridges): on a knife-edge ridge the vertex normals of its two
                // sides point almost opposite ways, so the interpolated normal passes through zero mid-triangle;
                // there the face normal stands in. Far off, the derivatives themselves can degenerate.
                '{ vec3 fn = cross(dFdx(vViewPosition), dFdy(vViewPosition)); float fl = length(fn);\n' +
                '  vec3 face = fl > 1e-20 ? fn / fl : normalize((viewMatrix * vec4(0.0, 1.0, 0.0, 0.0)).xyz);\n' +
                '  if (!(length(vNormal) > 1e-3)) normal = face;\n' +
                '  else if (vRockFacet > 0.0) normal = normalize(mix(normal, face, vRockFacet));\n' +
                (skin && !light ? '  if (vSkin.x > 0.0) { normal = normalize(mix(normal, face, 0.6 * vSkin.x));\n' +
                        '    vec3 wn = normalize((vec4(normal, 0.0) * viewMatrix).xyz);\n' +
                        '    normal = normalize((viewMatrix * vec4(skinNormal(wn, pXZ, pSkin.z, pSkin.x), 0.0)).xyz); }\n' : '') +
                '  }');
        // the paint fields as false colour (paintView: 1 hardness, 2 bed, 3 loose depth, 4 coarse), over everything
        if (paint) sh.fragmentShader = sh.fragmentShader
            .replace('#include <common>', '#include <common>\nvarying vec4 vPaint;\nuniform float paintView;\nuniform vec2 coverMeters;\n')
            .replace('#include <emissivemap_fragment>', cfg.paintView === 0 ? '#include <emissivemap_fragment>' : '#include <emissivemap_fragment>\n' +
                'if (paintView > 0.5) { vec3 pc;\n' +
                '  if (paintView < 1.5) pc = mix(vec3(0.85, 0.25, 0.1), vec3(0.95, 0.95, 0.8), smoothstep(0.05, 0.6, vPaint.x));\n' +
                '  else if (paintView < 2.5) { float b = floor(vPaint.y * 255.0 / 254.0 * 16.0); pc = 0.35 + 0.6 * fract(sin(vec3(b * 12.9898, b * 78.233, b * 37.719)) * 43758.5453); }\n' +
                '  else if (paintView < 3.5) pc = mix(vec3(0.6, 0.6, 0.6), vec3(0.1, 0.3, 0.9), smoothstep(0.0, 0.08, vPaint.z));\n' +
                '  else pc = mix(vec3(0.6, 0.6, 0.6), vec3(0.9, 0.5, 0.1), vPaint.w);\n' +
                '  diffuseColor.rgb = pow(pc, vec3(2.2)); }');
        // the shore's bands, on the ground's colour once the normal is known (the world normal's y: rock face or beach)
        if (!light && shoreUniforms.shoreOn.value) sh.fragmentShader = sh.fragmentShader.replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>\n' +
            '{ vec3 wn = normalize((vec4(normal, 0.0) * viewMatrix).xyz); diffuseColor.rgb = shoreColor(diffuseColor.rgb, vWorldXZ, vWorldY, wn.y); }');
        // baked light: terrain shadows take the sun, what hides the sky takes the sky's light
        if (surf) sh.fragmentShader = sh.fragmentShader
            .replace('#include <lights_fragment_end>', '#include <lights_fragment_end>\n' +
                (lodGround && eco ? 'reflectedLight.directDiffuse += layerDirect; reflectedLight.indirectDiffuse += layerIndirect;\n' : '') +
                'reflectedLight.directDiffuse *= mix(1.0, vSurf.w, sunShadow);\n' +
                'reflectedLight.indirectDiffuse *= mix(1.0, max(vSurf.z, skyFloor), skyOcclusion);');
        // (each insert goes straight after the include, so the later one here runs first)
        const sk = (a) => skin ? `max(${a}, max(vSkin.x, smoothstep(0.3, 2.5, vSkin.y)))` : a;   // (a raised face is crowns: a wall is their sides)
        if (eco) sh.fragmentShader = sh.fragmentShader
            .replace('#include <color_fragment>', '#include <color_fragment>\n' + (surf
                // (the skin fills the view's share with plants; the shade between crowns stays the tree cover's)
                // (where trees stand the ground is foliage, and goes in pixels with it: pixelOffset)
                ? '{ vec2 po = vSurf.y > 0.02 ? pixelOffset() : vec2(0.0);\n  groundPx = length(fwidth(vWorldXZ));' + (lodGround ? ' { vec3 gf = cross(dFdx(vViewPosition), dFdy(vViewPosition)); groundCos = abs(dot(gf, normalize(vViewPosition))) / max(length(gf), 1e-20); }' : '') + ' groundPxMin = min(length(dFdx(vWorldXZ)), length(dFdy(vWorldXZ))); groundPxMax = max(length(dFdx(vWorldXZ)), length(dFdy(vWorldXZ)));\n  pXZ = dFdx(vWorldXZ) * po.x + dFdy(vWorldXZ) * po.y;\n' +
                  // (on ground seen nearly edge-on a pixel is hundreds of metres: the block's middle would land on another hill,
                  // or in the sea, and values carried that far run out of range (a share of 5 mixes to colours that do not
                  // exist: the cyan and black specks). The move is held to what a block spans on ground tilted 10 to 1.)
                  '  { float lim = 0.01 * pixelN / gl_FragCoord.w, l = length(pXZ); if (l > lim) { po *= lim / l; pXZ *= lim / l; } }\n  pXZ += vWorldXZ; pSurf = vSurf + dFdx(vSurf) * po.x + dFdy(vSurf) * po.y;\n' +
                  (skin ? '  pSkin = vSkin + dFdx(vSkin) * po.x + dFdy(vSkin) * po.y;\n' : '') + (skin ? '  pSkin = clamp(pSkin, vec3(0.0), vec3(1.0, ecoHeight, ecoHeight));\n' : '') + '  pSurf = clamp(pSurf, 0.0, 1.0); blockAt(pXZ); }\n' +
                  (paint ? `{ float cov = smoothstep(coverMeters.x, coverMeters.y, vPaint.z * 25.5); diffuseColor.rgb = ecoGround(diffuseColor.rgb, pXZ, ${sk('pSurf.x * cov')}, pSurf.y * cov); }`
                         : `diffuseColor.rgb = ecoGround(diffuseColor.rgb, pXZ, ${sk('pSurf.x')}, pSurf.y);`) +
                  (skin ? '\ndiffuseColor.rgb = skinColor(diffuseColor.rgb, pXZ, max(pSkin.x, smoothstep(0.3, 2.5, pSkin.y)) * step(0.001, pSkin.z));' : '') +
                  (skin && !light ? '\n{ vec3 fn = normalize(cross(dFdx(vViewPosition), dFdy(vViewPosition))); float up = abs((vec4(fn, 0.0) * viewMatrix).y);\n' +
                          '  diffuseColor.rgb *= 1.0 - skinWall * smoothstep(0.35, 0.85, 1.0 - up) * clamp(1.0 - vSkin.y / max(vSkin.z, 0.1), 0.0, 1.0) * step(0.001, vSkin.z); }' : '')
                : '{ groundPx = length(fwidth(vWorldXZ)); vec4 cv = ecoCoverAt(vWorldXZ); diffuseColor.rgb = ecoGround(diffuseColor.rgb, vWorldXZ, cv.r * (1.0 - vRockFacet), cv.g); }'));
        // the baked vertex colours are sRGB bytes (bake-volume.py); three treats vertex colours
        // as linear, which washed them out: decode them before anything is mixed in
        if (cfg.srgbVertexColors) sh.fragmentShader = sh.fragmentShader
            .replace('#include <color_fragment>', '#include <color_fragment>\ndiffuseColor.rgb = pow(max(diffuseColor.rgb, 0.0), vec3(2.2));');   // (max: see ecoGround)
    };
    const groundMaterials = new Map();
    const quality = { shadows: true, light: false };
    let nearReady = false;   // the near variants are compiled (off the frame: addGroundShading) before any cell wears them
    function groundMaterial(lake, near, light = false) {
        const id = (lake ? 1 : 0) + (near ? 2 : 0) + (light ? 4 : 0);
        let m = groundMaterials.get(id);
        if (!m) {
            m = new THREE.MeshLambertMaterial({ vertexColors: true });
            m.onBeforeCompile = compileGround({ lake, near, light });
            const key = `ground:${id}:` + (near ? extras.map(e => e.key).join(',') : '');
            m.customProgramCacheKey = () => key;
            groundMaterials.set(id, m);
        }
        return m;
    }
    const materialFor = (node) => quality.light ? groundMaterial(node.lake, false, true)
        : groundMaterial(node.lake, quality.shadows && nearReady && node.L <= cfg.shadowLevels);
    // farLift: the ground's tolerance per metre of distance (set every frame: update()), cfg.riverFarLift, the first simplified level's tolerance, the last's
    const riverFarLift = { value: new THREE.Vector4(0, cfg.riverFarLift, 1, 32) };
    const waterMaterial = new THREE.ShaderMaterial({
        transparent: true, depthWrite: false, fog: true, side: THREE.DoubleSide,
        uniforms: THREE.UniformsUtils.merge([THREE.UniformsLib.fog, {
            absorb: { value: new THREE.Vector3(...cfg.riverAbsorb) }, scatter: { value: new THREE.Color(cfg.riverScatter) },
            bedColor: { value: new THREE.Color(cfg.riverBed) }, skyColor: { value: new THREE.Color(cfg.riverSky) } }]),
        vertexShader: `
            #include <common>
            #include <fog_pars_vertex>
            #include <logdepthbuf_pars_vertex>
            uniform vec4 farLift;
            attribute float depth;
            varying vec3 vWorld;
            varying float vDepth;
            void main() {
                vec3 p = (modelMatrix * vec4(position, 1.0)).xyz;
                vDepth = depth;
                float e = distance(p, cameraPosition) * farLift.x;
                p.y += farLift.y * smoothstep(0.5 * farLift.z, farLift.z, e) * min(e, farLift.w);
                vWorld = p;
                vec4 mvPosition = viewMatrix * vec4(p, 1.0);
                gl_Position = projectionMatrix * mvPosition;
                #include <logdepthbuf_vertex>
                #include <fog_vertex>
            }`,
        fragmentShader: `
            #include <common>
            #include <fog_pars_fragment>
            #include <logdepthbuf_pars_fragment>
            uniform vec3 absorb, scatter, bedColor, skyColor;
            varying vec3 vWorld;
            varying float vDepth;
            void main() {
                #include <logdepthbuf_fragment>
                float wd = max(vDepth, 0.0);
                vec3 v = normalize(cameraPosition - vWorld);
                float up = wd / max(abs(v.y), 0.05);
                vec3 tUp = exp(-absorb * up), T = exp(-absorb * wd) * tUp;
                float clear = (T.r + T.g + T.b) / 3.0, a = 1.0 - clear;
                // what reaches the eye is bed x T + scatter x (1 - tUp); one opacity gives bed x clear, so the rest of the bed's part is added
                vec3 c = (scatter * (1.0 - tUp) + bedColor * (T - clear)) / max(a, 1e-3);
                float fr = (0.02 + 0.98 * pow(1.0 - clamp(abs(v.y), 0.0, 1.0), 5.0)) * smoothstep(0.0, 0.15, wd);
                gl_FragColor = vec4(mix(max(c, 0.0), skyColor, fr), mix(a, 1.0, fr));
                #include <colorspace_fragment>
                #include <fog_fragment>
            }`,
    });
    const fallMaterial = new THREE.ShaderMaterial({
        transparent: true, depthWrite: false, fog: true, side: THREE.DoubleSide,
        uniforms: THREE.UniformsUtils.merge([THREE.UniformsLib.fog, {
            fallColor: { value: new THREE.Color(cfg.fallColor) }, fallLook: { value: new THREE.Vector4(cfg.fallOpacity, cfg.fallMinPixels, cfg.fallSpread, 0) },
            radPerPixel: { value: 0.001 }, fallTime: { value: 0 }, farLift: { value: new THREE.Vector4(0, cfg.riverFarLift, 1, 32) } }]),
        vertexShader: `
            #include <common>
            #include <fog_pars_vertex>
            #include <logdepthbuf_pars_vertex>
            uniform vec4 farLift, fallLook;
            uniform float radPerPixel;
            attribute vec3 along3;      // the path's direction here
            attribute vec4 fall;        // side (-1, 1), the stream's width (m), metres down the path, the fall's own number
            varying vec3 vFall;         // across (-1..1), metres down the path, the fall's number
            varying float vShare;       // the share of the ribbon's width that is water (a ribbon held at fallMinPixels)
            void main() {
                vec3 p = (modelMatrix * vec4(position, 1.0)).xyz;
                vec3 toEye = cameraPosition - p;
                float dist = length(toEye);
                vec3 v = toEye / max(dist, 1e-3);
                vec3 across = cross(along3, v);
                across = length(across) > 1e-3 ? normalize(across) : vec3(1.0, 0.0, 0.0);
                float w = 0.5 * (fall.y + fallLook.z * fall.z), least = 0.5 * fallLook.y * dist * radPerPixel;
                vShare = min(w / max(least, 1e-4), 1.0);
                // toward the eye: off the rock it falls down, and past what the simplified ground may stand out by far off
                float e = dist * farLift.x;
                p += across * fall.x * max(w, least) + v * (0.6 + farLift.y * smoothstep(0.5 * farLift.z, farLift.z, e) * min(e, farLift.w));
                vFall = vec3(fall.x, fall.z, fall.w);
                vec4 mvPosition = viewMatrix * vec4(p, 1.0);
                gl_Position = projectionMatrix * mvPosition;
                #include <logdepthbuf_vertex>
                #include <fog_vertex>
            }`,
        fragmentShader: `
            #include <common>
            #include <fog_pars_fragment>
            #include <logdepthbuf_pars_fragment>
            uniform vec3 fallColor;
            uniform vec4 fallLook;
            uniform float fallTime;
            varying vec3 vFall;
            varying float vShare;
            float fh(vec2 p) { p = fract(p * vec2(0.1031, 0.1030) + 0.13); p += dot(p, p.yx + 33.33); return fract((p.x + p.y) * p.x); }
            float fn(vec2 p) { vec2 i = floor(p), f = p - i; f = f * f * (3.0 - 2.0 * f);
                return mix(mix(fh(i), fh(i + vec2(1.0, 0.0)), f.x), mix(fh(i + vec2(0.0, 1.0)), fh(i + vec2(1.0, 1.0)), f.x), f.y); }
            void main() {
                #include <logdepthbuf_fragment>
                // a streak keeps the time since it left the lip: falling s metres takes sqrt(2 s / g)
                float since = sqrt(2.0 * max(vFall.y, 0.0) / 9.8) - fallTime;
                float streak = fn(vec2(vFall.x * 2.3 + vFall.z * 7.31, since * 5.0)) * 0.65 + fn(vec2(vFall.x * 6.1 + vFall.z * 3.17, since * 11.0)) * 0.35;
                float edge = 1.0 - smoothstep(0.35, 1.0, abs(vFall.x));
                float a = fallLook.x * vShare * edge * smoothstep(0.3, 0.72, streak + 0.3 * edge) * smoothstep(0.0, 1.5, vFall.y);
                gl_FragColor = vec4(fallColor * (0.82 + 0.18 * streak), a);
                #include <colorspace_fragment>
                #include <fog_fragment>
            }`,
    });
    const group = new THREE.Group();
    scene.add(group);

    async function inflate(buf) {
        const u = new Uint8Array(buf);
        if (u[0] !== 0x1f || u[1] !== 0x8b) return buf;
        return new Response(new Blob([buf]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer();
    }

    // --- The ground (levels of detail, streamed: ground.js) and the water's meshes ---
    const lod = await (await fetch(`${cfg.baseUrl}lod/index.json?b=${man.build}`, { cache: 'no-cache' })).json();
    const ground = createGround({ baseUrl: cfg.baseUrl, index: lod, group, materialFor, renderer, overrides: cfg.ground });
    const lakeMeshes = [], waterMeshes = [];
    let fallPoints = null;
    {
        const buf = await inflate(await (await fetch(`${cfg.baseUrl}lod/${lod.water}?b=${man.build}`)).arrayBuffer());
        const dv = new DataView(buf);
        if (dv.getUint32(0, true) !== 0x324c5349) throw new Error('water.bin: not ISL2');
        const count = dv.getUint32(4, true);
        let o = 8;
        const pad = (n) => (n + 3) & ~3;
        for (let mi = 0; mi < count; mi++) {
            const kind = dv.getUint32(o, true), nv = dv.getUint32(o + 4, true), nt = dv.getUint32(o + 8, true), ib = dv.getUint32(o + 12, true);
            const org = [0, 1, 2].map(k => dv.getFloat32(o + 16 + 4 * k, true));
            const size = [0, 1, 2].map(k => dv.getFloat32(o + 28 + 4 * k, true));
            o += 40;
            const q = new Uint16Array(buf, o, nv * 3); o += pad(nv * 6);
            const pos = new Float32Array(nv * 3);
            const step = size.map(s => s / 65535);
            for (let i = 0; i < nv * 3; i++) pos[i] = org[i % 3] + q[i] * step[i % 3];
            const g = new THREE.BufferGeometry();
            g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
            const idx = ib === 2 ? new Uint16Array(buf.slice(o, o + nt * 6)) : new Uint32Array(buf.slice(o, o + nt * 12));
            o += pad(nt * 3 * ib);
            // kinds 4 and 5: the falls (riverdrape.py falls): every fall's path, point by point, then with each point its
            // width, its metres down the path and its fall's number. A ribbon of two points a path point, turned to the eye
            // by the shader.
            if (kind === 4) { fallPoints = pos; continue; }
            if (kind === 5) {
                if (!fallPoints || fallPoints.length !== nv * 3) continue;
                const P = fallPoints, num = (i) => Math.round(pos[i * 3 + 2]);
                const vp = new Float32Array(nv * 6), va = new Float32Array(nv * 6), vf = new Float32Array(nv * 8), ix = [];
                for (let i = 0; i < nv; i++) {
                    const a = i > 0 && num(i - 1) === num(i) ? i - 1 : i, b = i + 1 < nv && num(i + 1) === num(i) ? i + 1 : i;
                    let tx = P[b * 3] - P[a * 3], ty = P[b * 3 + 1] - P[a * 3 + 1], tz = P[b * 3 + 2] - P[a * 3 + 2];
                    const tl = Math.hypot(tx, ty, tz) || 1; tx /= tl; ty /= tl; tz /= tl;
                    for (let s = 0; s < 2; s++) {
                        const k = i * 2 + s;
                        vp.set([P[i * 3], P[i * 3 + 1], P[i * 3 + 2]], k * 3); va.set([tx, ty, tz], k * 3);
                        vf.set([s ? 1 : -1, pos[i * 3], pos[i * 3 + 1], num(i)], k * 4);
                    }
                    if (b !== i) ix.push(i * 2, i * 2 + 2, i * 2 + 1, i * 2 + 1, i * 2 + 2, i * 2 + 3);
                }
                const fg = new THREE.BufferGeometry();
                fg.setAttribute('position', new THREE.BufferAttribute(vp, 3)); fg.setAttribute('along3', new THREE.BufferAttribute(va, 3));
                fg.setAttribute('fall', new THREE.BufferAttribute(vf, 4)); fg.setIndex(ix);
                const fm = new THREE.Mesh(fg, fallMaterial);
                fm.frustumCulled = false; fm.matrixAutoUpdate = false; fm.renderOrder = 2; fm.userData.falls = true;
                scene.add(fm);
                continue;
            }
            // kind 3: the ground under each point of the river before it (riverdrape.py): that river's depth
            if (kind === 3) {
                const river = waterMeshes[waterMeshes.length - 1], rp = river && river.geometry.attributes.position;
                if (rp && rp.count === nv && !river.geometry.userData.bed) {
                    const d = river.geometry.attributes.depth.array;
                    for (let i = 0; i < nv; i++) d[i] = rp.array[i * 3 + 1] - pos[i * 3 + 1];
                    river.geometry.userData.bed = true;
                }
                continue;
            }
            g.setIndex(new THREE.BufferAttribute(idx, 1));
            if (kind === 2) g.setAttribute('depth', new THREE.BufferAttribute(new Float32Array(nv).fill(cfg.riverDepth), 1));
            g.computeVertexNormals();
            g.computeBoundingSphere();
            // lakes (kind 1) are drawn as the sea is, see-through over their bed; rivers (2) as ribbons
            const mesh = new THREE.Mesh(g, (kind === 1 && lakeSurface) ? lakeSurface : waterMaterial);
            if (kind === 1) lakeMeshes.push(mesh);
            mesh.matrixAutoUpdate = false;
            mesh.userData.water = true; mesh.userData.river = kind === 2;
            group.add(mesh);
            waterMeshes.push(mesh);
        }
    }
    await ground.ready;   // the coarsest level: the whole island
    // every variant of the ground's material compiled now, in the background: a change of quality mid-flight costs no frame
    if (renderer) {
        const any = group.children.find(m => !m.userData.water), probe = new THREE.Group();
        if (any) for (const light of [false, true]) for (const lake of [false, true]) probe.add(new THREE.Mesh(any.geometry, groundMaterial(lake, false, light)));
        renderer.compileAsync(probe, new THREE.PerspectiveCamera(), scene).catch(() => {});
    }
    // The lakes' surface, seen from straight above, into a map the ground reads its water depth from
    // (the sea's is just its height below 0 m). Stored as the height above the lowest ground plus 1 m,
    // so 0 is "no lake".
    if (renderer && lakeMeshes.length) {
        const ext = [man.samples[0] * mps, man.samples[1] * mps];
        const W = Math.ceil(ext[0] / cfg.lakeMapMeters), H = Math.ceil(ext[1] / cfg.lakeMapMeters);
        const target = new THREE.WebGLRenderTarget(W, H, { type: THREE.FloatType, format: THREE.RedFormat,
            minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter, depthBuffer: false, generateMipmaps: false });
        const extent = new THREE.Vector2(W * cfg.lakeMapMeters, H * cfg.lakeMapMeters);
        const base = man.minHeight - 1;
        const mat = new THREE.ShaderMaterial({
            side: THREE.DoubleSide, uniforms: { extent: { value: extent }, base: { value: base } },
            vertexShader: `uniform vec2 extent; varying float vY;
                void main() { vY = position.y; gl_Position = vec4(position.x / extent.x * 2.0 - 1.0, position.z / extent.y * 2.0 - 1.0, 0.0, 1.0); }`,
            fragmentShader: `uniform float base; varying float vY; void main() { gl_FragColor = vec4(vY - base, 0.0, 0.0, 1.0); }`,
        });
        const sc = new THREE.Scene(), cam = new THREE.Camera();
        for (const m of lakeMeshes) { const p = new THREE.Mesh(m.geometry, mat); p.frustumCulled = false; sc.add(p); }
        const prevTarget = renderer.getRenderTarget(), prevColor = renderer.getClearColor(new THREE.Color()), prevAlpha = renderer.getClearAlpha();
        renderer.setClearColor(0x000000, 0);
        renderer.setRenderTarget(target);
        renderer.clear();
        renderer.render(sc, cam);
        renderer.setRenderTarget(prevTarget);
        renderer.setClearColor(prevColor, prevAlpha);
        mat.dispose();
        // (the values set in place: the ground's far and light variants are compiled before this map is drawn and hold these
        // very objects. New objects here left them with no map: past the near levels, and at the light quality, a lake's bed
        // was drawn dry)
        lakeUniforms.lakeMap.value = target.texture; lakeUniforms.lakeSize.value.set(W, H);
        lakeUniforms.lakeExtent.value.copy(extent); lakeUniforms.lakeBase.value = base;
    }
    // The highest ground under (x, z) (the top of any overhang), or null: from the finest level loaded there
    // (the baked mesh near the viewer; further off a simplified level, within its tolerance).
    function heightAt(x, z) {
        const s = ground.topAt(x, z);
        return s ? s.y : null;
    }
    // The top surface at (x, z) with its baked plants and light (null if none):
    // {y, plants, trees, sky, sun} (0..1; without baked light: plants/trees null, sky/sun 1).
    function surfaceAt(x, z) {
        const s = ground.topAt(x, z);
        if (!s) return null;
        if (!lit) return { y: s.y, plants: null, trees: null, sky: 1, sun: 1 };
        const v = s.node.raw.surf, w = [s.u, s.v, 1 - s.u - s.v], k = [s.a, s.b, s.e];
        const get = (c) => (w[0] * v[k[0] * 4 + c] + w[1] * v[k[1] * 4 + c] + w[2] * v[k[2] * 4 + c]) / 255;
        return { y: s.y, plants: get(0), trees: get(1), sky: get(2), sun: get(3) };
    }

    // --- Rivers (for "how far is open water", for plants) ---
    const rivers = (await (await fetch(`${cfg.baseUrl}rivers.json?b=${man.build}`)).json()).map(pts => {
        const n = pts.length, r = { n, x: new Float32Array(n), z: new Float32Array(n), h: new Float32Array(n) };
        pts.forEach(([x, z, , h], i) => { r.x[i] = x; r.z[i] = z; r.h[i] = h; });
        return r;
    });
    const RB = 100, riverBuckets = new Map();
    rivers.forEach((r, ri) => {
        for (let i = 0; i < r.n - 1; i++) {
            const pad = Math.max(r.h[i], r.h[i + 1]);
            const x0 = Math.floor((Math.min(r.x[i], r.x[i + 1]) - pad) / RB), x1 = Math.floor((Math.max(r.x[i], r.x[i + 1]) + pad) / RB);
            const z0 = Math.floor((Math.min(r.z[i], r.z[i + 1]) - pad) / RB), z1 = Math.floor((Math.max(r.z[i], r.z[i + 1]) + pad) / RB);
            for (let bz = z0; bz <= z1; bz++) for (let bx = x0; bx <= x1; bx++) {
                const key = bx + ',' + bz;
                if (!riverBuckets.has(key)) riverBuckets.set(key, []);
                riverBuckets.get(key).push(ri, i);
            }
        }
    });
    function riverEdgeDistance(x, z) {
        const list = riverBuckets.get(Math.floor(x / RB) + ',' + Math.floor(z / RB));
        let best = Infinity;
        if (!list) return best;
        for (let k = 0; k < list.length; k += 2) {
            const r = rivers[list[k]], i = list[k + 1];
            const ax = r.x[i], az = r.z[i], dx = r.x[i + 1] - ax, dz = r.z[i + 1] - az;
            const t = Math.max(0, Math.min(1, ((x - ax) * dx + (z - az) * dz) / (dx * dx + dz * dz || 1)));
            const d = Math.hypot(x - ax - dx * t, z - az - dz * t) - (r.h[i] + (r.h[i + 1] - r.h[i]) * t);
            if (d < best) best = d;
        }
        return best;
    }

    // --- Data tiles, near the player ---
    // The uint8 blocks of a tile, named in order by the manifest (build-tiles.py).
    const channels = man.channels ?? ['biomeA', 'biomeB', 'biomeC', 'weightB', 'weightC', 'moisture', 'soil'];
    const eco = man.ecology;   // plant types and layers, or null when the ecology isn't baked
    const exists = new Set(man.tiles);
    const span = N * mps;
    const tiles = new Map(); // "tx_ty" -> {state, data}
    let inFlight = 0;
    function load(key) {
        const t = { state: 'loading', data: null };
        tiles.set(key, t);
        inFlight++;
        fetch(`${cfg.baseUrl}tiles/${key}.bin.gz?b=${man.build}`)
            .then(r => { if (!r.ok) throw new Error(r.status); return r.arrayBuffer(); })
            .then(inflate)
            .then(buf => {
                const VV = V * V;
                t.data = { h: new Uint16Array(buf.slice(0, VV * 2)), w: new Uint16Array(buf.slice(VV * 2, VV * 4)) };
                channels.forEach((name, k) => { t.data[name] = new Uint8Array(buf, VV * (4 + k), VV); });
                t.state = 'ready';
            })
            .catch(err => { console.warn('[terrain] tile failed', key, err); tiles.delete(key); })
            .finally(() => { inFlight--; });
    }
    function loadNear(x, z) {
        const R = cfg.dataRadius, want = [];
        for (let ty = Math.floor((z - R) / span); ty <= Math.floor((z + R) / span); ty++)
            for (let tx = Math.floor((x - R) / span); tx <= Math.floor((x + R) / span); tx++) {
                const key = `${tx}_${ty}`;
                if (!exists.has(key) || tiles.has(key)) continue;
                const d = Math.hypot(Math.max(tx * span - x, 0, x - (tx + 1) * span), Math.max(ty * span - z, 0, z - (ty + 1) * span));
                if (d <= R) want.push([d, key]);
            }
        want.sort((a, b) => a[0] - b[0]);
        for (const [, key] of want) { if (inFlight >= cfg.maxRequests) break; load(key); }
        for (const [key, t] of tiles) {
            if (t.state !== 'ready') continue;
            const [tx, ty] = key.split('_').map(Number);
            const d = Math.hypot(Math.max(tx * span - x, 0, x - (tx + 1) * span), Math.max(ty * span - z, 0, z - (ty + 1) * span));
            if (d > R + span) tiles.delete(key);
        }
    }

    // What lies on the ground at (x, z), from a loaded data tile (null if
    // none is loaded there): the ground's height (the mesh's), moisture,
    // the three biomes with their weights, the distance to open water
    // (0 = under a lake; rivers by their edge), the soil depth (none
    // where the volume's rock stands above the soil) and, when the ecology
    // is baked, its plant layers: plants[layer] = {type (index into
    // manifest.ecology.types, -1 none), cover 0..1, height m}.
    function groundAt(x, z) {
        const t = tiles.get(`${Math.floor(x / span)}_${Math.floor(z / span)}`);
        if (!t || !t.data) return null;
        const height = heightAt(x, z);
        if (height === null) return null;
        const d = t.data, u = x / mps - Math.floor(x / span) * N, v = z / mps - Math.floor(z / span) * N;
        const i = Math.min(N - 1, Math.floor(u)), j = Math.min(N - 1, Math.floor(v)), tu = u - i, tv = v - j;
        const k = (j + 1) * V + (i + 1);
        const bil = (a) => (a[k] * (1 - tu) + a[k + 1] * tu) * (1 - tv) + (a[k + V] * (1 - tu) + a[k + V + 1] * tu) * tv;
        const kn = (j + Math.round(tv) + 1) * V + (i + Math.round(tu) + 1);
        const soilSurface = man.minHeight + bil(d.h) * hScale;
        const lake = d.w[kn] && man.minHeight + d.w[kn] * hScale > height;
        let plants = null;
        if (eco) {
            plants = {};
            for (const L of eco.layers) {
                const ty = d[L + 'Type'][kn];
                plants[L] = { type: ty === 255 ? -1 : ty, cover: bil(d[L + 'Cover']) / 255, height: bil(d[L + 'Height']) * eco.heightMetersPerStep };
            }
        }
        return {
            plants,
            onRock: height > soilSurface + 0.5,   // the volume's rock stands above the soil here
            height,
            water: lake ? 0 : Math.max(0, riverEdgeDistance(x, z)),
            moisture: bil(d.moisture) / 255,
            soil: height > soilSurface + 0.5 ? 0 : bil(d.soil) * soilScale,
            biomes: [d.biomeA[kn], d.biomeB[kn], d.biomeC[kn]],
            weights: [1 - (d.weightB[kn] + d.weightC[kn]) / 255, d.weightB[kn] / 255, d.weightC[kn] / 255],
        };
    }

    // --- Collision: the baked ground near the player, a 64 m square at a time ---
    const collOwners = new Set(), near = [];
    function updateCollision(x, z) {
        ground.binsNear(x, z, cfg.collisionRadius + 40, near);
        near.sort((a, b) => a.d - b.d);
        const keep = new Set();
        let added = 0;
        for (const b of near) {
            keep.add(b.key);
            if (collOwners.has(b.key) || b.d > cfg.collisionRadius) continue;
            if (added >= cfg.collisionBinsPerFrame && b.d > 8) continue;   // (what is underfoot never waits)
            const f = new Float32Array(b.count * 9);
            b.fill(f);
            collision.addTriangles(f, b.key);
            collOwners.add(b.key);
            added++;
        }
        for (const k of collOwners) if (!keep.has(k)) { collision.removeOwner(k); collOwners.delete(k); }
    }
    // The ground around (x, z) is there to stand on (the baked level is loaded and solid): until then a walker waits.
    const solidAt = (x, z) => ground.solidAt(x - 8, z - 8) && ground.solidAt(x + 8, z - 8) && ground.solidAt(x - 8, z + 8) && ground.solidAt(x + 8, z + 8);

    // camera: the viewer (its place and field of view set the ground's levels); without one, the player's eye
    const eye = new THREE.Vector3(), bufferSize = new THREE.Vector2();
    let clock = 0;
    function update(x, y, z, dt = 0, camera = null) {
        clock += dt;
        loadNear(x, z);
        if (camera) eye.copy(camera.position); else eye.set(x, y + 1.7, z);
        const h = renderer ? renderer.getDrawingBufferSize(bufferSize).y : 1080;
        const radPerPixel = (camera ? camera.fov : 70) * Math.PI / 180 / h;
        ground.update(eye, radPerPixel, clock);
        fallMaterial.uniforms.farLift.value.copy(riverFarLift.value); fallMaterial.uniforms.radPerPixel.value = radPerPixel; fallMaterial.uniforms.fallTime.value = clock;
        riverFarLift.value.set(ground.config.pixelError * ground.stats.strain * radPerPixel, cfg.riverFarLift, ground.levels[1]?.tol ?? 1, ground.levels[ground.levels.length - 1].tol);
        updateCollision(x, z);
    }

    // Resolves once the baked ground and what lies on it have loaded under (x, z).
    async function prime(x, z) {
        await ground.prime(x, z);
        await new Promise(resolve => {
            const step = () => { update(x, heightAt(x, z) ?? 0, z); if (groundAt(x, z)) resolve(); else setTimeout(step, 30); };
            step();
        });
    }

    return {
        manifest: man, config: cfg, update, prime, heightAt, surfaceAt, groundAt, ecoAt, solidAt,
        ground,                     // the levels of detail (ground.js): stats, settings
        meshes: group.children,     // what is loaded now (userData.water: lakes and rivers)
        // the whole island as meshes of one level (lod.json topLevel) and the water: for forest.js's top view
        async topMeshes() { return [...await ground.whole(lod.topLevel), ...waterMeshes]; },
        quality,                    // {shadows}: what the ground's shading may spend (main.js sets it to the machine)
        uniforms: ecoUniforms,      // the ground's plant and skin uniforms, for tuning from the console (e.g. skinMeters)
        seaMask: seaMaskUniforms,   // uniforms for SEA_MASK_GLSL (the sea's surface draws only where seaAt())
        seaDepth: seaDepthUniforms, // the sea floor's depth past the meshed ground (main.js: the deep water)
        // add shading to the ground near the viewer (the levels up to shadowLevels): {key, uniforms, pars (fragment
        // declarations), lights (code after the lights, with reflectedLight, vWorldXZ and vWorldY in scope)};
        // e.g. forest.js's crown shadows
        // The variants are compiled before use, without holding a frame (the browser compiles in the background).
        async addGroundShading(x) {
            extras.push(x);
            nearReady = false;
            groundMaterials.delete(2); groundMaterials.delete(3);
            const any = group.children.find(m => !m.userData.water);
            if (renderer && any) {
                const probe = new THREE.Group();
                for (const lake of [false, true]) probe.add(new THREE.Mesh(any.geometry, groundMaterial(lake, true)));
                await renderer.compileAsync(probe, new THREE.PerspectiveCamera(), scene);
            }
            nearReady = true;
        },
        get settled() { return ground.settled && inFlight === 0; },
        get ecoReady() { return !!ecoPixels; },
        get stats() { return { ...ground.stats, bakedTriangles: lod.levels[0].triangles, dataTiles: tiles.size, collision: collOwners.size, inFlight }; },
    };
}
