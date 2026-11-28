// What grows where: placeholder trees and shrubs around the player, placed
// from the ground's soil, moisture and temperature, within what the drawing allows.
//
// Grounded in how vegetation actually sorts (a Whittaker-style split):
//  - temperature falls with altitude (lapse rate); below a mean annual
//    temperature there are no trees (the treeline), and cool slopes favour
//    conifers over broadleaf trees;
//  - moisture (from the bake: rain, where runoff gathers in hollows and
//    gullies, and along rivers and lakes) decides how dense, how big and how
//    green things are; dry spurs get scrub where wet hollows get trees;
//  - soil (from the bake's erosion): trees need some depth of it, shrubs
//    less; bare rock grows almost nothing. Where soil has collected deep
//    (hollows and benches, even in the mountains) things grow more than the
//    drawn biome alone would allow;
//  - the drawn biome sets how much can grow there otherwise (cover), so the
//    drawing stays the ground truth.
// Forms are deliberately rough stand-ins.
import * as THREE from 'three';
import { createScatter, hash, smooth, part, merge } from './scatter.js';

export const VEGETATION_DEFAULTS = Object.freeze({
    radius: 800,            // plants are shown within this distance (m)
    chunkMeters: 240,       // built and dropped in square chunks this size
    spacing: 9,             // one candidate spot per this many metres (jittered)
    buildPerFrame: 2,       // chunks built per frame at most
    seaLevelTemp: 18,       // mean annual temperature at sea level (°C)
    lapseRate: 6.5,         // °C cooler per 1000 m of altitude
    eastWarmerBy: 2,        // °C warmer on the east coast than the west
    treelineTemp: 5,        // no trees below this mean annual temperature
    coniferTemp: 10,        // below this, conifers take over from broadleaf
    tempBlend: 1.5,         // °C over which those changes fade
    treeMoistureFloor: 0.5, // trees on the driest ground, as a share of the wettest
    shrubWetFrom: 0.35,     // moisture above which shrubs are green, below it dry scrub
    maxTreeSlope: 0.9,      // no trees on slopes steeper than this (rise / run)
    waterClearance: 2,      // nothing grows within this many metres of open water
    treeSoil: [0.2, 0.8],   // soil depth (m) over which trees go from none to full
    shrubSoil: [0.03, 0.3], // same for shrubs
    deepSoil: [0.8, 2.5],   // soil depth over which the deep-soil cover below takes effect
    deepSoilTreeCover: 0.45,// cover on deep soil, whatever the drawn biome
    deepSoilShrubCover: 0.4,
    // Share of spots that can hold a tree / a shrub, per drawn biome.
    treeCover:  { sand: 0.02, sandgrass: 0.15, jungle: 0.9, forest: 0.75, dense: 0.9, sparse: 0.35, grassland: 0.08, rock: 0.03, peak: 0 },
    shrubCover: { sand: 0.05, sandgrass: 0.25, jungle: 0.25, forest: 0.2, dense: 0.25, sparse: 0.35, grassland: 0.3, rock: 0.1, peak: 0.02 },
    colors: {               // [driest, wettest]
        broadleaf: [0x6f7a3a, 0x2e6a28],
        conifer: [0x4d5a35, 0x1f4a2c],
        shrub: [0x7d8a45, 0x3d7d32],
        scrub: [0x9a8a5a, 0x7a7a48],
    },
});

// --- Forms: low-poly stand-ins, origin at the base, white canopy (tinted per plant) ---
const TRUNK = 0x5a4632, LEAF = 0xffffff;
function makeForms() {
    return {
        // ~11 m: trunk and a broad rounded crown
        broadleaf: merge([
            part(new THREE.CylinderGeometry(0.25, 0.4, 5, 6), TRUNK, 2.2),
            part(new THREE.IcosahedronGeometry(3.6, 0), LEAF, 7.2, 0.8),
            part(new THREE.IcosahedronGeometry(2.4, 0), LEAF, 9.3, 0.8),
        ]),
        // ~13 m: narrow stacked cones
        conifer: merge([
            part(new THREE.CylinderGeometry(0.2, 0.35, 3, 6), TRUNK, 1.2),
            part(new THREE.ConeGeometry(2.6, 6.5, 7), LEAF, 4.8),
            part(new THREE.ConeGeometry(1.8, 5.5, 7), LEAF, 8.6),
        ]),
        // ~1.5 m: a leafy mound
        shrub: merge([
            part(new THREE.IcosahedronGeometry(1.1, 0), LEAF, 0.7, 0.75),
            part(new THREE.IcosahedronGeometry(0.7, 0), LEAF, 0.9, 0.8).translate(0.7, 0, 0.3),
        ]),
        // ~0.8 m: sparse, low, dry
        scrub: merge([
            part(new THREE.DodecahedronGeometry(0.55, 0), LEAF, 0.35, 0.7),
            part(new THREE.DodecahedronGeometry(0.4, 0), LEAF, 0.3, 0.7).translate(0.6, 0, -0.4),
        ]),
    };
}

export function createVegetation({ scene, terrain, overrides = {} }) {
    const cfg = { ...VEGETATION_DEFAULTS, ...overrides };
    const man = terrain.manifest;
    const worldW = man.samples[0] * man.metersPerSample;
    const biomeIndex = (table) => man.biomes.map(n => table[n] ?? 0);
    const treeCover = biomeIndex(cfg.treeCover), shrubCover = biomeIndex(cfg.shrubCover);
    const palette = Object.fromEntries(Object.entries(cfg.colors).map(([f, c]) => [f, c.map(v => new THREE.Color(v))]));

    const cover = (table, g) => {
        let c = 0;
        for (let k = 0; k < 3; k++) c += (g.biomes[k] === man.biomeSea ? 0 : table[g.biomes[k]]) * g.weights[k];
        return c;
    };

    // One candidate spot: which form (or none), size and colour.
    function choose(x, z, ix, iz) {
        const g = terrain.groundAt(x, z);
        if (!g || g.height <= 0.3 || g.water < cfg.waterClearance) return null;
        const m = g.moisture;
        const temp = cfg.seaLevelTemp - cfg.lapseRate * g.height / 1000 + cfg.eastWarmerBy * (x / worldW - 0.5);
        const e = 3, gx = terrain.groundAt(x + e, z), gz = terrain.groundAt(x, z + e);
        const slope = gx && gz ? Math.hypot(gx.height - g.height, gz.height - g.height) / e : 0;
        const deep = smooth(cfg.deepSoil[0], cfg.deepSoil[1], g.soil);
        const warm = smooth(cfg.treelineTemp - cfg.tempBlend, cfg.treelineTemp + cfg.tempBlend, temp);
        const pTree = Math.max(cover(treeCover, g), cfg.deepSoilTreeCover * deep)
            * (cfg.treeMoistureFloor + (1 - cfg.treeMoistureFloor) * m) * warm
            * smooth(cfg.treeSoil[0], cfg.treeSoil[1], g.soil) * (slope < cfg.maxTreeSlope ? 1 : 0);
        const pShrub = Math.max(cover(shrubCover, g), cfg.deepSoilShrubCover * deep)
            * (0.5 + 0.5 * smooth(cfg.treelineTemp - 6, cfg.treelineTemp, temp))
            * smooth(cfg.shrubSoil[0], cfg.shrubSoil[1], g.soil);
        const r = hash(ix, iz, 1);
        let form;
        if (r < pTree) {
            const cold = 1 - smooth(cfg.coniferTemp - cfg.tempBlend, cfg.coniferTemp + cfg.tempBlend, temp);
            form = hash(ix, iz, 2) < cold ? 'conifer' : 'broadleaf';
        } else if (r < pTree + pShrub) {
            form = m > cfg.shrubWetFrom ? 'shrub' : 'scrub';
        } else return null;
        const big = form === 'broadleaf' || form === 'conifer';
        const size = (big ? 0.6 + 0.6 * m : 0.7 + 0.5 * m) * (0.8 + 0.4 * hash(ix, iz, 3));
        const [dry, wet] = palette[form];
        const color = dry.clone().lerp(wet, m).multiplyScalar(0.9 + 0.2 * hash(ix, iz, 4));
        return { form, y: g.height - 0.2 * size, size, yaw: hash(ix, iz, 5) * Math.PI * 2, color };
    }

    return createScatter({ scene, terrain, forms: makeForms(), choose, cfg });
}
