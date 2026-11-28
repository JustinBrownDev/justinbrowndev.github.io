// Loose rocks: small boulders and scree lying on bare ground and below steep
// rock (the big bedrock blocks themselves are outcrops.js). Their colour
// comes from the rock bed they sit on (same layering as the bake's geology).
// Fixed function of position, like the plants.
import * as THREE from 'three';
import { createScatter, hash, smooth, part, merge } from './scatter.js';
import { strataTone } from './terrain.js';

export const ROCKS_DEFAULTS = Object.freeze({
    radius: 600,            // boulders are shown within this distance (m)
    chunkMeters: 240,
    spacing: 5,             // one candidate spot per this many metres (jittered)
    buildPerFrame: 2,
    bareSoil: 0.3,          // soil (m) under which the rock counts as bare
    density: 0.12,          // share of spots on fully bare rock with a loose rock
    screeSlope: [0.35, 0.9],// slope (rise/run) over which loose blocks pile up on thin soil
    screeDensity: 0.25,
    size: [0.3, 2.0],       // smallest, largest loose rock (m)
    waterClearance: 1,
});

function makeForms() {
    const rock = 0xffffff; // tinted per boulder
    return {
        // a blocky boulder and a flatter slab
        block: merge([part(new THREE.DodecahedronGeometry(0.6, 0), rock, 0.25, 0.75)]),
        slab: merge([part(new THREE.IcosahedronGeometry(0.6, 0), rock, 0.15, 0.45)]),
    };
}

export function createRocks({ scene, terrain, overrides = {} }) {
    const cfg = { ...ROCKS_DEFAULTS, ...overrides };
    const geo = terrain.manifest.geology;
    const tcfg = terrain.config;
    const soft = new THREE.Color(tcfg.rockSoftColor), hard = new THREE.Color(tcfg.rockHardColor);
    const snowOf = terrain.manifest.biomes.map(n => tcfg.snowBiomes.includes(n) ? 1 : 0);

    function choose(x, z, ix, iz) {
        const g = terrain.groundAt(x, z);
        if (!g || g.height <= 0.3 || g.water < cfg.waterClearance) return null;
        const bare = 1 - smooth(0, cfg.bareSoil, g.soil);
        const e = 2, gx = terrain.groundAt(x + e, z), gz = terrain.groundAt(x, z + e);
        const slope = gx && gz ? Math.hypot(gx.height - g.height, gz.height - g.height) / e : 0;
        const scree = smooth(cfg.screeSlope[0], cfg.screeSlope[1], slope) * (1 - smooth(0.3, 1.5, g.soil));
        // none under drawn snow (it lies on everything but steep faces)
        let snow = 0;
        for (let k = 0; k < 3; k++) snow += (snowOf[g.biomes[k]] ?? 0) * g.weights[k];
        if (snow * (1 - smooth(tcfg.snowSlope[0], tcfg.snowSlope[1], slope)) > 0.5) return null;
        if (hash(ix, iz, 11) >= cfg.density * bare + cfg.screeDensity * scree) return null;
        const r = hash(ix, iz, 12);
        const s = cfg.size[0] + (cfg.size[1] - cfg.size[0]) * r * r * r; // mostly small, a few big
        const color = soft.clone().lerp(hard, strataTone(g.height - g.soil, x, z, geo))
            .multiplyScalar(0.8 + 0.35 * hash(ix, iz, 13));
        return {
            form: hash(ix, iz, 14) < 0.6 ? 'block' : 'slab',
            y: g.height - 0.15 * s,
            size: [s * (0.8 + 0.5 * hash(ix, iz, 15)), s, s * (0.8 + 0.5 * hash(ix, iz, 16))],
            yaw: hash(ix, iz, 17) * Math.PI * 2,
            tilt: (hash(ix, iz, 18) - 0.5) * 0.5,
            color,
        };
    }

    return createScatter({ scene, terrain, forms: makeForms(), choose, cfg });
}
