# Grove • seeded island trees

Open Grove-seeded.html offline. The default is pine, seed 42. Drag to orbit, scroll to zoom and double-click to reset. Select **canopy** for a broad overstory specimen. Select **All forms** to let each seed choose. **Forest** plants a square patch. **Mixed** adds companions. Use Overhead to see the gaps and Side to inspect stems. Cover and Variation activate Forest. Width applies to both views.

**Try a closed canopy.** Select Laurel, All forms, Forest, 94% Cover, 84% Variation, 100% Width. Compare draws exactly the same placements at three resolutions. The percentages measure foliage over the square plot, excluding overhang outside its edges. The stand, slope and ridge geometry is independent. Equal cover does not guarantee identical gaps. The nearest hero level remains separate.

## Files

- trees.js is the standalone generator and camera-facing transform. canopy.js handles patch placement and coverage. export.js writes binary glTF. These three modules have no package dependencies.
- meshes contains four sample seeds per family and distance, with counts and heights in inventory.csv. patches contains three example plots with recipes and GLBs at all distances. The HTML viewer embeds the modules and needs no server.
- Save GLB exports the selected level. Compare exports Stand. Save recipe preserves the seed and parameters plus all forest transforms and distance corrections. Replay with `node patches.cjs path/to/recipe.json` from this directory. All three levels are written to patches/replayed_*.glb.
- `node build.cjs 42 4 meshes` rebuilds the viewer and individual samples. Change the arguments for another starting seed, count and destination. `node patches.cjs` rebuilds example plots. `node test.cjs` exercises 150 seeds × seven families × three levels and writes cover.json. Run in the package directory with Node 18 or newer.

## Geometry and variation

Each tree has a nonnegative 32-bit seed. Height, width, habit, bark girth, crown depth, lean, azimuth and leaf tint are shared across levels. Geometry varies by family. Canopy form gives laurel and thermophile five stand crown masses instead of three. Pine uses a green terminal leader and lower skirts. Its brown stem ends at 56.5% of height. The open, two-sided triangles use vertex colors with no textures. The viewer uses unlit sRGB interpolation and adds simple ground shadows. GLBs contain linear COLOR_0. Their appearance depends on the importing material and lighting.

| Family | Stand | Slope | Ridge |
|---|---:|---:|---:|
| Laurel and thermophile | 51 or 61 | 20 or 23 | 8 |
| Heath | 50 | 17 | 8 |
| Pine | 52 | 19 | 10 |
| Palm | 48 | 18 | 10 |
| Willow | 57 | 18 | 10 |
| Mangrove | 58 | 22 | 10 |

## Runtime

```js
const T = require('./trees.js')
const C = require('./canopy.js')
const tree = T.generate('pine', 42, 'ridge', {habit:'canopy', width:1.1})
const patch = C.build({kind:'laurel', seed:42, cover:.94, variation:.84, mixed:true})
for (const t of patch.trees) {
  const mesh = T.generate(t.kind, t.seed, 'slope', t)
  // Place at (t.x, 0, t.z), using uniform scale t.size and yaw t.yaw in radians.
}
```

Use Y up, metres, and a ground pivot. Each vertex is [x,y,z,r,g,b] with sRGB channels from 0 to 255. Triples form independent triangles. wood is a per-triangle boolean. Habit accepts column, sheltered, mature, spreading, windswept, emergent or canopy. Omit it for automatic selection. Width 0.7–1.7 is the tested UI range. A fixed habit still permits seed variation. Variation controls the mixture of habits and local scale differences.

**Camera-facing wood.** Stand uses a tapered triangular trunk. Slope and Ridge have a rectangular trunk at local Z=0, centered at X=0. Its first six vertices are two triangles. mesh.card and GLB node extras.card identify this range. Ordinary GLB viewers show a static rectangle. In the game, update just these vertices in a vertex shader or use the supplied CPU reference. For a camera at (cx,cy,cz) and instance at (x,0,z) use:

```js
const cameraYaw = Math.atan2(cx-x, cz-z)
const offsets = T.orient(tree, instanceYaw, cameraYaw)
```

The result contains world-oriented offsets. Apply uniform scale and translation once. The CPU routine rotates the crown separately. For a shader, replace the card's horizontal offset with localX times normalize(vec3(cz-z,0,x-cx)). Keep Y and skip instance yaw for the card only. Use camera right when directly overhead. Mark the card before an importer reorders vertices. For an orthographic camera use a shared view direction. At vertical angles a vertical card naturally projects edge-on. The supplied viewer implements this path. A static GLB cannot follow a camera on its own.

**Forest construction.** Centers favor gaps and enforce minimum separation relative to crown size. The generator stamps projected foliage triangles into a 128 × 128 grid. It adjusts the horizontal spread at the two coarser levels to approach the stand coverage while preserving seed, center and height. A patch is limited to 650 trees and 3,500 placement attempts. Check measured values when dense, narrow forms miss a target. The plot side defaults to six nominal tree heights. The viewer centers the plot and the GLB subtracts half the side length from each horizontal coordinate. For a larger world, use shared border placements across neighboring tiles. No terrain, collision or habitat suitability model is included. Example exports prioritize inspection, one mesh per tree. Batch or instance a seed palette in production.
## Photographic studies

The island is interpreted through Macaronesian references for five forms, with separate waterside analogues for the last two. These are visual families, not a claim that all seven grow together. Photographs are linked for study and are not embedded in the assets.

- [Garajonay forest interior](https://content-viajes.nationalgeographic.com.es/medio/2025/05/16/garajonay-05_86b82acb_250516132618_1200x799.webp) — The rising stems split before meeting the canopy. Preserve a visible fork until Ridge.

- [Madeira mountain heath](https://santanamadeirabiosfera.pt/images/Conhecer/Natureza/Flora/Urzal_Macico_Montanhoso_Central.jpg) — Use a short base with several uneven upright leaders. Keep two peaks even on the horizon.

- [Canary pine](https://dingyiyi0226.github.io/geoguessr-note/docs/vegetation/mediterranean-pine/canary-island-pine.png) — Show daylight around a tall clear stem and separate the branch tiers. Side sprays break the regular outline on Stand.

- [Wind-shaped island woodland](https://www.leggotenerife.com/wp-content/uploads/2025/05/24172196104_a701b57f77_o.jpg) — Treat the thermophile category as a dry woodland form. Push the crown off center and flatten the branches into shelves. Align nearby trees with the same prevailing wind.

- [La Gomera palms](https://images.squarespace-cdn.com/content/v1/54e55ad3e4b00ee51f3bb1c9/1569908645095-DDI6FMV04HWCCSU4EGG6/Canary%2BIsland%2Bdate%2Bpalms%2Bon%2Bthe%2BLa%2BGomera%2Bin%2Ba%2Bterraced%2Bagricultural%2Bvalley) — Outer fronds bend below the central spear. Give the bend priority over individual leaflets.

- [Weeping willow](https://www.anamurnaturel.com/idea/ez/20/myassets/products/346/salim-sogut-fidani.jpg?revision=1697143329) — Open slits between hanging groups and vary their lengths. Preserve a scalloped hem on Ridge.

- [Red mangrove](https://images.ctfassets.net/rxqefefl3t5b/3VMEOwYhWRtk0Ki5kb2v6C/7d8468a1e3c4f6139dc3f5f5d9030074/GettyImages-171574670.jpg?fl=progressive&q=80) — Keep the open space under the crown. Four bent props become three braced legs and finally three strokes. Place the ground pivot close to the waterline.

- [Garajonay canopy from above](https://gomeraverde.es/upload/images/11_2023/6958_00.jpg) — Use shoulders and dark seams between neighboring crown masses. Vary the rotation and height of adjacent laurels.
