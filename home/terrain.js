// The baked island, drawn as it was baked: one set of meshes (the solid
// volume's surface, simplified in the bake so every triangle counts, plus
// lakes and rivers), loaded once. No levels of detail, no streaming of the
// ground: the bake decides everything about its shape and colour.
//
// Format: see tools/island/bake-volume.py (ground.bin) and build-tiles.py
// (the data tiles: what lies on the ground, loaded near the player for
// what grows there).
// World space: x east, z south, metres.
import * as THREE from 'three';

export const TERRAIN_DEFAULTS = Object.freeze({
    baseUrl: 'assets/island/',
    maxRequests: 6,         // data-tile downloads in flight at once
    dataRadius: 1100,       // data tiles (for plants) are loaded within this many metres
    collisionRadius: 80,    // ground meshes within this many metres of the player get collision
    waterColor: 0x3a86c8,   // rivers (lakes take the sea's surface, `lakeSurface`; the sea is a plane in main.js)
    waterOpacity: 0.85,
    weldNormals: true,      // one normal per point shared by ground pieces (summed over all of them): no light step along their edges
    lakeMapMeters: 30,      // grid of the lake-surface map that the ground under a lake reads its depth from
    heightCell: 16,         // grid (m) for finding the ground under a point
    srgbVertexColors: true, // decode the bake's sRGB vertex colours (false: the old washed-out look)
    plantColor: 1,          // how fully the plants' colour (from the ecology) covers the ground they hide
    // Canopy in the ground's shading, at three scales (crowns, groves, stands): one
    // jittered lump per cell of that size, lit in the middle and dark at the edges;
    // each fades to its mean where a pixel is bigger than its lumps, so the next
    // scale up carries the texture further out (forest texture to the horizon).
    canopyMeters: [8, 45, 220],
    canopyShade: [0.55, 0.35, 0.25],
    crownGap: 0.5,          // overall darkening of tree cover (the forest floor in shadow between crowns), times tree cover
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
    carpetShade: 0.45,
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
    skinShadow: 0.25,   // the canopy's colour: the tree layer's (eco-trees), less the shadowed share of a canopy seen from afar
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
});

// Ground colour from the ecology (see createTerrain). uint hash: irregular, never periodic.
const ECO_GLSL = `
uniform sampler2D ecoColor;
uniform sampler2D ecoCover;
uniform vec2 ecoScale;
uniform float ecoOffset, ecoStrength, crownGap, carpetShade, litter, contactSharp;
uniform vec3 contactMeters;
uniform vec3 litterColor;
uniform vec2 carpetMeters;
uniform vec3 canopyMeters, canopyShade;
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
float crownField(vec2 p) {          // 0 at a crown's middle .. 1 in the gaps
    vec2 c = floor(p), f = p - c;
    float d = 9.0;
    for (int j = -1; j <= 1; j++) for (int i = -1; i <= 1; i++) {
        vec2 o = vec2(i, j);
        vec2 q = o + 0.15 + 0.7 * ecoHash2(ivec2(c + o)) - f;
        d = min(d, dot(q, q));
    }
    return smoothstep(0.05, 0.55, d);
}
float canopy(vec2 xz) {            // 0 on average; lumps at three scales
    float px = length(fwidth(xz)), s = 0.0;
    for (int k = 0; k < 3; k++) {
        float m = canopyMeters[k];
        float fade = 1.0 - smoothstep(0.25 * m, 1.2 * m, px);
        if (fade > 0.0) s += canopyShade[k] * fade * (crownField(xz / m + float(k) * 17.31) - 0.4);
    }
    return s;
}
// plants: share of the ground they hide; trees: tree cover (from the 3D surface, or the images)
vec3 ecoGround(vec3 base, vec2 xz, float plants, float trees) {
    // (multisampling shades edge pixels a little outside the triangle, where vertex values extrapolate
    // below 0: sqrt or pow of that is NaN, a black dot no fog hides: the dots along ridges from afar)
    plants = clamp(plants, 0.0, 1.0); trees = clamp(trees, 0.0, 1.0);
    vec3 col = texture2D(ecoColor, (xz + ecoOffset) * ecoScale).rgb;
    col = mix(col, litterColor, litter * trees * sqrt(trees));
    float far = smoothstep(carpetMeters.x, carpetMeters.y, distance(xz, cameraPosition.xz));
    col *= 1.0 - trees * (crownGap + canopy(xz) + far * carpetShade * (1.0 - 0.5 * trees));
    float p = clamp(plants * ecoStrength, 0.0, 1.0);
    if (contactSharp > 0.0) {
        // patches: the share p against a fixed two-scale noise n: covered where p > n (so the covered area
        // still averages p), with an edge a pixel or so wide; blended back to p where a patch is sub-pixel
        float px = length(fwidth(xz));
        float n = 0.5 * contactNoise(xz / contactMeters.x) + 0.3 * contactNoise(xz / contactMeters.y + 31.7)
                + 0.2 * contactNoise(xz / contactMeters.z + 71.3);
        n = clamp(0.5 + (n - 0.5) * 1.7, 0.0, 1.0);
        float w = 0.04 + 0.5 * px / contactMeters.x;
        float sharp = smoothstep(n - w, n + w, p);
        p = mix(p, sharp, contactSharp * (1.0 - smoothstep(0.5 * contactMeters.x, 2.0 * contactMeters.x, px)));
    }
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
vec3 canopySkin(vec3 p, vec3 n, float trees) {
    float on = smoothstep(skinMeters.x, skinMeters.y, distance(p.xz, cameraPosition.xz));
    trees = clamp(trees, 0.0, 1.0);
    if (on <= 0.0 || trees < 0.004) return vec3(0.0);
    float h = textureLod(ecoCover, (p.xz + ecoOffset) * ecoScale, 0.0).b * ecoHeight;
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
uniform float skinCrown, skinBump, skinWall, skinShadow;
uniform sampler2D ecoTrees;
// the skin's colour where it shows (share): the tree layer's, its shaded share and the crowns' lumps
vec3 skinColor(vec3 col, vec2 xz, float share) {
    if (share <= 0.0) return col;
    vec3 t = texture2D(ecoTrees, (xz + ecoOffset) * ecoScale).rgb * (1.0 - skinShadow) * (1.0 + 0.6 * canopy(xz));
    return mix(col, t, share);
}
vec3 skinNormal(vec3 wn, vec2 xz, float h, float share) {
    float D = max(skinCrown * h, 2.0);
    float px = length(fwidth(xz));
    float fade = share * (1.0 - smoothstep(0.3 * D, 1.2 * D, px));
    if (fade <= 0.0) return wn;
    float e = 0.3 * D;
    vec2 q = xz / D;
    float gx = crownField(q + vec2(0.3, 0.0)) - crownField(q - vec2(0.3, 0.0));
    float gz = crownField(q + vec2(0.0, 0.3)) - crownField(q - vec2(0.0, 0.3));
    // height = 1 - crownField: the domes rise to the crowns' middles
    return normalize(wn + skinBump * fade * vec3(gx, 0.0, gz) / 0.6);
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

// Ground pieces meet along shared points (bit for bit the same position), but
// each piece's normals were computed from its own triangles only, so along
// every edge between pieces the light stepped (the ground lab: a seen step at
// 16% of shared points). Here each point's normal is the area-weighted sum of
// the faces around it in every piece that holds it. Points are matched by a
// hash of their three float bit patterns (open addressing, typed arrays only).
export function weldNormals(geos) {
    let total = 0;
    for (const g of geos) total += g.attributes.position.count;
    let cap = 1;
    while (cap < total * 2) cap <<= 1;
    const table = new Int32Array(cap).fill(-1);       // slot -> global id of the first point seen there
    const P = new Uint32Array(total * 3);               // every point's bits (to compare on a hit)
    const acc = new Float32Array(total * 3);            // summed face normals, at each point's first copy
    const rep = new Int32Array(total);
    let base = 0;
    for (const g of geos) {
        const pos = g.attributes.position.array, n = g.attributes.position.count;
        const bits = new Uint32Array(pos.buffer, pos.byteOffset, n * 3);
        P.set(bits, base * 3);
        for (let v = 0; v < n; v++) {
            const a = bits[3 * v], b = bits[3 * v + 1], c = bits[3 * v + 2];
            let h = (Math.imul(a, 0x9E3779B1) ^ Math.imul(b, 0x85EBCA77) ^ Math.imul(c, 0xC2B2AE3D)) >>> 0;
            h = (h ^ (h >>> 15)) & (cap - 1);
            for (;;) {
                const t = table[h];
                if (t < 0) { table[h] = base + v; rep[base + v] = base + v; break; }
                if (P[3 * t] === a && P[3 * t + 1] === b && P[3 * t + 2] === c) { rep[base + v] = t; break; }
                h = (h + 1) & (cap - 1);
            }
        }
        const idx = g.index.array;
        for (let i = 0; i < idx.length; i += 3) {
            const i0 = idx[i] * 3, i1 = idx[i + 1] * 3, i2 = idx[i + 2] * 3;
            const ux = pos[i1] - pos[i0], uy = pos[i1 + 1] - pos[i0 + 1], uz = pos[i1 + 2] - pos[i0 + 2];
            const vx = pos[i2] - pos[i0], vy = pos[i2 + 1] - pos[i0 + 1], vz = pos[i2 + 2] - pos[i0 + 2];
            const nx = uy * vz - uz * vy, ny = uz * vx - ux * vz, nz = ux * vy - uy * vx;   // (twice the area, as computeVertexNormals weights)
            let r = rep[base + idx[i]] * 3;
            acc[r] += nx; acc[r + 1] += ny; acc[r + 2] += nz;
            r = rep[base + idx[i + 1]] * 3;
            acc[r] += nx; acc[r + 1] += ny; acc[r + 2] += nz;
            r = rep[base + idx[i + 2]] * 3;
            acc[r] += nx; acc[r + 1] += ny; acc[r + 2] += nz;
        }
        base += n;
    }
    base = 0;
    for (const g of geos) {
        const nrm = g.attributes.normal.array, n = g.attributes.position.count;
        for (let v = 0; v < n; v++) {
            const r = rep[base + v] * 3;
            const x = acc[r], y = acc[r + 1], z = acc[r + 2], l = Math.hypot(x, y, z);
            if (l > 0) { nrm[3 * v] = x / l; nrm[3 * v + 1] = y / l; nrm[3 * v + 2] = z / l; }
        }
        g.attributes.normal.needsUpdate = true;
        base += n;
    }
}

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
    const material = new THREE.MeshLambertMaterial({ vertexColors: true });
    const ecoUniforms = {};
    if (ecoTex) {
        const loader = new THREE.TextureLoader();
        const load = (n, srgb) => {
            const t = loader.load(`${cfg.baseUrl}${n}?b=${man.build}`);
            t.colorSpace = srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace;
            t.wrapS = t.wrapT = THREE.ClampToEdgeWrapping;
            t.flipY = false;   // row 0 is the north edge (z = 0), as in the tiles
            t.anisotropy = 4;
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
            crownGap: { value: cfg.crownGap }, carpetShade: { value: cfg.carpetShade },
            litter: { value: cfg.litter }, litterColor: { value: new THREE.Color(cfg.litterColor) },
            carpetMeters: { value: new THREE.Vector2(...cfg.carpetMeters) },
            contactSharp: { value: cfg.contactSharp }, contactMeters: { value: new THREE.Vector3(...cfg.contactMeters) },
            skinMeters: { value: new THREE.Vector2(...cfg.skinMeters) }, skinDepth: { value: cfg.skinDepth }, skinClump: { value: cfg.skinClump },
            skinCrown: { value: cfg.skinCrown }, skinBump: { value: cfg.skinBump }, skinWall: { value: cfg.skinWall },
            ecoHeight: { value: ecoTex.heightMeters ?? 32 },
            ecoTrees: { value: ecoTex.trees ? load(ecoTex.trees, true) : null }, skinShadow: { value: cfg.skinShadow },
        });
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
    material.onBeforeCompile = (sh) => {
        const eco = !!ecoTex, surf = !!lit, paint = !!man.paint;
        sh.uniforms.paintView = { value: cfg.paintView };
        sh.uniforms.coverMeters = { value: new THREE.Vector2(...cfg.coverMeters) };
        Object.assign(sh.uniforms, ecoUniforms);
        sh.uniforms.seaAbsorb = { value: new THREE.Vector3(...cfg.seaAbsorb) };
        sh.uniforms.seaScatter = { value: new THREE.Color(cfg.seaScatter) };
        Object.assign(sh.uniforms, lakeUniforms, seaMaskUniforms, shoreUniforms);
        for (const x of extras) {
            Object.assign(sh.uniforms, x.uniforms);
            sh.fragmentShader = sh.fragmentShader
                .replace('#include <common>', '#include <common>\n' + x.pars)
                .replace('#include <lights_fragment_end>', '#include <lights_fragment_end>\n' + x.lights);
        }
        const skin = eco && surf;
        sh.vertexShader = sh.vertexShader
            .replace('#include <common>', '#include <common>\nattribute float rockFacet;\nvarying float vRockFacet;\nvarying vec2 vWorldXZ;\nvarying float vWorldY;\n' +
                (surf ? 'attribute vec4 surf;\nvarying vec4 vSurf;\n' : '') + (paint ? 'attribute vec4 paint;\nvarying vec4 vPaint;\n' : '') +
                (skin ? 'varying vec3 vSkin;\n' + SKIN_VERT_GLSL : ''))
            .replace('#include <begin_vertex>', '#include <begin_vertex>\nvRockFacet = rockFacet;\nvWorldXZ = transformed.xz;\nvWorldY = transformed.y;\n' +
                (surf ? 'vSurf = surf;\nvRockFacet *= 1.0 - surf.x;\n' : '') + (paint ? 'vPaint = paint;\n' : '') +   // plants hide the rock's faces
                (skin ? (paint ? 'vSkin = canopySkin(transformed, normalize(objectNormal), surf.y * smoothstep(coverMeters.x, coverMeters.y, paint.z * 25.5));\n'
                               : 'vSkin = canopySkin(transformed, normalize(objectNormal), surf.y);\n') + 'transformed.y += vSkin.y;\n' : ''));
        sh.fragmentShader = sh.fragmentShader
            .replace('#include <common>', '#include <common>\nvarying float vRockFacet;\nvarying vec2 vWorldXZ;\nvarying float vWorldY;\nuniform vec3 seaAbsorb, seaScatter;\n' + LAKE_GLSL + SEA_MASK_GLSL + SHORE_GLSL +
                (surf ? 'varying vec4 vSurf;\nuniform float sunShadow, skyOcclusion, skyFloor;\n' : '') + (eco ? ECO_GLSL : '') +
                (skin ? 'varying vec3 vSkin;\n' + SKIN_FRAG_GLSL : ''))
            .replace('#include <opaque_fragment>', '#include <opaque_fragment>\n' +
                // under the sea or a lake: the bed seen through the water (seaAbsorb, seaScatter): down to
                // the bed and back up along the eye's ray, each colour fading at its own rate; the water's
                // own colour scattered back as the bed fades. In linear light, before the output encoding
                // (it ran after it, at the fog: absorption acted on encoded values, ~2.2x too strong, and the
                // scattered colour came out far darker than seaScatter, so the bed never faded to the
                // deep water's colour and the ocean floor's edge at volume.seaFloorMeters showed as a sheet)
                '{ float wd = max(max(seaAt(vWorldXZ) ? -vWorldY : 0.0, lakeSurfaceAt(vWorldXZ) - vWorldY), 0.0);\n' +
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
                (skin ? '  if (vSkin.x > 0.0) { normal = normalize(mix(normal, face, 0.6 * vSkin.x));\n' +
                        '    vec3 wn = normalize((vec4(normal, 0.0) * viewMatrix).xyz);\n' +
                        '    normal = normalize((viewMatrix * vec4(skinNormal(wn, vWorldXZ, vSkin.z, vSkin.x), 0.0)).xyz); }\n' : '') +
                '  }');
        // the paint fields as false colour (paintView: 1 hardness, 2 bed, 3 loose depth, 4 coarse), over everything
        if (paint) sh.fragmentShader = sh.fragmentShader
            .replace('#include <common>', '#include <common>\nvarying vec4 vPaint;\nuniform float paintView;\nuniform vec2 coverMeters;\n')
            .replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>\n' +
                'if (paintView > 0.5) { vec3 pc;\n' +
                '  if (paintView < 1.5) pc = mix(vec3(0.85, 0.25, 0.1), vec3(0.95, 0.95, 0.8), smoothstep(0.05, 0.6, vPaint.x));\n' +
                '  else if (paintView < 2.5) { float b = floor(vPaint.y * 255.0 / 254.0 * 16.0); pc = 0.35 + 0.6 * fract(sin(vec3(b * 12.9898, b * 78.233, b * 37.719)) * 43758.5453); }\n' +
                '  else if (paintView < 3.5) pc = mix(vec3(0.6, 0.6, 0.6), vec3(0.1, 0.3, 0.9), smoothstep(0.0, 0.08, vPaint.z));\n' +
                '  else pc = mix(vec3(0.6, 0.6, 0.6), vec3(0.9, 0.5, 0.1), vPaint.w);\n' +
                '  diffuseColor.rgb = pow(pc, vec3(2.2)); }');
        // the shore's bands, on the ground's colour once the normal is known (the world normal's y: rock face or beach)
        sh.fragmentShader = sh.fragmentShader.replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>\n' +
            '{ vec3 wn = normalize((vec4(normal, 0.0) * viewMatrix).xyz); diffuseColor.rgb = shoreColor(diffuseColor.rgb, vWorldXZ, vWorldY, wn.y); }');
        // baked light: terrain shadows take the sun, what hides the sky takes the sky's light
        if (surf) sh.fragmentShader = sh.fragmentShader
            .replace('#include <lights_fragment_end>', '#include <lights_fragment_end>\n' +
                'reflectedLight.directDiffuse *= mix(1.0, vSurf.w, sunShadow);\n' +
                'reflectedLight.indirectDiffuse *= mix(1.0, max(vSurf.z, skyFloor), skyOcclusion);');
        // (each insert goes straight after the include, so the later one here runs first)
        const sk = (a) => skin ? `max(${a}, max(vSkin.x, smoothstep(0.3, 2.5, vSkin.y)))` : a;   // (a raised face is crowns: a wall is their sides)
        if (eco) sh.fragmentShader = sh.fragmentShader
            .replace('#include <color_fragment>', '#include <color_fragment>\n' + (surf
                // (the skin fills the view's share with plants; the shade between crowns stays the tree cover's)
                ? (paint ? `{ float cov = smoothstep(coverMeters.x, coverMeters.y, vPaint.z * 25.5); diffuseColor.rgb = ecoGround(diffuseColor.rgb, vWorldXZ, ${sk('vSurf.x * cov')}, vSurf.y * cov); }`
                         : `diffuseColor.rgb = ecoGround(diffuseColor.rgb, vWorldXZ, ${sk('vSurf.x')}, vSurf.y);`) +
                  (skin ? '\ndiffuseColor.rgb = skinColor(diffuseColor.rgb, vWorldXZ, max(vSkin.x, smoothstep(0.3, 2.5, vSkin.y)) * step(0.001, vSkin.z));' : '') +
                  (skin ? '\n{ vec3 fn = normalize(cross(dFdx(vViewPosition), dFdy(vViewPosition))); float up = abs((vec4(fn, 0.0) * viewMatrix).y);\n' +
                          '  diffuseColor.rgb *= 1.0 - skinWall * smoothstep(0.35, 0.85, 1.0 - up) * clamp(1.0 - vSkin.y / max(vSkin.z, 0.1), 0.0, 1.0) * step(0.001, vSkin.z); }' : '')
                : '{ vec4 cv = ecoCoverAt(vWorldXZ); diffuseColor.rgb = ecoGround(diffuseColor.rgb, vWorldXZ, cv.r * (1.0 - vRockFacet), cv.g); }'));
        // the baked vertex colours are sRGB bytes (bake-volume.py); three treats vertex colours
        // as linear, which washed them out: decode them before anything is mixed in
        if (cfg.srgbVertexColors) sh.fragmentShader = sh.fragmentShader
            .replace('#include <color_fragment>', '#include <color_fragment>\ndiffuseColor.rgb = pow(max(diffuseColor.rgb, 0.0), vec3(2.2));');   // (max: see ecoGround)
    };
    const waterMaterial = new THREE.MeshLambertMaterial({ color: cfg.waterColor, transparent: true, opacity: cfg.waterOpacity });
    const group = new THREE.Group();
    scene.add(group);

    async function inflate(buf) {
        const u = new Uint8Array(buf);
        if (u[0] !== 0x1f || u[1] !== 0x8b) return buf;
        return new Response(new Blob([buf]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer();
    }

    // --- The meshes ---
    const grounds = [];  // {mesh, x0, z0, x1, z1, bins}
    const lakeMeshes = [];
    let triangles = 0;
    {
        // one ground.bin.gz, or (manifest.groundParts, build-tiles.py: the host's file limit) consecutive parts, each a
        // whole ISL2 file of some of the meshes in order: the meshes are numbered across the parts as in one file
        // (surface.bin and paint.bin refer to them by that number)
        const files = man.groundParts ?? ['ground.bin.gz'];
        const bufs = await Promise.all(files.map(async f => inflate(await (await fetch(`${cfg.baseUrl}${f}?b=${man.build}`)).arrayBuffer())));
        let m = 0;
        for (const buf of bufs) {
        const dv = new DataView(buf);
        if (dv.getUint32(0, true) !== 0x324c5349) throw new Error('ground.bin: not ISL2');
        const count = dv.getUint32(4, true);
        let o = 8;
        const pad = (n) => (n + 3) & ~3;
        for (let mi = 0; mi < count; mi++, m++) {
            const kind = dv.getUint32(o, true), nv = dv.getUint32(o + 4, true), nt = dv.getUint32(o + 8, true), ib = dv.getUint32(o + 12, true);
            const org = [0, 1, 2].map(k => dv.getFloat32(o + 16 + 4 * k, true));
            const size = [0, 1, 2].map(k => dv.getFloat32(o + 28 + 4 * k, true));
            o += 40;
            const q = new Uint16Array(buf, o, nv * 3); o += pad(nv * 6);
            const pos = new Float32Array(nv * 3);
            // org + q * step (step = size / 65535, exact for the bake's power-of-two grid: seams match bit for bit)
            const step = size.map(s => s / 65535);
            for (let i = 0; i < nv * 3; i++) pos[i] = org[i % 3] + q[i] * step[i % 3];
            const g = new THREE.BufferGeometry();
            g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
            if (kind === 0) {
                g.setAttribute('color', new THREE.BufferAttribute(new Uint8Array(buf.slice(o, o + nv * 3)), 3, true)); o += pad(nv * 3);
                g.setAttribute('rockFacet', new THREE.BufferAttribute(new Uint8Array(buf.slice(o, o + nv)), 1, true)); o += pad(nv);
            }
            const idx = ib === 2 ? new Uint16Array(buf.slice(o, o + nt * 6)) : new Uint32Array(buf.slice(o, o + nt * 12));
            o += pad(nt * 3 * ib);
            g.setIndex(new THREE.BufferAttribute(idx, 1));
            g.computeVertexNormals();
            g.computeBoundingSphere();
            // lakes (kind 1) are drawn as the sea is, see-through over their bed; rivers (2) as ribbons
            const mesh = new THREE.Mesh(g, kind === 0 ? material : (kind === 1 && lakeSurface) ? lakeSurface : waterMaterial);
            if (kind === 1) lakeMeshes.push(mesh);
            mesh.matrixAutoUpdate = false;
            mesh.userData.water = kind !== 0;
            group.add(mesh);
            if (kind === 0) {
                triangles += nt;
                grounds.push({ mesh, index: m, key: 'ground' + m, x0: org[0], z0: org[2], x1: org[0] + size[0], z1: org[2] + size[2], bins: null });
            }
        }
        }
        if (cfg.weldNormals) weldNormals(grounds.map(gm => gm.mesh.geometry));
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
        Object.assign(lakeUniforms, { lakeMap: { value: target.texture }, lakeSize: { value: new THREE.Vector2(W, H) },
            lakeExtent: { value: extent }, lakeBase: { value: base } });
    }
    // The 3D surface's plants and light per vertex (build-tiles.py: surface.bin.gz).
    if (lit) {
        const buf = await inflate(await (await fetch(`${cfg.baseUrl}${lit.surface}?b=${man.build}`)).arrayBuffer());
        const dv = new DataView(buf), count = dv.getUint32(8, true);
        const byIndex = new Map(grounds.map(gm => [gm.index, gm]));
        let o = 12 + 8 * count;
        for (let k = 0; k < count; k++) {
            const index = dv.getUint32(12 + 8 * k, true), nv = dv.getUint32(16 + 8 * k, true);
            const gm = byIndex.get(index);
            if (gm && gm.mesh.geometry.attributes.position.count === nv)
                gm.mesh.geometry.setAttribute('surf', new THREE.BufferAttribute(new Uint8Array(buf, o, nv * 4), 4, true));
            else console.warn('[terrain] surface data does not match ground mesh', index);
            o += nv * 4;
        }
    }

    // The paint fields per vertex (build-tiles.py: paint.bin.gz, paint.py), the same layout as surface.bin.
    if (man.paint) {
        const buf = await inflate(await (await fetch(`${cfg.baseUrl}${man.paint.file}?b=${man.build}`)).arrayBuffer());
        const dv = new DataView(buf), count = dv.getUint32(8, true);
        const byIndex = new Map(grounds.map(gm => [gm.index, gm]));
        let o = 12 + 8 * count;
        for (let k = 0; k < count; k++) {
            const index = dv.getUint32(12 + 8 * k, true), nv = dv.getUint32(16 + 8 * k, true);
            const gm = byIndex.get(index);
            if (gm && gm.mesh.geometry.attributes.position.count === nv)
                gm.mesh.geometry.setAttribute('paint', new THREE.BufferAttribute(new Uint8Array(buf, o, nv * 4), 4, true));
            else console.warn('[terrain] paint data does not match ground mesh', index);
            o += nv * 4;
        }
    }

    // The highest ground under (x, z) (the top of any overhang), or null.
    function binsOf(gm) {
        if (gm.bins) return gm.bins;
        const c = cfg.heightCell, pos = gm.mesh.geometry.attributes.position.array, idx = gm.mesh.geometry.index.array;
        const nx = Math.max(1, Math.ceil((gm.x1 - gm.x0) / c)), nz = Math.max(1, Math.ceil((gm.z1 - gm.z0) / c));
        const lists = Array.from({ length: nx * nz }, () => []);
        for (let t = 0; t < idx.length; t += 3) {
            let a = Infinity, b = -Infinity, e = Infinity, f = -Infinity;
            for (let k = 0; k < 3; k++) {
                const v = idx[t + k] * 3;
                a = Math.min(a, pos[v]); b = Math.max(b, pos[v]); e = Math.min(e, pos[v + 2]); f = Math.max(f, pos[v + 2]);
            }
            const i0 = Math.max(0, Math.floor((a - gm.x0) / c)), i1 = Math.min(nx - 1, Math.floor((b - gm.x0) / c));
            const j0 = Math.max(0, Math.floor((e - gm.z0) / c)), j1 = Math.min(nz - 1, Math.floor((f - gm.z0) / c));
            for (let j = j0; j <= j1; j++) for (let i = i0; i <= i1; i++) lists[j * nx + i].push(t);
        }
        return (gm.bins = { nx, nz, lists });
    }
    function heightAt(x, z) {
        const s = topAt(x, z);
        return s ? s.y : null;
    }
    // The top surface at (x, z) with its baked plants and light (null if none):
    // {y, plants, trees, sky, sun} (0..1; without baked light: plants/trees null, sky/sun 1).
    function surfaceAt(x, z) {
        const s = topAt(x, z);
        if (!s) return null;
        const at = s.gm.mesh.geometry.attributes.surf;
        if (!at) return { y: s.y, plants: null, trees: null, sky: 1, sun: 1 };
        const v = at.array, w = [s.u, s.v, 1 - s.u - s.v], k = [s.a, s.b, s.e];
        const get = (c) => (w[0] * v[k[0] * 4 + c] + w[1] * v[k[1] * 4 + c] + w[2] * v[k[2] * 4 + c]) / 255;
        return { y: s.y, plants: get(0), trees: get(1), sky: get(2), sun: get(3) };
    }
    function topAt(x, z) {
        let best = null;
        for (const gm of grounds) {
            if (x < gm.x0 || x > gm.x1 || z < gm.z0 || z > gm.z1) continue;
            const { nx, nz, lists } = binsOf(gm), c = cfg.heightCell;
            const i = Math.min(nx - 1, Math.floor((x - gm.x0) / c)), j = Math.min(nz - 1, Math.floor((z - gm.z0) / c));
            const pos = gm.mesh.geometry.attributes.position.array, idx = gm.mesh.geometry.index.array;
            for (const t of lists[j * nx + i]) {
                const a = idx[t] * 3, b = idx[t + 1] * 3, e = idx[t + 2] * 3;
                const ax = pos[a], az = pos[a + 2], bx = pos[b], bz = pos[b + 2], ex = pos[e], ez = pos[e + 2];
                const d = (bz - ez) * (ax - ex) + (ex - bx) * (az - ez);
                if (d === 0) continue;
                const u = ((bz - ez) * (x - ex) + (ex - bx) * (z - ez)) / d;
                const v = ((ez - az) * (x - ex) + (ax - ex) * (z - ez)) / d;
                if (u < -1e-6 || v < -1e-6 || u + v > 1 + 1e-6) continue;
                const y = u * pos[a + 1] + v * pos[b + 1] + (1 - u - v) * pos[e + 1];
                if (best === null || y > best.y) best = { y, gm, u, v, a: a / 3, b: b / 3, e: e / 3 };
            }
        }
        return best;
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

    // --- Collision: the ground meshes near the player ---
    const collOwners = new Set();
    function update(x, y, z) {
        loadNear(x, z);
        const R = cfg.collisionRadius;
        for (const gm of grounds) {
            const d = Math.hypot(Math.max(gm.x0 - x, 0, x - gm.x1), Math.max(gm.z0 - z, 0, z - gm.z1));
            const near = d <= R;
            if (near && !collOwners.has(gm.key)) { collision.addMesh(gm.mesh, gm.key); collOwners.add(gm.key); }
            else if (!near && collOwners.has(gm.key)) { collision.removeOwner(gm.key); collOwners.delete(gm.key); }
        }
    }

    // Resolves once what lies on the ground under (x, z) has loaded.
    function prime(x, z) {
        return new Promise(resolve => {
            const step = () => { update(x, 0, z); if (groundAt(x, z)) resolve(); else setTimeout(step, 30); };
            step();
        });
    }

    return {
        manifest: man, config: cfg, update, prime, heightAt, surfaceAt, groundAt, ecoAt,
        meshes: group.children,
        uniforms: ecoUniforms,      // the ground's plant and skin uniforms, for tuning from the console (e.g. skinMeters)
        seaMask: seaMaskUniforms,   // uniforms for SEA_MASK_GLSL (the sea's surface draws only where seaAt())
        seaDepth: seaDepthUniforms, // the sea floor's depth past the meshed ground (main.js: the deep water)
        // add shading to the ground: {key, uniforms, pars (fragment declarations), lights (code after the
        // lights, with reflectedLight, vWorldXZ and vWorldY in scope)}; e.g. forest.js's crown shadows
        addGroundShading(x) {
            extras.push(x);
            material.customProgramCacheKey = () => 'ground:' + extras.map(e => e.key).join(',');
            material.needsUpdate = true;
        },   // the baked meshes (userData.water: lakes and rivers), e.g. for forest.js's top view
        get ecoReady() { return !!ecoPixels; },
        get stats() { return { meshes: grounds.length, triangles, dataTiles: tiles.size, collision: collOwners.size, inFlight }; },
    };
}
