// Generic box-vs-triangle collision.
//
// Register any meshes; their triangles (in world space) go into a 2D spatial
// hash. A moving axis-aligned box is then pushed out of every triangle it
// overlaps, using the separating-axis test to find the shortest way out.
// Nothing here knows what a platform or ramp is — any geometry works.
import * as THREE from 'three';

export function createCollisionWorld({ cellSize = 4, walkableDeg = 50 } = {}) {
    const grid = new Map();     // "ix,iz" -> triangle[]
    const huge = [];            // triangles spanning too many cells (e.g. a big floor)
    const owners = new Map();   // owner -> { count, cells: Set<cellKey>, huge: bool }
    const walkableY = Math.cos(walkableDeg * Math.PI / 180);
    let triangleCount = 0;
    let mark = 0;

    const cellKey = (ix, iz) => ix + ',' + iz;

    function addTriangle(a, b, c, owner, rec) {
        const area2 = new THREE.Vector3().subVectors(b, a).cross(new THREE.Vector3().subVectors(c, a)).lengthSq();
        if (area2 < 1e-12) return; // degenerate
        const t = {
            a, b, c, owner, mark: 0,
            minX: Math.min(a.x, b.x, c.x), maxX: Math.max(a.x, b.x, c.x),
            minY: Math.min(a.y, b.y, c.y), maxY: Math.max(a.y, b.y, c.y),
            minZ: Math.min(a.z, b.z, c.z), maxZ: Math.max(a.z, b.z, c.z),
        };
        rec.count++;
        triangleCount++;
        const x0 = Math.floor(t.minX / cellSize), x1 = Math.floor(t.maxX / cellSize);
        const z0 = Math.floor(t.minZ / cellSize), z1 = Math.floor(t.maxZ / cellSize);
        if ((x1 - x0 + 1) * (z1 - z0 + 1) > 256) { huge.push(t); rec.huge = true; return; }
        for (let ix = x0; ix <= x1; ix++) {
            for (let iz = z0; iz <= z1; iz++) {
                const k = cellKey(ix, iz);
                let list = grid.get(k);
                if (!list) grid.set(k, list = []);
                list.push(t);
                rec.cells.add(k);
            }
        }
    }

    // Register a mesh's triangles under `owner` (so they can be removed together).
    function addMesh(mesh, owner = 'static') {
        let rec = owners.get(owner);
        if (!rec) owners.set(owner, rec = { count: 0, cells: new Set(), huge: false });
        mesh.updateWorldMatrix(true, false);
        const pos = mesh.geometry.attributes.position;
        const index = mesh.geometry.index;
        const count = index ? index.count : pos.count;
        const vertex = (i) => new THREE.Vector3()
            .fromBufferAttribute(pos, index ? index.getX(i) : i)
            .applyMatrix4(mesh.matrixWorld);
        for (let i = 0; i + 2 < count; i += 3) addTriangle(vertex(i), vertex(i + 1), vertex(i + 2), owner, rec);
    }

    function removeOwner(owner) {
        const rec = owners.get(owner);
        if (!rec) return;
        for (const k of rec.cells) {
            const list = grid.get(k).filter(t => t.owner !== owner);
            if (list.length) grid.set(k, list); else grid.delete(k);
        }
        if (rec.huge) {
            const keep = huge.filter(t => t.owner !== owner);
            huge.length = 0;
            huge.push(...keep);
        }
        triangleCount -= rec.count;
        owners.delete(owner);
    }

    function clear() {
        huge.length = 0;
        grid.clear();
        owners.clear();
        triangleCount = 0;
    }

    // Triangles whose bounds overlap the box (center c, half extents h).
    function query(c, h, out) {
        out.length = 0;
        mark++;
        const overlaps = (t) => t.mark !== mark
            && t.maxX >= c.x - h.x && t.minX <= c.x + h.x
            && t.maxY >= c.y - h.y && t.minY <= c.y + h.y
            && t.maxZ >= c.z - h.z && t.minZ <= c.z + h.z;
        const x0 = Math.floor((c.x - h.x) / cellSize), x1 = Math.floor((c.x + h.x) / cellSize);
        const z0 = Math.floor((c.z - h.z) / cellSize), z1 = Math.floor((c.z + h.z) / cellSize);
        for (let ix = x0; ix <= x1; ix++) {
            for (let iz = z0; iz <= z1; iz++) {
                const list = grid.get(cellKey(ix, iz));
                if (!list) continue;
                for (const t of list) if (overlaps(t)) { t.mark = mark; out.push(t); }
            }
        }
        for (const t of huge) if (overlaps(t)) { t.mark = mark; out.push(t); }
        return out;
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
        v0.subVectors(t.a, c); v1.subVectors(t.b, c); v2.subVectors(t.c, c);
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
        return query(center, half, []).filter(t => boxTriangle(center, half, t)).map(t => ({ owner: t.owner, a: t.a.toArray(), b: t.b.toArray(), c: t.c.toArray() }));
    }

    return { addMesh, removeOwner, clear, resolveBox, overlapping, hasOwner: (o) => owners.has(o), get triangleCount() { return triangleCount; } };
}
