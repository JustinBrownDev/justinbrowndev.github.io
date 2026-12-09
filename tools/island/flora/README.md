# Volcanic island flora corpus 0.2

Standalone ecological and procedural model library for a fictional tropical volcanic island, roughly 1,100 km², summit 4,000 m. This supersedes v0.1, rather than supplementing it. All geometry is original procedural, stylized, vertex-coloured, texture-free, in metres with Y up.

## What is in this package

- `flora.json`: 170 canonical species-inspired records and functional guilds; 47 retained canonical v0.1 records, 123 additions. The former `cloud_ohia` ID is an ecotype of `ohia_lehua`. Unspecified original genera have explicit exemplar taxa in place of genus placeholders; original names are retained in `originalTaxon` where changed. Two cryptogam entries intentionally represent guilds rather than biological species.
- `communities.json`: 40 ecological stand types, 131 strata, 602 species/stratum memberships. Per-member relative weights sum to 1 within each layer; the same biological species can occur as a juvenile and adult in different layers. Membership lists reference canonical IDs, not separate plant records. Each stand has approximate far-view height, cover, colour, and patch-size priors derived from its constituent plants.
- `associations.json`: 23 contextual relationships and 16 microsite rules; includes competition, facilitation, shade, disturbance and attachment conditions.
- `soil-profiles.json`: 17 substrates with relative nutrient availability, pH, depth, drainage, storage and illustrative mechanical priors.
- `succession.json`: seven qualitative candidate pathways, explicitly not a universal vegetation clock.
- `sources.json` and `benchmarks.json`: 32 research and reference sources plus eight separately tagged empirical field/experimental reference points. The community compositions are curated from habitat descriptions and analogues, not a digitized plot database.
- `geometry-core.mjs`: deterministic mesh-buffer generators for 25 forms; four LODs plus optional subterranean root geometry; supports explicit ecotypes. No runtime dependency on Three.js for raw geometry or GLB export.
- `geometry.mjs`: thin Three.js BufferGeometry and InstancedMesh convenience adapters; no host integration.
- `ecology.mjs` and `community.mjs`: pure catalog-query and illustrative root-cohesion helpers, not a climate, erosion, population, or placement engine.
- `export-models.mjs`: recreates the companion GLB library. `node export-models.mjs ./models` writes one fixed-seed specimen at each of four LODs for each taxon and three ʻōhiʻa ecotypes, 692 total. `manifest.json` in the model archive lists exact paths, triangle counts, bounds and seeds.
- `test.mjs`, `validation.json`, `specimen-preview.png`: automated checks and a CPU contact sheet rendered from 16 actual exported GLBs. Each image is independently framed; specimen heights are not on a common visual scale.

## Canonical data and v0.1 changes

Use `id` as the stable biological/guild key. `taxon` names are unique in this snapshot, not a fully synonym-resolved taxonomic authority. `ecotypes` modify size/crown form without creating a biological duplicate. The original cloud ʻōhiʻa is available by selecting `ecotype: 'cloud_ohia'` on `ohia_lehua`. The former generic `loulu`, `lobeliad`, `stream_sedge`, `epiphytic_fern`, and `seagrass` IDs resolve to chosen exemplar species; their initial names remain recorded in `originalTaxon`. Native status is not asserted for the fictional island. Hawaiian and Mascarene flora are separate geographic analogues, with Indo-Pacific tidal and marine analogues; their combined use is a worldbuilding decision, not a real island restoration prescription. Analog preference can be used to favor coherent regional stands. Co-occurrence does not imply that every pair has been directly observed in the same plot.

The previous `tiles.mjs` integration helper is intentionally not carried over. This release focuses on the corpus, geometry, and reusable data. No scene streaming, rendering scheduler, terrain engine, or erosion-engine changes are included.

## Ecology record schema

Each record includes a growth form, adult reference height and crown diameter (design values), broad environmental niche, soil associations, salinity/waterlogging and relative light tolerances, resource demand indices N/P/K, possible conditional N fixation, root architecture and depth/radius/area-ratio/tensile/decay priors, morphology, foliage palette, functional traits, density unit, source IDs and memberships. Bounds are soft habitat-model windows and NOT verified physiological limits. `minRootableDepthM` is an establishment prior, independent of potential adult root depth. Roots are limited by actual rootable soil depth. `root.surfaceRAR` describes an occupied root-zone area; it is not the RAR of every entire landscape cell. Do not sum raw RAR or full root strength for each individual. `mixedRootCohesionKPa` provides a bounded illustrative mixture, not a geotechnical failure model. Rootless lichens and mosses have zero structural root reinforcement; epiphytes have no soil-root reinforcement. Ground-cover effects such as shielding rainfall, drag and sediment trapping remain separate from root cohesion.

`nutrition.demandIndex01` is a dimensionless modeling index, not kg/ha or measured tissue chemistry. K, nutrient demand, root dimensions, root mechanical strength, pH ranges, density windows, light limits and canopy dimensions generally require independent calibration. Root traits from GRooT/FRED are potential future calibration resources, not imported species measurements. Seagrass bottom-light thresholds are rounded modeling priors guided by the regional light/depth review; real tolerance depends on acclimation and duration. The Hawaiian chronosequence evidence supports a possible shift from N to P limitation, not a universal age-dependent fertility curve.

## Community composition and density

Community entries have a domain (terrestrial, intertidal, salt_edge or marine), elevation and precipitation windows, substrate whitelist, site-variable windows, layers, analog preference, evidence sources and structural priors. Use domain and substrate as gates; compare soft continuous niche ranges. Missing site variables are not equivalent to zero. `rankCommunities` defaults to excluding candidates with missing community-window inputs; `allowIncomplete: true` returns provisional candidates with missing fields identified. `standPalette` filters members by their own habitat and host constraints and returns warnings for empty or low-diversity layers. It does not create placements. Use explicit environmental inputs for reliable filtering. Clonal ground patches are not counted as individual genetic organisms.

Layer units:

| Unit | Meaning |
|---|---|
| `stems_per_ha` | mature-equivalent woody/tree-fern placement units per hectare; not a census including every seedling |
| `clumps_per_ha` | shrub/tussock/clonal-clump placement units per hectare |
| `individuals_per_ha` | rooted climber units per hectare |
| `fractional_cover` | projected cover of that particular layer, between 0 and 1; weights are shares of the cover target |
| `fraction_of_eligible_hosts` | occupied fraction of eligible bark/deadwood hosts; weights specify patch composition |

For count layers, a species' expected stand density equals layer budget × normalized member weight. For cover layers, use a species' share of layer cover; divide by local footprint only if converting to visual patch counts, and account for overlap. The same taxon may occur in distinct strata with distinct size classes; do not generate the same individual twice. Cover of different strata overlaps: total top-view cover is not the sum. The `landscapeLOD` fields estimate per-layer cover from mature-equivalent stem density and crown area via a simple Poisson footprint approximation. They are not observed LAI or measured canopy cover. Field anchors in `benchmarks.json` preserve measurement cutoffs because e.g. total stems above 1.33 m is not directly comparable to mature canopy stocking.

Dominants retain higher weights. `minEffectiveSpeciesAtStandScale` is a soft inverse-Simpson diversity target at about one hectare, not a quota for every local tile. Mangrove bands, clonal meadows, fern mats, new lava and exposed alpine rock can naturally have low local richness. Avoid forced uniform mixtures and fake diversity where habitat filters leave only one species. Use the `spatialPattern`, correlation lengths, preferred microsites and relationships to create patches and layered cohabitation, not independently distributed white-noise trees. Do not fill the active surf, bare reef, permanent snow, active lava or scoured channels with ordinary terrestrial plants. Old north vs. young south is represented through substrate age, rootable depth, relief, deposition, moisture and disturbance rather than hardcoded compass sectors.

## Geometry and scale

Generate with `plantMeshData(plant, { seed: 11, lod: 0, showRoots: false, soilDepthM: 1, ecotype: undefined })` (in `geometry-core.mjs`), returning typed arrays `position`, `normal`, `color`, bounds, and triangle count. Color arrays are linear sRGB. `plantGeometry` in `geometry.mjs` wraps those arrays in Three.js BufferGeometry. `makeBatch` accepts external cached geometry/material and per-instance transforms. Stable canonical seed plus variant/age scale can be used to produce repeatable individuals. Prototype count recommendation is eight seed variants per taxon, rather than a unique full mesh per tree. No texture, rig or wind shader is supplied. The crown shapes, leaves, flower forms and roots are stylized approximations; they are not botanically exact close-up scans. Underground roots can be inspected at requested soil depth; are not baked into standard GLBs.

| LOD | Meaning | Tested triangles across canonical records (seed 11) |
|---|---|---|
| 0 | Detailed branching, small subcrowns, leaves, flowers, exposed roots | 288–43,776 |
| 1 | Reduced branches and leaf clusters | 96–3,280 |
| 2 | Low-poly plant silhouette | 28–296 |
| 3 | Minimal crown/tuft primitive | 8–22 |
| 4 | Aggregate strata, surface reflectance, cover and height from community data; no per-plant geometry | not applicable |

`chooseLOD` uses projected pixel height and optional hysteresis; LOD 4 is a data representation, not an individual mesh. Approximate example thresholds are 180 / 45 / 8 / 1.5 projected pixels. A real engine must batch/cache near- and mid-range geometry, group far cover, and enforce its own draw/triangle/memory budgets. Millions of biological individuals are represented by density and cover rather than all being drawn. No million-instance performance benchmark was performed.

## Verification and limits

Run `node test.mjs` in Node.js 22+ (JSON module imports use import attributes). All 680 canonical mesh/LOD combinations passed generation, deterministic same-seed, finite-buffer, attribute-length, color range and non-increasing triangle-count tests. Optional underground root meshes were generated for each of 170 entries at 0.25 m soil depth; three ʻōhiʻa ecotypes passed geometry tests. Community member references, sources, uniqueness, layer weights, soil/elevation/rain-window overlap and representative midpoint habitat queries were tested. All 40 representative midpoint queries retained at least one member per layer using a compatible substrate, explicit site windows and illustrative layer light. This does not prove every possible microhabitat or species association is valid. GLB headers, accessors, byte lengths and manifest entries checked for all 692 files; 16 models loaded in trimesh and rendered into a contact sheet. Geometry generation and GLB export do not require Three.js. npm network DNS failed, so the actual Three.js adapter could not be executed in the build environment; it received syntax checks only. No full Khronos validator, real-time frame benchmark, scientific species-by-species calibration, or actual host integration was performed.
