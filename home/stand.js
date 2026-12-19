// The trees nearest the viewer (level 1 of the forest's ladder: "stand"): each tree a mesh of treegen.js
// (~50 triangles: crown masses with rim, cap and underside, a three-sided trunk), one of a small palette of
// seeds per kind, set where forest.js says a tree stands.
//
// One world: the spots, heights, kinds, colours and light are forest.js's crownAt() itself, run on the GPU for
// the cells round the viewer into a small picture and read back when the viewer enters another cell (not each
// frame); the meshes are then placed here. A tree hands over to the next level at its own distance (the same
// number as forest.js cuts its far shape by: nearCut), so there is never both and never neither.
//
// Colour and light: the forest's one rule (see the material below), the same as forest.js's triangle crowns.
import * as THREE from 'three';
import T from './treegen.js';

export const STAND_DEFAULTS = Object.freeze({
    cells: 164,             // the picture of crowns is cells x cells of forest.js's ring 0 (8 m: 1312 m across: past the last level's reach)
    levels: ['stand', 'slope', 'ridge'], // the generator's level of detail at each of nearMeters' bands, nearest first
    seeds: 6,               // meshes per kind (each tree takes one by its spot)
    firstSeed: 42,
    perMesh: [260, 1800, 4500],   // most trees of one mesh at once, per level
    leafFullMeters: 60,     // only used by optional legacy screen blocks
    shadeRange: [0.45, 1.3], // the generator's corner shading from .. to: the forest's underside .. top (forest.js underShade)
    // Shared world-space canopy plus a local layer on leaf triangles.
    leafLook: [0.84, 0.106, 0.32, 0.19],   // a clump's size (m), a leaf's (m), how far the tone goes either way, how far a clump's facing turns from its triangle's
    leafCut: [1.15, 0.29],    // the crown's outline is cut ragged: by this many leaves, and by this share of a clump
    leafGap: 0.76,           // dark-value threshold for open-edge breakup
    crownSmooth: 0.78, // area-independent normal blend at coincident foliage vertices
    rimLimit: 0.32, // maximum retreat as a fraction of the triangle inradius
    // The per-family axes control local pixel proportions.
    leafWarmth: 0.08, // shift illuminated tips toward yellow and shaded pockets toward blue
    palmBase: 0.085, // fraction of height where the frond attachment stays solid
    leafAxes: { laurel:[0.88,1.16,1], heath:[1.22,0.48,1.16], pine:[0.43,1.48,1.13],
        thermophile:[0.72,1.35,0.95], palm:[1.62,0.48,0.34], willow:[1.3,0.23,1.24], mangrove:[0.91,0.76,1.25] },
    leafSize: { laurel: 1.0, heath: 0.6, pine: 0.5, thermophile: 0.9, palm: 1.8, willow: 0.7, mangrove: 1.0 },   // the kinds' leaves and clumps, x those sizes
});

// A procedural mip pyramid. Every sibling quartet sums to zero, so zooming
// out removes detail without replacing the larger pattern or changing its seed.
export const FIELD_GLSL = `
uniform float blockCrown;
uniform vec4 canopyLook;  // scale in crowns, crown contrast, lobe contrast, tone interval
uniform vec2 canopySeam;
uniform vec3 canopyCalm;
const float texelsPerCrown = 128.0;
const vec2 pixelFade = vec2(0.94,1.60);
const float canopyFloor = 0.16;
const float canopyStepFade = 0.52;
const float canopyLowGain = 0.29;

uint canopyBits(ivec2 cell, uint band) {
    uint h = uint(cell.x)*1597334673u ^ uint(cell.y)*3812015801u ^ band*2798796415u;
    h ^= h>>16u; h *= 2246822519u; h ^= h>>13u;
    return h;
}
float canopyBand(ivec2 id, uint band) {
    // Arithmetic shift implements floor division on the negative half of the island too.
    uint h = canopyBits(id>>1,band);
    vec3 v = vec3((uvec3(h)>>uvec3(0u,10u,20u)) & 1023u)*(2.0/1023.0)-1.0;
    vec2 signXY = vec2(id & 1)*2.0-1.0;
    return dot(v,vec3(signXY,signXY.x*signXY.y));
}
float canopyWeight(float m, float pitch) {
    return 1.0-smoothstep(pixelFade.x,pixelFade.y,m/pitch);
}
float canopyRelief(vec2 xz, float m) {
    float pitch = max(blockCrown,0.1)/texelsPerCrown;
    ivec2 id = ivec2(floor(xz/pitch));
    float value = 0.0;
    for (int j=0;j<10;j++) {
        float weight = canopyWeight(m,pitch);
        if (weight>0.0) {
            float size = pitch/max(blockCrown,0.1);
            float a = mix(canopyLook.z,canopyLook.y,smoothstep(0.04,max(0.05,canopyLook.x),size));
            float gain = j<3 ? 0.83 : j<6 ? 0.56 : j==6 ? 0.36 : j==7 ? 0.28 : j==8 ? 0.18 : 0.09;
            value += a*gain*weight*canopyBand(id,uint(j+1));
        }
        pitch *= 2.0;
        id >>= 1;
    }
    return value;
}
// Same jitter, salt and coordinate frame as the uploaded distant crowns.
// Evaluate at the fixed texel centre, never at a depth-dependent grid origin.
vec2 canopyCrown(vec2 p) {
    ivec2 base = ivec2(floor(p));
    float first = 9.0, second = 9.0, own = 0.0;
    for (int j=-1;j<=1;j++) for (int i=-1;i<=1;i++) {
        ivec2 q=base+ivec2(i,j);
        uvec2 k=uvec2(q+ivec2(11,77))*uvec2(1597334673u,3812015801u);
        uint h=(k.x^k.y)*1597334673u;
        vec2 offset=vec2(uvec2(h,h*3812015801u))*(1.0/4294967295.0);
        vec2 delta=p-(vec2(q)+0.15+0.7*offset);
        float d=dot(delta,delta);
        if(d<first){second=first;first=d;own=fract(dot(offset,vec2(17.31,5.71)));}
        else second=min(second,d);
    }
    return vec2(own,sqrt(second)-sqrt(first));
}
const float seamBreakup = 0.021;
const vec2 crownFade = vec2(0.12,0.52);
float canopyTone(vec2 xz,float m,float low,float dist) {
    float calm=mix(1.0,canopyCalm.z,smoothstep(canopyCalm.x,canopyCalm.y,dist));
    float s=m/max(blockCrown,0.1);
    float relief=canopyRelief(xz,m);
    float crownWeight=1.0-smoothstep(crownFade.x,crownFade.y,s);
    float seam=0.0;
    if(crownWeight>0.0){
        vec2 pixel=(floor(xz*(texelsPerCrown/blockCrown))+0.5)/texelsPerCrown;
        ivec2 coarse=ivec2(floor(pixel*texelsPerCrown))>>3;
        vec2 warp=vec2(canopyBand(coarse,4u),canopyBand(coarse>>1,5u));
        vec2 crown=canopyCrown(pixel+seamBreakup*warp);
        seam=0.84*clamp(1.0-crown.y/max(0.001,canopySeam.x+0.45*s),0.0,1.0)
             *max(0.0,1.0-2.5*s);
        relief+=3.46*canopyLook.y*crownWeight*(crown.x-0.5);
    }
    float v=relief*(1.0+canopyLowGain*clamp(low,0.0,1.0))*calm;
    float tone = max(canopyFloor,(1.0+v+0.29*v*v)*(1.0-canopySeam.y*calm*seam));
    float interval = max(0.001,canopyLook.w);
    float steps = floor(tone/interval+0.5)*interval;
    // Fade quantization before the last broad patches disappear into the haze.
    return mix(tone,steps,(1.0-smoothstep(0.04,canopyStepFade,m/max(blockCrown,0.1)))*calm);
}
`;

export function leafShader(cfg) {
    const floats = a => a.map(v => v.toFixed(5)).join(', ');
    return FIELD_GLSL + `
const vec4 leafLook = vec4(${floats(cfg.leafLook)});
const vec2 leafCut = vec2(${floats(cfg.leafCut)});
const float leafWarmth = ${cfg.leafWarmth.toFixed(5)};
const float leafGap = ${cfg.leafGap.toFixed(5)};
const float rimLimit = ${cfg.rimLimit.toFixed(5)};
vec3 leafTilt = vec3(0.0);
vec2 leafField(vec3 wp, float px, vec3 blade, float bladePx, float size, float low, float dist) {
    float broad = canopyTone(wp.xz,px,low,dist);
    float ls = max(0.01,leafLook.y*size);
    float w = canopyWeight(bladePx,ls) * (1.0-smoothstep(0.08,0.28,px));
    float accent=0.0;
    if(w>0.0) {
        ivec3 cell = ivec3(floor(blade/ls));
        uint bits = canopyBits(cell.xz,uint(cell.y)+173u);
        accent = w*(float(bits & 7u)/3.5-1.0);
    }
    // Add a vertical breakup band on steep faces without changing the
    // coarse XZ phase. The view-independent detail vanishes before unit LOD.
    float upright = smoothstep(0.08,0.8,1.0-abs(normalize(vNw).y));
    float localWeight = upright * canopyWeight(px,0.42);
    if(localWeight>0.0){
        ivec3 voxel=ivec3(floor(wp/0.24));
        uint h=canopyBits(voxel.xz,uint(voxel.y)+541u);
        float flick=float(h & 15u)/7.5-1.0;
        broad=mix(broad,1.0+0.43*flick,0.55*localWeight);
    }
    float tone = broad * (1.0+leafLook.z*accent);
    leafTilt = leafLook.w * vec3(accent,0.4*accent,-accent);
    float cut = leafCut.x*ls*max(0.0,-accent) +
                leafCut.y*leafLook.x*size*max(0.0,leafGap-broad)*w;
    return vec2(max(canopyFloor,tone),cut);
}
`;
}
export const LEAF_GLSL = leafShader(STAND_DEFAULTS);

// Non-indexed triangles still share positions. For each corner record the altitude
// to the opposite edge only when that edge belongs to a single foliage triangle.
export function rimAltitudes(m) {
    const keys = m.vertices.map(v => v.slice(0,3).map(Math.fround).join(','));
    const counts = new Map(), edges = [], result = new Float32Array(keys.length);
    for (let t=0;t<keys.length;t+=3) {
        if (m.wood[t/3]) continue;
        for (let j=0;j<3;j++) {
            const a=keys[t+(j+1)%3], b=keys[t+(j+2)%3];
            const key = a<b ? a+'|'+b : b+'|'+a;
            edges[t+j]=key;
            counts.set(key,(counts.get(key)||0)+1);
        }
    }
    edges.forEach((key,i)=>{
        if (counts.get(key)!==1) return;
        const t=i-i%3, a=m.vertices[t+(i+1)%3], b=m.vertices[t+(i+2)%3], c=m.vertices[i];
        const x=b[0]-a[0], y=b[1]-a[1], z=b[2]-a[2];
        const u=c[0]-a[0], v=c[1]-a[1], w=c[2]-a[2];
        result[i]=Math.hypot(y*w-z*v,z*u-x*w,x*v-y*u)/Math.max(1e-8,Math.hypot(x,y,z));
    });
    return result;
}

export function smoothFoliage(pos,nor,col,wood,amount) {
    const groups=new Map();
    for(let v=0;v<wood.length;v++) {
        if(wood[v]) continue;
        const i=3*v, key=pos.subarray(i,i+3).join(',');
        if(!groups.has(key)) groups.set(key,[]);
        groups.get(key).push(i);
    }
    for(const ids of groups.values()) {
        if(ids.length<2) continue;
        let x=0,y=0,z=0,tone=0;
        for(const i of ids) { x+=nor[i]; y+=nor[i+1]; z+=nor[i+2]; tone+=col[i]; }
        const length=Math.hypot(x,y,z);
        if(length<1e-5) continue;
        for(const i of ids) {
            const a=(1-amount)*nor[i]+amount*x/length;
            const b=(1-amount)*nor[i+1]+amount*y/length;
            const c=(1-amount)*nor[i+2]+amount*z/length;
            const d=Math.hypot(a,b,c);
            if(d>1e-5) nor.set([a/d,b/d,c/d],i);
            col.fill(col[i]+amount*(tone/ids.length-col[i]),i,i+3);
        }
    }
}

// forest.js's fHash / fRand, bit for bit
function fRand(ci, cj, salt) {
    let h = (Math.imul(ci, 0x9E3779B1) ^ Math.imul(cj, 0x85EBCA77) ^ Math.imul(salt, 0xC2B2AE3D)) >>> 0;
    h ^= h >>> 15; h = Math.imul(h, 0x2C1B3C6D) >>> 0; h ^= h >>> 12; h = Math.imul(h, 0x297A2D39) >>> 0; h ^= h >>> 15;
    return (h >>> 0) / 4294967296;
}

export function createStand({ renderer, shared, crownCommon, ring, sunDir, kinds, nearMeters, group, closed = null, overrides = {} }) {
    const cfg = { ...STAND_DEFAULTS, ...overrides };
    const G = cfg.cells, s = ring.spacing, salt = ring.salt;

    // --- the crowns of the cells round the viewer, from crownAt() ---
    const target = new THREE.WebGLRenderTarget(G, G, { type: THREE.FloatType, format: THREE.RGBAFormat, depthBuffer: false,
        minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter });
    const passUniforms = { ...shared, cellOrigin: { value: new THREE.Vector2() }, sel: { value: 0 },
        ringP: { value: new THREE.Vector4(s, salt, 0, 1) } };
    const passMat = new THREE.ShaderMaterial({
        uniforms: passUniforms, depthTest: false, depthWrite: false,
        vertexShader: 'void main() { gl_Position = vec4(position.xy, 0.0, 1.0); }',
        fragmentShader: crownCommon + `
uniform vec2 cellOrigin;
uniform vec4 ringP;
uniform int sel;
void main() {
    vec2 cell = cellOrigin + floor(gl_FragCoord.xy);
    Crown c = crownAt(cell, ringP, vec4(-2.0, -1.0, 1e9, 2e9), vec2(0.0));
    gl_FragColor = sel == 0 ? vec4(c.xz, c.base, c.height) : sel == 1 ? vec4(c.grow, c.kind, c.light.g, c.light.b) : vec4(c.tint.rgb, c.cover);
}`,
    });
    const passScene = new THREE.Scene(), passCam = new THREE.Camera();
    const tri = new THREE.Mesh(new THREE.BufferGeometry().setAttribute('position', new THREE.Float32BufferAttribute([-1, -1, 0, 3, -1, 0, -1, 3, 0], 3)), passMat);
    tri.frustumCulled = false;
    passScene.add(tri);
    const buf = [0, 1, 2].map(() => new Float32Array(G * G * 4));

    // --- the meshes: per kind, cfg.seeds trees of the generator ---
    // The forest's one rule of colour and light (forest.js's triangle crowns: the same lines): the bake's colour of
    // the kind at the spot, a level per tree, darker toward the underside (here: the generator's shading of each
    // corner, brought into that range); the scene's sun and sky on the triangle's flat facing, times the bake's sun
    // and sky light at the spot; brighter looking down-sun; sun through the leaves looking up-sun.
    const foliage = leafShader(cfg);
    const uniforms = { canopySeam: shared.canopySeam, canopyCalm: shared.canopyCalm, blockCrown: shared.blockCrown, canopyLook: shared.canopyLook, sunDir: shared.sunDir, sunTint: shared.sunTint, translucency: shared.translucency, hotspot: shared.hotspot,
        skyFloor: shared.skyFloor, trunkColor: shared.trunkColor, underShade: shared.underShade,
        standShade: { value: new THREE.Vector2(...cfg.shadeRange) }, pixelAt: shared.pixelAt, pixelPx: shared.pixelPx, pxPerRad: shared.pxPerRad, lowerMeters: shared.lowerMeters, leafFull: { value: cfg.leafFullMeters } };
    const material = new THREE.MeshLambertMaterial({ vertexColors: true, side: THREE.DoubleSide });
    material.onBeforeCompile = (sh) => {
        Object.assign(sh.uniforms, uniforms);
        sh.vertexShader = sh.vertexShader
            .replace('#include <common>', '#include <common>\nattribute float wood, card;\nattribute vec4 aLeaf;\nattribute vec3 aRim;\nvarying vec3 vWpL, vBlade, vRim;\nvarying float vLeaf, vInR;\nattribute vec4 aMid;\nattribute vec3 aBary;\nuniform vec3 pixelAt, pixelPx;\nuniform float leafFull;\nuniform vec2 lowerMeters;\nuniform float pxPerRad;\nvarying vec3 vBary;\nvarying float vPix;\nattribute vec3 aTint;\nattribute vec2 aLight;\n' +
                'uniform vec3 trunkColor;\nuniform float underShade;\nuniform vec2 standShade;\nvarying vec3 vNw, vF;\nvarying vec2 vLight;\nvarying float vKind;\n')
            .replace('#include <color_vertex>', '#include <color_vertex>\n' +
                '{ float f = clamp((color.r - standShade.x) / (standShade.y - standShade.x), 0.0, 1.0);\n' +
                '  vColor.rgb = wood > 0.5 ? trunkColor : aTint * mix(1.0 - 2.0 * underShade, 1.0, f);\n' +
                '  vKind = wood; vLight = aLight;\n' +
                '  vNw = normalize(mat3(instanceMatrix) * normal);\n' +
                '  if (card > 0.5) vNw = normalize(vec3(cameraPosition.x - instanceMatrix[3].x, 1e-5, cameraPosition.z - instanceMatrix[3].z));\n' +
                '  vF = normalize(cameraPosition - (modelMatrix * instanceMatrix * vec4(position, 1.0)).xyz); }');
        // In pixels with distance, as the rest of the foliage (forest.js PIXEL_GLSL): a leaf triangle is drawn in whole
        // blocks of 2, 4, 8 pixels (a block is in if its middle is), and grown about its middle by about a block so a
        // small triangle keeps its share of the picture and does not thin out.
        sh.vertexShader = sh.vertexShader.replace('#include <begin_vertex>', '#include <begin_vertex>\n' +
            'vBary = aBary; vPix = 1.0; vLeaf = aLeaf.w; vInR = max(aMid.w,0.0) * length(instanceMatrix[0].xyz);\n' +
            'if (wood < 0.5) {\n' +
            '  float depthV = distance(cameraPosition, instanceMatrix[3].xyz);\n' +
            '  vPix = depthV < leafFull ? 1.0 : depthV < pixelAt.y ? pixelPx.x : depthV < pixelAt.z ? pixelPx.y : pixelPx.z;   // (leaves: 2 pixels from leafFull m on)\n' +
            '  if (vPix > 1.5) {\n' +
            '    float inPx = abs(aMid.w) * length(instanceMatrix[0].xyz) * pxPerRad / depthV;\n' +
            '    float sc = min(1.0 + 0.5 * vPix / max(inPx, 0.5), 2.0);\n' +
            '    transformed = aMid.xyz + sc * (transformed - aMid.xyz);\n' +
            '    vBary = vec3(1.0 / 3.0) + sc * (vBary - 1.0 / 3.0);\n' +
            '  }\n}\nvWpL = (modelMatrix * instanceMatrix * vec4(transformed, 1.0)).xyz;\n' +
            'float treeScale = length(instanceMatrix[0].xyz);\n' +
            'vBlade = aLeaf.xyz * treeScale + instanceMatrix[3].xyz;\n' +
            'vRim = mix(vec3(1e4), aRim * treeScale * vBary, greaterThan(aRim, vec3(0.0)));');
        // the trunk of the coarser levels is a card (the generator's: its first two triangles) turned to the viewer
        sh.vertexShader = sh.vertexShader.replace('#include <project_vertex>', '#include <project_vertex>\n' +
            'if (card > 0.5) {\n' +
            '  vec3 base = (modelMatrix * instanceMatrix * vec4(0.0, position.y, 0.0, 1.0)).xyz;\n' +
            '  vec3 right = normalize(vec3(cameraPosition.z - base.z, 0.0, base.x - cameraPosition.x) + vec3(1e-6, 0.0, 0.0));\n' +
            '  mvPosition = viewMatrix * vec4(base + right * position.x * length(instanceMatrix[0].xyz), 1.0);\n' +
            '  gl_Position = projectionMatrix * mvPosition;\n' +
            // (a tree loses its bottom before its top: the trunk goes at the tree's own distance in lowerMeters)
            '  float hT = fract(dot(instanceMatrix[3].xz, vec2(0.3183, 0.7071)) * 43.7);\n' +
            '  if (distance(cameraPosition.xz, instanceMatrix[3].xz) > mix(lowerMeters.x, lowerMeters.y, hT)) gl_Position = vec4(2.0, 2.0, 2.0, 1.0);\n}');
        sh.fragmentShader = sh.fragmentShader
            .replace('#include <common>', '#include <common>\nuniform float translucency, hotspot, skyFloor;\nuniform vec3 sunDir, sunTint;\nvarying vec3 vNw, vF, vBary, vWpL, vBlade, vRim;\nvarying vec2 vLight;\nvarying float vKind, vPix, vLeaf, vInR;\n' + foliage)
            .replace('#include <color_fragment>', '#include <color_fragment>\n' +
                'if (vPix > 1.5) {\n' +
                '  vec2 po = (floor(gl_FragCoord.xy / vPix) + 0.5) * vPix - gl_FragCoord.xy;\n' +
                '  vec3 pb = vBary + dFdx(vBary) * po.x + dFdy(vBary) * po.y;\n' +
                '  if (min(pb.x, min(pb.y, pb.z)) < 0.0) discard;\n}\n' +
                // the leaves: tone and facing by the clump and the leaf here; the triangle's edge cut back raggedly by them
                'if (vKind < 0.5) {\n' +
                '  float px = max(1e-5,min(length(dFdx(vWpL)), length(dFdy(vWpL))));\n' +
                '  float bp = max(length(dFdx(vBlade)), length(dFdy(vBlade)));\n' +
                '  vec2 lf = leafField(vWpL, px, vBlade, bp, vLeaf, 1.0-abs(normalize(vF).y), 1.0/gl_FragCoord.w);\n' +
                '  if (min(vRim.x, min(vRim.y, vRim.z)) < min(lf.y, rimLimit * vInR)) discard;\n' +
                '  diffuseColor.rgb *= lf.x * (1.0 + vec3(1.0,0.0,-0.7) * leafWarmth * (lf.x-1.0));\n}')
            .replace('#include <normal_fragment_maps>', '#include <normal_fragment_maps>\nnormal = normalize((viewMatrix * vec4(normalize(vNw) + leafTilt, 0.0)).xyz);')
            .replace('#include <lights_fragment_end>', '#include <lights_fragment_end>\n' +
                'reflectedLight.directDiffuse *= vLight.y * (1.0 + hotspot * pow(max(0.0, dot(vF, sunDir)), 6.0));\n' +
                'reflectedLight.indirectDiffuse *= max(vLight.x, skyFloor);\n' +
                'if (vKind < 0.5) reflectedLight.directDiffuse += diffuseColor.rgb * sunTint * translucency * vLight.y *\n' +
                '    pow(max(0.0, dot(-vF, sunDir)), 4.0) * (1.0 - clamp(dot(normalize(vNw), vF), 0.0, 1.0));');
    };
    material.customProgramCacheKey = () => 'forest-stand-pixel-v3:' + foliage;

    const lin = (v) => Math.pow(v / 255, 2.2);
    const variants = [];   // [kind index in the bake's types][level][seed] -> { mesh, height, tint, light }
    kinds.forEach((name, typeIndex) => {
        if (!T.kinds.includes(name)) return;
        variants[typeIndex] = cfg.levels.map(() => []);
        cfg.levels.forEach((level, L) => { for (let q = 0; q < cfg.seeds; q++) {
            const per = cfg.perMesh[L];
            const m = T.generate(name, cfg.firstSeed + q, level);
            const rim = rimAltitudes(m), edge = new Float32Array(m.vertices.length * 3);
            const profile = new Float32Array(m.vertices.length * 4);
            const axes = cfg.leafAxes[name] || [1,1,1];
            const n = m.vertices.length, pos = new Float32Array(n * 3), col = new Float32Array(n * 3), nor = new Float32Array(n * 3), wood = new Float32Array(n), card = new Float32Array(n), mid = new Float32Array(n * 4), bary = new Float32Array(n * 3);
            for (let t = 0; t < n; t += 3) {
                const [a, b, c] = [m.vertices[t], m.vertices[t + 1], m.vertices[t + 2]];
                const ux = b[0] - a[0], uy = b[1] - a[1], uz = b[2] - a[2], vx = c[0] - a[0], vy = c[1] - a[1], vz = c[2] - a[2];
                let nx = uy * vz - uz * vy, ny = uz * vx - ux * vz, nz = ux * vy - uy * vx;
                const len = Math.hypot(nx, ny, nz) || 1;
                // (the triangles are open and two-sided: the facing that counts is the one away from the tree's axis)
                const mx = (a[0] + b[0] + c[0]) / 3, mz = (a[2] + b[2] + c[2]) / 3;
                const flip = (nx * mx + nz * mz + ny * 0.35 * len) < 0 ? -1 : 1;
                nx *= flip / len; ny *= flip / len; nz *= flip / len;
                const isWood = m.wood[t / 3];
                // (for the pixels: the triangle's middle and the radius of the circle inside it)
                const e1 = Math.hypot(ux, uy, uz), e2 = Math.hypot(vx, vy, vz), e3 = Math.hypot(c[0] - b[0], c[1] - b[1], c[2] - b[2]);
                const inR = len / Math.max(e1 + e2 + e3, 1e-6);
                for (let e = 0; e < 3; e++) {
                    const o4 = (t + e) * 4;
                    edge.set(rim.subarray(t,t+3), (t+e)*3);
                    // Palm streaks cross the shaft of each frond. Distance along it
                    // is continuous across the two triangles that share its elbow.
                    const [x,y,z]=m.vertices[t+e];
                    const radial=Math.hypot(x,z);
                    const palm=name==='palm';
                    profile.set([(palm?radial:x)*axes[0],y*axes[1],z*axes[2],cfg.leafSize[name] || 1],o4);
                    mid[o4] = (a[0] + b[0] + c[0]) / 3; mid[o4 + 1] = (a[1] + b[1] + c[1]) / 3; mid[o4 + 2] = (a[2] + b[2] + c[2]) / 3; mid[o4 + 3] = palm && !isWood && radial < cfg.palmBase*m.height ? -inR : inR;
                    bary[(t + e) * 3 + e] = 1;
                }
                for (let e = 0; e < 3; e++) {
                    const v = m.vertices[t + e], o = (t + e) * 3;
                    pos[o] = v[0]; pos[o + 1] = v[1]; pos[o + 2] = v[2];
                    nor[o] = nx; nor[o + 1] = ny; nor[o + 2] = nz;
                    if (isWood) col[o] = col[o + 1] = col[o + 2] = 1;
                    else col[o] = col[o + 1] = col[o + 2] = v[6];   // the generator's shading of this corner (x the spot's colour: aTint)
                    wood[t + e] = isWood ? 1 : 0;
                    if (m.card && t + e >= m.card.first && t + e < m.card.first + m.card.count) card[t + e] = 1;
                }
            }
            // Normals and corner tone both vary per face in the source. Blend
            // coincident leaf corners only. Keep bark and independent lobes separate.
            smoothFoliage(pos,nor,col,wood,cfg.crownSmooth);
            const g = new THREE.BufferGeometry();
            g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
            g.setAttribute('normal', new THREE.BufferAttribute(nor, 3));
            g.setAttribute('color', new THREE.BufferAttribute(col, 3));
            g.setAttribute('wood', new THREE.BufferAttribute(wood, 1));
            g.setAttribute('card', new THREE.BufferAttribute(card, 1));
            g.setAttribute('aLeaf', new THREE.BufferAttribute(profile,4));
            g.setAttribute('aRim', new THREE.BufferAttribute(edge,3));
            g.setAttribute('aMid', new THREE.BufferAttribute(mid, 4));
            g.setAttribute('aBary', new THREE.BufferAttribute(bary, 3));
            const tint = new THREE.InstancedBufferAttribute(new Float32Array(per * 3), 3);
            const light = new THREE.InstancedBufferAttribute(new Float32Array(per * 2), 2);
            g.setAttribute('aTint', tint); g.setAttribute('aLight', light);
            const mesh = new THREE.InstancedMesh(g, material, per);
            mesh.count = 0;
            mesh.frustumCulled = false;
            mesh.matrixAutoUpdate = false;
            group.add(mesh);
            variants[typeIndex][L][q] = { mesh, height: m.height, tint, light, triangles: m.triangles, per };
        } });
    });

    const all = variants.flat(2).filter(Boolean);
    let lastI = null, lastJ = null, trees = 0, triangles = 0;
    const mat = new THREE.Matrix4(), quat = new THREE.Quaternion(), up = new THREE.Vector3(0, 1, 0), pos3 = new THREE.Vector3(), scl = new THREE.Vector3();
    function refresh(ci, cj, camera) {
        passUniforms.cellOrigin.value.set(ci, cj);
        const keep = renderer.getRenderTarget();
        for (let k = 0; k < 3; k++) {
            passUniforms.sel.value = k;
            renderer.setRenderTarget(target);
            renderer.render(passScene, passCam);
            renderer.readRenderTargetPixels(target, 0, 0, G, G, buf[k]);
        }
        renderer.setRenderTarget(keep);
        for (const v of all) v.mesh.count = 0;
        trees = 0; triangles = 0;
        const [A, B, C] = buf;
        for (let j = 0; j < G; j++) for (let i = 0; i < G; i++) {
            const o = (j * G + i) * 4;
            if (!(B[o] > 0)) continue;
            const byLevel = variants[Math.round(B[o + 1])];
            if (!byLevel) continue;
            const x = A[o], z = A[o + 1], cellI = ci + i, cellJ = cj + j;
            // (the far shape of this tree is cut inside the same distance: forest.js nearCut)
            // its level: by its distance, each band's handover at the tree's own point in it (one hash for all bands)
            const h = fRand(cellI, cellJ, salt + 7), dist = Math.hypot(x - camera.position.x, z - camera.position.z);
            // (in closed forest the canopy units take over early: forest.js units)
            if (closed && C[o + 3] >= closed.cover && dist >= closed.meters[0] + (closed.meters[1] - closed.meters[0]) * h) continue;
            let L = 0;
            while (L < nearMeters.length && dist >= nearMeters[L][0] + (nearMeters[L][1] - nearMeters[L][0]) * h) L++;
            if (L >= nearMeters.length) continue;
            const list = byLevel[L];
            const v = list[Math.floor(fRand(cellI, cellJ, salt + 41) * list.length) % list.length];
            const n = v.mesh.count;
            if (n >= v.per) continue;
            const sc = A[o + 3] / v.height;
            quat.setFromAxisAngle(up, 6.2832 * fRand(cellI, cellJ, salt + 42));
            mat.compose(pos3.set(x, A[o + 2], z), quat, scl.set(sc, sc, sc));
            v.mesh.setMatrixAt(n, mat);
            const jit = 1 + 0.25 * (fRand(cellI, cellJ, salt + 5) - 0.5);
            v.tint.setXYZ(n, Math.pow(C[o], 2.2) * jit, Math.pow(C[o + 1], 2.2) * jit, Math.pow(C[o + 2], 2.2) * jit);
            v.light.setXY(n, B[o + 2], B[o + 3]);
            v.mesh.count = n + 1;
            trees++; triangles += v.triangles;
        }
        for (const v of all) {
            v.mesh.instanceMatrix.needsUpdate = true; v.tint.needsUpdate = true; v.light.needsUpdate = true;
        }
    }
    return {
        // (before the frame is drawn: the crowns' picture is its own small drawing)
        update(camera) {
            // a refresh when the viewer has moved a quarter of the handover band (trees switch level at their own distance)
            const step = Math.max(s, (nearMeters[0][1] - nearMeters[0][0]) / 4);
            const qi = Math.floor(camera.position.x / step), qj = Math.floor(camera.position.z / step);
            if (qi === lastI && qj === lastJ) return;
            lastI = qi; lastJ = qj;
            refresh(Math.floor(camera.position.x / s) - G / 2, Math.floor(camera.position.z / s) - G / 2, camera);
        },
        get stats() { return { trees, triangles }; },
        meshes: all.map(v => v.mesh),
    };
}
