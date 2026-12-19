// Generic box-vs-triangle collision.
//
// Register any meshes; their triangles (in world space) go into a 2D spatial
// hash. A moving axis-aligned box is then pushed out of every triangle it
// overlaps, using the separating-axis test to find the shortest way out.
// Nothing here knows what a platform or ramp is — any geometry works.
//
// Triangles are stored compactly per owner (typed arrays), so large, dense
// worlds stay cheap; owners are added and removed as a unit.
import * as THREE from 'three';

const PER_OWNER = 4194304; // max triangles per owner (id = slot * PER_OWNER + index)

export function createCollisionWorld({ cellSize = 4, walkableDeg = 50 } = {}) {
    const grid = new Map();     // numeric cell key -> triangle ids
    const huge = [];            // ids of triangles spanning too many cells (e.g. a big floor)
    const owners = new Map();   // owner -> record
    const slots = [];           // slot -> record
    const walkableY = Math.cos(walkableDeg * Math.PI / 180);
    let triangleCount = 0;
    let mark = 0;

    const cellKey = (ix, iz) => (Math.imul(ix, 73856093) ^ Math.imul(iz, 19349663)) | 0;
    const recOf = (id) => slots[Math.floor(id / PER_OWNER)];

    // Register a mesh's triangles under `owner` (so they can be removed together).
    function addMesh(mesh, owner = 'static') {
        mesh.updateWorldMatrix(true, false);
        const src = mesh.geometry.attributes.position;
        const index = mesh.geometry.index;
        const count = Math.floor((index ? index.count : src.count) / 3);
        const soup = new Float32Array(count * 9), v = new THREE.Vector3();
        for (let t = 0, w = 0; t < count; t++) for (let k = 0; k < 3; k++) {
            v.fromBufferAttribute(src, index ? index.getX(t * 3 + k) : t * 3 + k).applyMatrix4(mesh.matrixWorld);
            soup[w++] = v.x; soup[w++] = v.y; soup[w++] = v.z;
        }
        addTriangles(soup, owner);
    }

    // Register triangles (9 floats each: three points in world space) under `owner`.
    function addTriangles(soup, owner = 'static') {
        if (owners.has(owner)) removeOwner(owner);
        const count = Math.floor(soup.length / 9);
        let slot = slots.indexOf(undefined);
        if (slot < 0) slot = slots.length;
        const rec = { owner, slot, pos: new Float32Array(count * 9), bnd: new Float32Array(count * 6),
            marks: new Uint32Array(count), n: 0, cells: new Set(), huge: false };
        slots[slot] = rec;
        owners.set(owner, rec);

        const v = [new THREE.Vector3(), new THREE.Vector3(), new THREE.Vector3()];
        const ab = new THREE.Vector3(), ac = new THREE.Vector3();
        for (let t = 0; t < count; t++) {
            for (let k = 0; k < 3; k++) v[k].fromArray(soup, t * 9 + k * 3);
            if (ab.subVectors(v[1], v[0]).cross(ac.subVectors(v[2], v[0])).lengthSq() < 1e-12) continue; // degenerate
            const i = rec.n++;
            for (let k = 0; k < 3; k++) { rec.pos[i * 9 + k * 3] = v[k].x; rec.pos[i * 9 + k * 3 + 1] = v[k].y; rec.pos[i * 9 + k * 3 + 2] = v[k].z; }
            const b = rec.bnd, o = i * 6;
            b[o] = Math.min(v[0].x, v[1].x, v[2].x); b[o + 1] = Math.max(v[0].x, v[1].x, v[2].x);
            b[o + 2] = Math.min(v[0].y, v[1].y, v[2].y); b[o + 3] = Math.max(v[0].y, v[1].y, v[2].y);
            b[o + 4] = Math.min(v[0].z, v[1].z, v[2].z); b[o + 5] = Math.max(v[0].z, v[1].z, v[2].z);
            const id = slot * PER_OWNER + i;
            const x0 = Math.floor(b[o] / cellSize), x1 = Math.floor(b[o + 1] / cellSize);
            const z0 = Math.floor(b[o + 4] / cellSize), z1 = Math.floor(b[o + 5] / cellSize);
            if ((x1 - x0 + 1) * (z1 - z0 + 1) > 256) { huge.push(id); rec.huge = true; continue; }
            for (let ix = x0; ix <= x1; ix++) for (let iz = z0; iz <= z1; iz++) {
                const key = cellKey(ix, iz);
                let list = grid.get(key);
                if (!list) grid.set(key, list = []);
                list.push(id);
                rec.cells.add(key);
            }
        }
        triangleCount += rec.n;
    }

    function removeOwner(owner) {
        const rec = owners.get(owner);
        if (!rec) return;
        const lo = rec.slot * PER_OWNER, hi = lo + PER_OWNER;
        const keep = (id) => id < lo || id >= hi;
        for (const k of rec.cells) {
            const list = grid.get(k).filter(keep);
            if (list.length) grid.set(k, list); else grid.delete(k);
        }
        if (rec.huge) {
            const kept = huge.filter(keep);
            huge.length = 0;
            huge.push(...kept);
        }
        triangleCount -= rec.n;
        owners.delete(owner);
        slots[rec.slot] = undefined;
    }

    function clear() {
        huge.length = 0;
        grid.clear();
        owners.clear();
        slots.length = 0;
        triangleCount = 0;
    }

    // Triangle ids whose bounds overlap the box (center c, half extents h).
    function query(c, h, out) {
        out.length = 0;
        mark++;
        const consider = (id) => {
            const rec = recOf(id), i = id - rec.slot * PER_OWNER;
            if (rec.marks[i] === mark) return;
            rec.marks[i] = mark;
            const b = rec.bnd, o = i * 6;
            if (b[o + 1] >= c.x - h.x && b[o] <= c.x + h.x && b[o + 3] >= c.y - h.y && b[o + 2] <= c.y + h.y
                && b[o + 5] >= c.z - h.z && b[o + 4] <= c.z + h.z) out.push(id);
        };
        const x0 = Math.floor((c.x - h.x) / cellSize), x1 = Math.floor((c.x + h.x) / cellSize);
        const z0 = Math.floor((c.z - h.z) / cellSize), z1 = Math.floor((c.z + h.z) / cellSize);
        for (let ix = x0; ix <= x1; ix++) for (let iz = z0; iz <= z1; iz++) {
            const list = grid.get(cellKey(ix, iz));
            if (list) for (const id of list) consider(id);
        }
        for (const id of huge) consider(id);
        return out;
    }

    function loadTriangle(id, c, a0, a1, a2) {
        const rec = recOf(id), p = rec.pos, o = (id - rec.slot * PER_OWNER) * 9;
        a0.set(p[o] - c.x, p[o + 1] - c.y, p[o + 2] - c.z);
        a1.set(p[o + 3] - c.x, p[o + 4] - c.y, p[o + 5] - c.z);
        a2.set(p[o + 6] - c.x, p[o + 7] - c.y, p[o + 8] - c.z);
    }

// --- Separating-axis test: box (center c, half extents h) vs triangle ---
    const v0 = new THREE.Vector3(), v1 = new THREE.Vector3(), v2 = new THREE.Vector3();
    const e0 = new THREE.Vector3(), e1 = new THREE.Vector3(), e2 = new THREE.Vector3();
    const axis = new THREE.Vector3();
    const BOX_AXES = [new THREE.Vector3(1, 0, 0), new THREE.Vector3(0, 1, 0), new THREE.Vector3(0, 0, 1)];
    const MAX_AXES = 13;
    // Per-axis results of the last overlapping test.
    const axes = Array.from({ length: MAX_AXES }, () => new THREE.Vector3());
    const pushPos = new Float64Array(MAX_AXES); // move the box along +axis this far to clear
    const pushNeg = new Float64Array(MAX_AXES); // ...or along -axis this far
    let axisCount = 0;

    // Separating-axis test. Returns false if separated; otherwise records, for
    // every candidate axis, how far the box would have to move to clear it.
    function boxTriangle(c, h, t) {
        loadTriangle(t, c, v0, v1, v2);
        e0.subVectors(v1, v0); e1.subVectors(v2, v1); e2.subVectors(v0, v2);
        axisCount = 0;

        const test = (ax) => {
            const len = ax.length();
            if (len < 1e-8) return true; // parallel edges give no axis
            ax.multiplyScalar(1 / len);
            const p0 = v0.dot(ax), p1 = v1.dot(ax), p2 = v2.dot(ax);
            const triMin = Math.min(p0, p1, p2), triMax = Math.max(p0, p1, p2);
            const r = h.x * Math.abs(ax.x) + h.y * Math.abs(ax.y) + h.z * Math.abs(ax.z);
            if (triMin >= r || triMax <= -r) return false;
            axes[axisCount].copy(ax);
            pushPos[axisCount] = triMax + r;
            pushNeg[axisCount] = r - triMin;
            axisCount++;
            return true;
        };

        for (const b of BOX_AXES) if (!test(axis.copy(b))) return false;
        if (!test(axis.crossVectors(e0, e1))) return false; // triangle normal
        for (const b of BOX_AXES) {
            for (const e of [e0, e1, e2]) if (!test(axis.crossVectors(b, e))) return false;
        }
        return true;
    }

    // Shortest way out of the last tested triangle → { axis, depth }.
    const mtv = { axis: new THREE.Vector3(), depth: 0 };
    function shortestPush() {
        mtv.depth = Infinity;
        for (let i = 0; i < axisCount; i++) {
            if (pushPos[i] < mtv.depth) { mtv.depth = pushPos[i]; mtv.axis.copy(axes[i]); }
            if (pushNeg[i] < mtv.depth) { mtv.depth = pushNeg[i]; mtv.axis.copy(axes[i]).negate(); }
        }
        return mtv;
    }

    // Exact distance the box must move along unit direction d to clear the last
    // tested triangle (it is clear as soon as any one axis separates).
    function pushAlong(d) {
        let s = Infinity;
        for (let i = 0; i < axisCount; i++) {
            const k = axes[i].dot(d);
            if (k > 1e-6) s = Math.min(s, pushPos[i] / k);
            else if (k < -1e-6) s = Math.min(s, pushNeg[i] / -k);
        }
        return s;
    }

    const UP = new THREE.Vector3(0, 1, 0);
    const DOWN = new THREE.Vector3(0, -1, 0);
    const SIDE_DIRS = [new THREE.Vector3(1, 0, 0), new THREE.Vector3(-1, 0, 0), new THREE.Vector3(0, 0, 1), new THREE.Vector3(0, 0, -1)];
    const flat = new THREE.Vector3();
    const nearby = [];
    const SKIN = 1e-4;

    // Push the box out of everything it overlaps. Mutates `center`.
    //
    // `motion` says how the box just moved, which decides the push direction:
    //   'down'  (falling / landing / snapping): push straight up only  → ground
    //   'up'    (jumping):                       push straight down only → ceiling
    //   'side'  (walking): shortest way out; walkable surfaces lift you straight
    //           up (so you climb slopes and never slide), anything else pushes
    //           you back horizontally (walls).
    // Pushing only along the direction of motion means hidden seams between
    // touching pieces can never shove the player sideways.
    //
    // `maxPush` (vertical modes): the most the box just moved. A vertical push
    // bigger than that can't have been caused by this move, so that overlap is
    // resolved the 'side' way instead — never by shoving the box through things.
    function resolveBox(center, half, motion = 'side', maxPush = Infinity, maxPasses = 8) {
        const contact = { ground: false, ceiling: false, wall: false };
        for (let pass = 0; pass < maxPasses; pass++) {
            let moved = false;
            for (const t of query(center, half, nearby)) {
                if (!boxTriangle(center, half, t)) continue;
                const vertical = motion === 'down' ? pushAlong(UP) : motion === 'up' ? pushAlong(DOWN) : NaN;
                if (vertical <= maxPush + SKIN) { // false for 'side' (NaN)
                    if (motion === 'down') { center.y += vertical + SKIN; contact.ground = true; }
                    else { center.y -= vertical + SKIN; contact.ceiling = true; }
                } else {
                    const { axis: n } = shortestPush();
                    if (n.y >= walkableY) {
                        center.y += pushAlong(UP) + SKIN;
                        contact.ground = true;
                    } else {
                        flat.set(n.x, 0, n.z);
                        let s;
                        if (flat.lengthSq() > 1e-8) {
                            flat.normalize();
                            s = pushAlong(flat);
                        } else {
                            // Purely vertical overlap while walking: back out horizontally the short way.
                            s = Infinity;
                            for (const d of SIDE_DIRS) {
                                const sd = pushAlong(d);
                                if (sd < s) { s = sd; flat.copy(d); }
                            }
                        }
                        center.addScaledVector(flat, s + SKIN);
                        contact.wall = true;
                    }
                }
                moved = true;
            }
            if (!moved) break;
        }
        return contact;
    }

    // Debug: triangles the box currently overlaps.
    function overlapping(center, half) {
        return query(center, half, []).filter(id => boxTriangle(center, half, id)).map(id => ({ owner: recOf(id).owner, id }));
    }

    return { addMesh, addTriangles, removeOwner, clear, resolveBox, overlapping, hasOwner: (o) => owners.has(o), get triangleCount() { return triangleCount; } };
}
