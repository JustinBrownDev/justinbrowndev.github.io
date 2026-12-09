// What grows where, near the player: the ecology's plant layers
// (tools/island/ecology.py, packaged into the data tiles by build-tiles.py)
// drawn as low-poly stand-ins.
//
// The ecology decides everything about what grows: for each layer (trees,
// shrubs; the ground layer shows in the ground's colour, not as plants) the
// dominant plant type, how much ground it covers and how tall it stands.
// Here that becomes plants on a jittered grid: a spot holds a plant with
// probability = cover, of the layer's type, as tall as the stand. Crowns are
// sized against the grid spacing, so full cover means crowns that touch: a
// closed canopy reads as a canopy, not an orchard.
// Everything is a fixed function of position (no seed).
import * as THREE from 'three';
import { createScatter, hash, part, merge } from './scatter.js';

export const VEGETATION_DEFAULTS = Object.freeze({
    waterClearance: 2,      // nothing grows within this many metres of open water
    sink: 0.08,             // plants sit this share of their height into the ground (slopes)
    sizeJitter: 0.4,        // height and crown vary by this share around the stand's
    shadeJitter: 0.25,      // brightness varies by this share
    layers: {
        // radius: shown within (m); spacing: one candidate spot per this many metres;
        // fadeMeters: they shrink away over this distance at the edge (see scatter.js)
        // (trees and shrubs: home/forest.js draws them now, on the GPU; a layer here would be e.g.
        // shrub: { radius: 120, fadeMeters: 40, chunkMeters: 60, spacing: 4, buildPerFrame: 2 })
    },
    // Forest further out: home/forest.js (crowns on the GPU, from ~220 m to the island's edge).
    // Per plant type: form, crown diameter as a share of the layer's spacing
    // (crowns touch at ~1.2), and whether it grows where the volume's rock
    // stands bare (pines root in cracks).
    types: {
        laurel:      { form: 'dome', crown: 1.45, onRock: false },
        heath:       { form: 'bushy', crown: 1.2, onRock: false },
        pine:        { form: 'pine', crown: 1.0, onRock: true },
        thermophile: { form: 'umbrella', crown: 1.3, onRock: false },
        palm:        { form: 'palm', crown: 1.0, onRock: false },
        willow:      { form: 'dome', crown: 1.3, onRock: false },
        mangrove:    { form: 'dome', crown: 1.5, onRock: false },
        spurge:      { form: 'clump', crown: 0.9, onRock: true },
        saltscrub:   { form: 'cushion', crown: 1.0, onRock: true },
        cistus:      { form: 'clump', crown: 0.9, onRock: false },
        broom:       { form: 'cushion', crown: 1.1, onRock: true },
    },
});

// --- Forms: unit height (y 0..1) and unit crown radius; scaled per plant to
// [crown radius, height, crown radius]. White canopy, tinted per plant. ---
const TRUNK = 0x4a3a2a, LEAF = 0xffffff;
// trunks: open-ended, few sides (nobody sees their ends; every polygon counts)
const trunk = (r0, r1, h) => new THREE.CylinderGeometry(r0, r1, h, 4, 1, true);
function makeForms() {
    const ico = (r, d = 0) => new THREE.IcosahedronGeometry(r, d);
    return {
        // broad closed crown sitting low on a hidden trunk (laurel, willow)
        dome: merge([
            part(trunk(0.035, 0.055, 0.4), TRUNK, 0.2),
            part(ico(1), LEAF, 0.6, 0.5),
            part(ico(0.6), LEAF, 0.86, 0.35).translate(0.3, 0, -0.2),
        ]),
        // finer, taller, rounder (tree heath)
        bushy: merge([
            part(trunk(0.035, 0.055, 0.35), TRUNK, 0.17),
            part(ico(1), LEAF, 0.6, 0.5),
            part(ico(0.55), LEAF, 0.9, 0.3).translate(-0.2, 0, 0.15),
        ]),
        // tall bare trunk, open irregular crown of a few flat tiers high up (Canary pine)
        pine: merge([
            part(trunk(0.03, 0.065, 0.9), TRUNK, 0.45),
            part(ico(0.8), LEAF, 0.7, 0.16).translate(0.12, 0, 0.05),
            part(ico(0.6), LEAF, 0.88, 0.13).translate(-0.15, 0, -0.1),
        ]),
        // short trunk, flat spreading crown (juniper, olive, dragon tree)
        umbrella: merge([
            part(trunk(0.04, 0.065, 0.55), TRUNK, 0.27),
            part(ico(1), LEAF, 0.72, 0.28),
        ]),
        // slender trunk, star of fronds (palm)
        palm: merge([
            part(trunk(0.04, 0.06, 0.88), TRUNK, 0.44),
            part(new THREE.ConeGeometry(1, 0.22, 7), LEAF, 0.9).rotateX(Math.PI).translate(0, 1.8, 0),
        ]),
        // a rounded lump (spurge, rockrose)
        clump: merge([part(ico(1), LEAF, 0.5, 0.5)]),
        // one low cushion (salt scrub, summit broom)
        cushion: merge([part(ico(1), LEAF, 0.4, 0.5)]),
    };
}

export function createVegetation({ scene, terrain, overrides = {} }) {
    const cfg = { ...VEGETATION_DEFAULTS, ...overrides };
    const eco = terrain.manifest.ecology;
    if (!eco) {
        console.warn('[vegetation] no ecology in the data tiles (run tools/island/bake-ecology.py, then build-tiles.py)');
        return { update() {}, get stats() { return {}; } };
    }
    const types = eco.types.map(t => ({ ...t, ...(cfg.types[t.name] ?? {}), tint: new THREE.Color('#' + t.color) }));
    const forms = makeForms();

    const scatters = Object.entries(cfg.layers).map(([layer, lc]) => {
        const s = lc.spacing;
        // the forms this layer's types use
        const used = Object.fromEntries([...new Set(types.filter(t => t.layer === layer && t.form).map(t => t.form))]
            .map(f => [f, forms[f]]));
        const choose = (x, z, ix, iz) => {
            const g = terrain.groundAt(x, z);
            if (!g || !g.plants || g.water < cfg.waterClearance) return null;
            const p = g.plants[layer];
            if (!p || p.type < 0 || hash(ix, iz, 1) >= p.cover) return null;
            const t = types[p.type];
            if (!t.form || (g.onRock && !t.onRock)) return null;
            const j = (salt) => 1 + cfg.sizeJitter * (hash(ix, iz, salt) - 0.5);
            const height = Math.max(p.height, 0.3) * j(3);
            const r = 0.5 * s * t.crown * j(4);
            const color = t.tint.clone().multiplyScalar(1 + cfg.shadeJitter * (hash(ix, iz, 5) - 0.5));
            const sf = terrain.surfaceAt(x, z);
            return { form: t.form, y: g.height - cfg.sink * height, size: [r, height, r], yaw: hash(ix, iz, 6) * Math.PI * 2, color,
                light: sf ? [sf.sky, sf.sun] : null };
        };
        return createScatter({ scene, terrain, forms: used, choose, cfg: lc });
    });
    const names = Object.keys(cfg.layers);

    return {
        update(x, z) { for (const s of scatters) s.update(x, z); },
        get stats() {
            const out = {};
            names.forEach((L, i) => { out[L] = scatters[i].stats; });
            return out;
        },
    };
}
