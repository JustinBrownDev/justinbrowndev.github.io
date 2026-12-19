# Flora: the tree suite

**2026-12-19, last: the trees in full (48,000 triangles, `stand.js` close) are off by default** (Justin's word; `home/main.js`). The nearest trees are the stand's 4,800. `?close=16` draws them again. Where the text below says 2 or 16 nearest in full, that is now only with `?close=N`. Pushed with this.

State on 2026-12-19 (sixth pass: colours, blending and the measure of popping, "Colours, blending, popping: the first pass"; not pushed. Fifth pass: the shrubs and the ground layer are drawn in the island and the ground's colour
follows the plants' levels, "The layers in the island, and the ground's colour by level"; not pushed. Fourth pass the same day: a tree is the same tree at every level, "One tree down the ladder";
then generators for the shrubs and the ground layer, "Shrubs and the ground layer"; not pushed. Third pass: the ladder down to a tree of a few pixels, in the island; pushed to the live site). Trees are built the way the plants are built (`home/flora.js`), then reduced step by step through
the generator. The island's page draws them at every distance out to about 5 km; past that the ground's canopy
skin is the layer. The sandbox is `/suite.html`; the measure of the ladder is `/ladder.html`.

## Where it stands and what is next (written 2026-12-19, end of the third session)

**What runs.** Where there is a graphics card the page draws the suite's trees by default (`?flora=0`: the old
forest whole; with no card they are off unless `?flora=1`). A tree's level is by its height in the picture
(pixels, on a 1080-line picture at the most; each tree steps a little sooner or later by its own number):

| A tree's height in the picture | What | Triangles | Drawn by |
|---|---|---|---|
| the 2 nearest spots within 40 m | that spot's own tree, grown for it | 48,000 | `stand.js` (close) |
| over 300 px | one of 4 grown trees a kind, scaled to the spot's height | 4,800 | `stand.js` |
| 300 to 110 px | the same four individuals, trimmed | 1,500 | `stand.js` |
| 110 to 60 | | 480 | `woods.js` |
| 60 to 25 | | 150 | `woods.js` |
| 25 to 12 | | 48 | `woods.js` |
| 12 to 6 | | 12 | `woods.js` |
| under 6, to 4.3-5 km or 1.2 px | one piece and a stem | 3 | `woods.js` |
| beyond | the ground's canopy skin (`terrain.js`) | | |

With the woods on, the old forest's crown rings, canopy units and block trees are off (its crown shadows on the
ground stay). Settings: `?floraPx=300,110,60,25,12,6` (the steps), `?floraDetail=0.7` (as if the picture were
coarser: every tree steps sooner), `?woods=0` (no trees past `stand.js`'s), `?close=N`, `?closeTris=N`,
`?only=close`. The trees are grown by workers after the page starts (the near levels first): the wood fills in
over the first tens of seconds. How pieces, the sheet and the woods work, and the ladder's measures: "To a tree
of a few pixels" below.

**Measured, GTX 1060, viewer on the ground and 120 m over a laurel forest, quality 4** (`close-bench.mjs`, once
the trees are grown): 960 x 540: 11-15 ms a frame; 1920 x 1080: 18-21 ms (without the woods 10-13; the old
forest 10-19). 12-16 million triangles are sent a frame. Not measured: with no card (it will not hold), a weaker
card, the lower quality levels, flying fast (the sheet is drawn again every 256 m), the seconds while trees grow.

**What is wrong, in the order I would take it:**
1. *Speed.* Most triangles sent are trees a chunk holds that are not at that chunk's level, thrown out at the
   point. Next: order a chunk's cells so a level draws only its own (a count per chunk and level from the
   sheet), or smaller chunks at the near levels; then `budget.js` turning `floraDetail` by the machine.
2. *The hand-over to the skin* at 4.3-5 km is not matched in colour or cover, and not looked at closely.
3. *Sparse far slopes speckle*: trees of 2-5 pixels, dark on light ground. A tree that small wants its colour
   nearer the ground's mix (or the skin sooner where cover is thin).
4. *Only the laurel's ladder is measured* (within 0.89-1.18 of the truth's brightness at every budget, three
   suns; back-lit 7-18% bright). The other kinds, a high sun, and single trees after the last change are not.
5. *Popping* between levels: started 2026-12-19 (fourth session) on Justin's word: first that a tree is the same
   tree at every level. Done for the wood and for the close tree ("One tree down the ladder" below). Not done:
   the leaves' step (blades to pads at 48,000 > 4,800; pads halving below), any fade or blend between levels, the
   palm's strips (they cover 3.5 times its leaflets' area), the hand-over to the skin.
6. *Shrubs* are not drawn past `stand.js`'s reach; *a level's tree is a palette tree scaled to the spot's
   height* (its leaves scale too), all grown half-crowded whatever the cover.
7. `suite.html` draws pieces unturned (it has no piece shader); there is no path with no graphics card.

**In the generator**, see "What is wrong" at the end; the pine's see-through crown and the alike-looking pines
and palms are the plainest.

**Commits** (jweb-pub `main`, pushed 2026-12-19): d3537af1 pieces and the ladder's measure; 9cd9f054 the woods
in the island; before them 23a1cc91, e92c5564, 6be6eee7, 2ebd0271 (individuals, close trees, the ladder, the
stand's bands).

## The idea

Realistic in construction, not in look. A tree is a species' architecture written as numbers: how many stems,
how each order of branch leaves its parent (where along it, how often, how many at a node, turned how far round,
at what angle, how long, bending up or down), and its leaves as triangles of the leaf's own outline, set on the
shoots in the plant's own arrangement. Every other number a tree needs comes from a seeded counter hash: one
world, no randomness. Changing a tree means changing parameters, never placing parts.

Where it is going, checkpoint by checkpoint: the literal tree; a tree one or two of which can stand next to the
player in a forest; the trees of the stand around them; and so on out to whole groves in a pixel. Each step is
measured against the one before it. The picture wanted at the end: crisp rock rising out of a leafy carpet of
woodland, leaves in front of the player's face, groves at the far distance, no seam between.

## Files

- `home/flora.js`: the generator. `SPECIES` (the numbers), `VARY` and `traits(kind, seed)` (one tree among its
  kind), `LEVELS` (the reductions), `build(kind, seed, opts)`, `stand(kinds, n, spacing, seed, under)`. No
  dependencies; runs in the browser and in Node.
- `suite.html`: the sandbox. `?layer=shrub|ground` (default: the trees), `?kind=pine`, `&level=t2|close`, `&crowd=1`, `&size=0.8`, `&seed=43`,
  `&view=leaf|crown`; `&row=6`: six individuals of the kind (seeds seed..seed+5); `&tris=60000`: a budget by
  hand; a stand: `?plot=laurel&n=5&spacing=5.5&crowd=1&level=t3&under=heath&view=above|inside`; `&bench=40`
  times frames; `&aa=0` no antialiasing (as the island draws with no graphics card); `&mat=lambert|basic`.
- `tools/island/diag/suite-bench.mjs`: frame times and screenshots in headless Chrome, with the graphics card or
  without (`gpu` / `cpu`).
- `tools/island/diag/flora-measure.mjs`: a tree's height, crown width, clear stem, leaf area, leaf area index.
- `tools/island/diag/flora-cover.mjs`: a stand's canopy cover from straight above and its leaf area index.

## The species

| Kind | Species | Construction |
|---|---|---|
| laurel | *Laurus novocanariensis* | 3 stems, ascending limbs, five orders of axis; lance-elliptic blades 10 x 3.6 cm, alternate (2/5 spiral) |
| heath | *Erica arborea* | 6 upright leaders from the base, steep narrow forks; needles 5 mm in whorls of three |
| pine | *Pinus canariensis* | one straight stem, a whorl of 5 limbs a year, the lower whorls shed, a rounded crown; needles 25 cm in bundles of three |
| thermophile | *Olea cerasiformis* | a short stem forking low; narrow blades 6.5 x 1.3 cm in opposite pairs |
| palm | *Phoenix canariensis* | an unbranched column with leaf-scar rings and old leaf bases; 96 fronds in one spiral, 85 leaflet pairs a frond, the lowest pairs spines |
| willow | *Salix canariensis* | 3 stems, long shoots that arch over; lance blades 10.5 x 2.2 cm, alternate |
| mangrove | *Rhizophora mangle* | a stem on 12 arching, forking prop roots, aerial roots from the limbs; elliptic blades 11.5 x 5 cm, opposite, at the shoot ends only |

The thermophile is a wild olive by choice; the dragon tree is the other candidate for that zone.

## Shrubs and the ground layer (2026-12-19, fourth session)

Justin asked for generators for the scrub and the other foliage types before going on with popping. The bake's
ecology has ten types besides the trees; each now has a species in `flora.js`, built by the same construction
(`SPECIES[kind].layer`: `shrub` or `ground`; `TREES` lists the tree layer's). `suite.html?layer=shrub`,
`?layer=ground`, or `?kind=moss`. The seven trees are built exactly as before (the same numbers, point for point).

| Kind | Species | Construction | Literal, seed 42 |
|---|---|---|---|
| spurge | *Euphorbia balsamifera* (tabaiba) | 4 thick stems that fork at their ends five times over (3, 2, 3, 2, 2), a rosette of spoon leaves 3 cm at each tip only | 1.3 m, 35k triangles |
| saltscrub | *Schizogyne sericea* (salado) | 8 stems from the base, two orders of twig; linear silky leaves 4 cm x 3 mm, alternate | 1.0 m, 53k |
| cistus | *Cistus monspeliensis* | 4 stems; branches and leaves both in opposite pairs, each pair across the last; leaves 5.5 cm x 7.5 mm | 0.85 m, 16k |
| broom | *Spartocytisus supranubius* (Teide white broom) | 11 stems, steep forks; leafless: the year's green rods, 20 cm, are its leaves | 2.1 m, 23k |
| grass | *Hyparrhenia hirta* | a tussock: 46 tillers on 7 cm of ground, 3 or 4 blades each, 50 cm x 4 mm, in two ranks, arching over | 0.46 m, 1.9k |
| herb | *Ranunculus cortusifolius* | a rosette: 9 stalks from the root's crown, a round blade 15 cm on each | 0.40 m, 0.4k |
| fern | *Woodwardia radicans* | a rosette of 9 arching fronds 1.5 m, a bare stalk then 17 pairs of pinnae (the palm's make with no column) | 1.5 m, 1.1k |
| reed | *Arundo donax* | a clump of 14 unbranched canes, leaves 50 x 4 cm in two ranks up the upper two thirds | 3.7 m, 2.8k |
| moss | *Polytrichum juniperinum* | a cushion 22 cm across: 320 upright shoots, shorter toward the edge, needle leaves 6.5 mm in threes | 5 cm, 23k |
| lichen | *Stereocaulon vulcani* (the lava lichen) | a tuft of 26 stalks forking twice, crusted with granules of 1.6 mm | 5 cm, 10k |

What the generator gained for them (each a species' number, documented above the shrubs in `SPECIES`):
- `end` on an order: the axis ends in a fork (its branches leave from its tip; it bears no leaves itself).
- `base`, `dome`: stems over a patch of ground, a golden angle apart, leaning out toward the edge, shorter there.
- A plant of one order bears its leaves on its stems (cane, tiller, moss shoot).
- Leaf shapes: `strap` (bends over along its length: 7, 3 or 1 triangles through the same points), `round`
  (5 triangles), and a `bundle` of `n` needles (1: a rod).
- `fine`: the generator's smallest sizes (a 3 mm twig, a 6 cm branch, an 8 cm light cell, a level's
  thicknesses) times this, so a 5 cm lichen is built by the rules of a 15 m tree.
- `foot`: no root flare on a cane. The palm's make takes `rosette`, `stipe`, `pinna`, `rachis` for the fern.
- Stems are counted out as strips wherever they cannot all be tubes (plants that are all stems), at any budget.

The budget rule carries all ten down the same ladder (48,000 to 3; a plant with fewer triangles than a budget
is drawn in full: the grass is 819 at most at the close level, the herb 130). Six seeds a kind: spurge
1.3-2.1 m, salt scrub 0.85-1.3, cistus 0.85-1.1, broom 1.4-2.1, grass 0.43-0.49, reed 3.4-4.5.

**Not done, wrong, or guessed:**
- (In the island since the fifth pass: see the next section.)
- **Species are my picks** for the bake's type names (Canary, as the trees; the lava lichen is Hawaiian). The
  herb and the grass especially stand for many plants.
- **No flowers or seed heads**: the grass has no culms, the reed no plume, the cistus and buttercup no
  flowers, the spurge no cyathia. The fern's pinnae are plain triangles (the real ones are lobed).
- **Numbers are from descriptions, not measured plants**; nothing here was held against photographs yet.
- **The spurge is thin-leaved** (in life the rosettes read as a grey-green dome in the wet season, bare in the
  dry); the broom is more upright than the real hemisphere; the herb's blades come out dark.
- `flora-steps.mjs` runs on them but its pixel sizes are the trees'; the fern steps coarsely (846, 180, 18).
- `height` is the stems' top; `top` (as drawn) is the plant's, which the island scales by (`byTop`).

## The layers in the island, and the ground's colour by level (2026-12-19, fifth pass)

Justin: "Do the island shrubs machinery, and the ground plants near the viewer, and work on the soil coloration
coming in at LODs too. So the ground color comes from the same machinery that governs the lod. That's the last
piece before really handling popping as one thing."

**What runs.** With the suite's trees on (a graphics card; not `?flora=0`, not `?woods=0`) the page draws three
layers by one machinery, `woods.js`, each from its own image of the bake:

| layer | image | spot every | ladder (triangles at heights in pixels) | ends |
|---|---|---|---|---|
| trees | eco-trees, eco-cover | 8 m | stand.js 4,800 / 1,500, then 480 / 150 / 48 / 12 / 3 at 300, 110, 60, 25, 12, 6 | 4.3-5 km or 1.2 px |
| shrubs | eco-shrubs | 1.5 m | 1,500 / 480 / 150 / 48 / 12 / 3 at 150, 60, 25, 12, 6 | 330-380 m or 3 px |
| ground | eco-ground (new) | 0.75 m | 480 / 150 / 48 / 12 at 60, 25, 12 | 70-90 m or 7 px |

Settings: `forest.js` `layers` (and `spread`, `kindWarp`, `treeFill`). `?layers=0`: neither drawn, `?layers=shrub`
or `ground`: that one alone, `?lodGround=0`: the ground coloured as before. The old shrub triangles are hidden
where the new shrubs run.

- **eco-ground.png** is the ground layer as the shrubs' image is (cover, height / 8 m, dominant type).
  `tools/island/build-ground-layer.py` made it from the data tiles already on the site (no bake); `build-tiles.py`
  writes it from the next bake on.
- **How many plants.** A spot bears a plant by cover x the spot's ground / the disc the plant hides (`spread` x its
  height across: the kind's width over height as flora.js draws it, measured). So tall spurge stands sparse and
  cistus dense at the same cover. Where that is over 1 (0.5 m saltscrub at 60 % cover on a 1.5 m grid; grass at 90 %)
  every spot bears one and the plants cover less than the bake says.
- **Kinds meet along a ragged line** (`KIND_WARP_GLSL`): the kind is read up to 16 m off by a smooth irregular
  field, the same for the plants and for the ground's colour. It was the image's 30 m squares.
- **A plant is scaled by its top as drawn** (`byTop`: the 1,500-triangle build's top, the same at every budget).
- **Under trees** the layers get what the trees leave of the light (`treeShade`).

**The ground's colour by the same numbers** (`terrain.js` `lodGround`, `LOD_GLSL`). Before, the ground carried the
colour of everything growing on it at every distance, and plants were drawn over ground already their colour.
Now the ground near the viewer is what it is, soil and litter, and each layer's colour comes into it by that
layer's own measure: the plants' height in the picture (height x pixels per radian / distance: what steps them down
the ladder) between two heights in pixels (`layers.*.fill`), and wholly past the distances that end them.
`forest.js` hands the terrain the numbers each frame (`lodTrees`, `lodShrubs`, `lodGroundL`, `lodPerRad`), so
changing a ladder moves the colour with it. A layer that is not drawn is in the ground everywhere.
- ground layer: from 40 to 12 px (a 0.5 m tuft: 9 to 31 m, on a picture 900 pixels high); shrubs: 12 to 3.6 px (a 1 m shrub: 61 to 205 m).
- trees: the **canopy skin** rises by the same rule, 6 to 2.5 px of the stand's height (a 10 m stand: 1.2 to 3 km;
  it was fixed distances, `skinMeters`, which the rule replaces).
- The colour comes in before the plants end, not as they end, because a plant of a few triangles a few pixels
  tall hides less ground than the plants it stands for (blades thinner than a pixel). That is a stopgap for the
  generator: see below.
- In the far zone where the old code chose plants or ground per pixel, the layers are now blended.

**Speed** (GTX 1060, 1600 x 900, median frame, in the page; old = `?layers=0&lodGround=0`):

| view | old | new |
|---|---|---|
| spurge scrub, eye height | 16.0 ms | 18.2 |
| cistus scrub | 14.9 | 18.7 |
| grassland | 11.0 | 12.0 |
| fern ground by a lake | 14.3 | 16.9 |
| laurel forest, ferns under it | 17.9 | 19.3 |
| 150 m over open woodland | 17.8 | 20.2 |
| 400 m up, looking out | 15.4 | 16.3 |

Two changes to `woods.js` got it there (the first try cost 5 to 8 ms):
- **A level is one draw call**, its chunks listed in a small texture (was a call a chunk: about 390 calls a
  frame, now about 40). The picture is the same but for a few hundred pixels of 1.4 million. Frame time did not
  move: the card's time goes on vertices.
- **`exact`** (the shrubs and the ground layer): a level draws only the spots that bear a plant which may be at
  that level. The sheet's plants are read back when it is drawn; each frame every plant in view is put on the
  list of the one or two levels its height may fall in. The picture is identical to drawing every spot of the
  chunks; triangles sent fell from 18.3 to 13.2 million at the spurge view. Not used for the trees: the loop
  runs over every plant of the sheet each frame, and the trees' sheet is 1.6 million spots. It would pay there
  too (most of the trees' 12 million triangles are spots with no tree at that level), done by chunk.

**Not done, wrong, or guessed:**
- **Low-budget ground plants shrink.** Grass is 0.43 m tall at 1,500 triangles and 0.11 m at 48: the generator
  drops and shortens blades instead of keeping the tuft's outline and area, so far tufts nearly vanish and the
  ground's colour does the work from 31 m. The fix is in `flora.js` (blades to a few wide pieces of the tuft's
  area), part of the leaves' steps.
- (Blending and one colour source: done in the sixth pass, the next section but one.)
- **The colours do not match yet.** The ground takes the bake's type colour flat (grass `b9b070`); a plant's
  leaves take that tint times the species' own leaf colour and its light, so in the pictures tufts come out
  darker than the ground they hand over to. Not measured. One colour source for both is the next step for popping.
- **Seen from above, the near ground is bare soil** around the point under the viewer (distance is measured along
  the ground, as the plants' is, but tufts seen from above cover little).
- **Moss and lichen are 5 cm plants**: drawn within a few metres, colour beyond. Reeds (to 2 m) stand on the
  ground layer's grid like grass.
- **Dense low scrub is under-covered** (see "How many plants"); a finer grid costs more read-back and loop time.
- **The software renderer and `?flora=0`** keep the old path whole (ground coloured by everything, old shrubs).
- The first frame after the sheet is redrawn (every 24 to 48 m walked) reads it back at once: 1 MB for the ground
  layer, 4 MB for the shrubs. Not timed apart from the frames above.

## Colours, blending, popping: the first pass (2026-12-19, sixth pass)

Justin: "start colors, popping, and blending". Three things are in; the leaves' own steps are next.

**The measure** (`node tools/island/diag/pop-sweep.mjs <outDir> [query ...]`, views in `pop-views.json`). The view is
held still and the picture's fineness turned (`forest.setDetail(k)`, k from 0.4 to 1.6 in steps of 4 %): every plant
steps down its ladder k times further off and the ground's colour moves with it. Nothing else changes (the same k
twice gives the same picture, bit for bit), so whatever differs between two pictures a step apart is a step between
levels. It prints, a view:
- `pops`: the picture in blocks of 8 x 8 pixels; blocks whose mean changes by more than 12 of 255 in one step, per
  mille of the picture (a whole plant changing at once shows; one changing on a share of its pixels at a time does not);
- `tone`: the lower two thirds of the picture at the lowest k (most of it the ground's colour) over the same at the
  highest (most of it plants), in linear light; `drift`: how far a tile's mean light moves over the sweep.
`step` and `hard` (single pixels) do not tell a blend from a pop; `pops` does.

**Blending** (`woods.js` `band` 0.3, `endBand` 0.08; `?band=0.001`: none). From the height in pixels at which a plant
steps down to 1.3 times it, the plant is drawn as both levels, each on its share of the picture's pixels (a fixed
irregular number a pixel, `SHARE_GLSL`: the finer level where the number is under the share, the coarser where it is
not, so the two are one whole plant and nothing shows through). The last level's plants end the same way, over 30 %
of their least height and 8 % of the distance they end at. `stand.js`'s levels (4,800 and 1,500) do the same: a
tree's level and share are now worked out each frame at the points from its height and own number (they were set
when the viewer crossed an 8 m cell), and a tree between the stand's last level and the woods' first is shared
between the two files by the same pattern.

**Colours** (`terrain.js` `plantLook`, `layerGone`; `forest.js` hands over the numbers). The ground took a layer's
colour flat (the bake's type colour, lit as flat ground) on the bake's cover. It now takes it from the plants:
- *What colour.* Each kind's individuals are grown once more at the budget rule's last step (one piece and a stem;
  `flora-worker.js` `whole`); the piece's numbers (middle, spread, leaf area, its leaves' mean facing, colour, the
  crown) go to the ground's shader, which lights that piece by the very lines `woods.js` lights a drawn one with
  (`flora.js` `pieceLight`, `crownSun`; the plants turned four ways).
- *How much of the ground.* The share its plants hide from where the eye is: plants a square metre (the sheet's own
  rule) x the piece's area as the eye sees it, through the slant of the ground (1 - exp(-n A / cos)).
- *When.* By the share of the layer's plants that have ended (`plantOn`, the lines `woods.js` ends them by), so the
  `fill` settings are gone: the colour comes in as the plants go, not before.
- *Thatch* (`lodThatch` [0.8, 0.7]): under the ground layer the soil carries that layer's dead leaves at every
  distance. This is a placed number, not something the bake gives: the drawn grass is sparse (a tussock a 0.75 m
  spot at most, leaf area index about 0.4), and without it near grassland was brown soil with a few blades on it
  while the bake says 90 % cover. The honest fix is more grass or litter from the model.

**Measured** (GTX 1060, 1600 x 900; before = this morning's code with `?band=0.001` for the pops, and for the tone):

| view | pops before | after | tone before | after |
|---|---|---|---|---|
| grassland | 3.0 | 0.01 | 1.59 | 0.97 |
| fern ground | 8.6 | 0.02 | 1.34 | 1.10 |
| spurge scrub | 8.5 | 0.7 | 2.11 | 1.05 |
| cistus scrub | 6.1 | 0.3 | 1.13 | 1.02 |
| trees and herbs ("broom" view) | 6.3 | 5.0 | 1.29 | 1.08 |
| laurel forest | 2.7 | 0.5 | 1.09 | 1.04 |
| olive woodland, on the ground | 8.7 | 6.9 | 1.09 | 1.05 |
| 150 m over it | 0.5 | 0.00 | 1.05 | 1.02 |
| 400 m up | 0.13 | 0.00 | 0.98 | 0.99 |

Frame time, the same views as the fifth pass's table, this morning's code > now: spurge 19.3 > 19.4-21.8, cistus
18.3 > 20.4, grass 11.9 > 13.7, fern 17.3 > 19.2, laurel 17.6 > 21.6, olive 22.9 > 26.4, 150 m over it 22.4 > 26.0 ms.
About 1 to 2 ms is the ground's new shader, the rest the blend (more trees in the stand's levels: each is put in
every level it may be at before the next placing; the share itself is about 0.5 ms). Timings wander by 1 ms.

**What is wrong or not done:**
- **The leaves' steps: closing a piece onto its parent was tried and taken out.** The pads are one cut at every
  budget now (`flora.js` `toward`: built toward a coarser budget, each pad carries the pad it is part of there;
  checked on laurel, olive, pine, grass and spurge down the whole ladder: every pad has one, and their leaf areas
  sum to it, but for one of the pine's steps). In the island a finer level's pieces were then moved onto their
  parents as the step neared, on top of the shares of the pixels. By the measure every view got worse (pops per
  mille: spurge 0.3 > 2.2, cistus 0.3 > 1.4, laurel 0.5 > 1.6, olive 6.9 > 9.9): the pieces slide for the whole of
  the band, which is more change a step than a dissolve between two still trees. The drawing code is back as it
  was; the generator keeps `toward` (plants are built exactly as before without it: 136 builds compared). It would
  be the way to blend with no second drawing, if that is ever wanted for speed.
- **What is left of the pops is large near crowns** (the olive and "broom" views): a tree 300 pixels tall and more
  dissolves between 4,800 and 1,500 triangles, two unlike sets of large leaf pieces. (The sweep's low end overstates
  it: at k 0.4 a tree steps at 2.5 times its usual size in the picture.) What would help is the near ladder itself:
  a level between, or the step to pieces further off.
- **The close tree** (48,000) still appears and goes at once (its choice is by rank, not by size in the picture; the
  sweep does not see it).
- **Seen along the ground, far grass goes dark** (the top of the grass view): hidden share near 1, and the plants'
  rule gives leaves facing every way a quarter to a half of the sun, less through the stand. It is what the drawn
  tufts do too, so it is continuous; whether it is right is the plants' light (no light through thin leaves).
- **The canopy skin** (the trees' hand-over) still takes its colour from the bake's picture and rises by `treeFill`;
  not matched to the trees' own colour. The same method would do it.
- **The ground's share is by the kind's mean plant**; the sheet's size jitter and the bake's rock cover are left out.
- **Piece by piece at the points** (no work at the pixels) was tried for the woods' blend and dropped: pops came
  back to near the unblended figures for 1 ms saved.
- With no graphics card none of this runs (the old path).

## A tree's own size and habit

- `seed`: every branch's place, angle and length, the tree's own height (0.85 to 1.15 of the species'), and its
  traits (below).
- `size`: age and vigour; scales the tree.
- `crowd`, 0 open-grown to 1 forest-grown: taller by up to 30%, a clear stem to half its height (as many limbs,
  on the upper stem), limbs shorter and more upright, fewer stems from the base, standing straighter.
- The crown's own shade: see "The light in the crown".

## One tree among its kind (2026-12-19)

No two trees of a species are alike. Each tree draws its own traits by its seed from ranges (`VARY`; a species
may set its own in `vary`); `traits(kind, seed)` returns them and `build(..., { traits: {...} })` sets any by hand.

| Trait | What it is | Range |
|---|---|---|
| stems | stems from the base | laurel 1-5, heath 3-9, willow 1-5, olive 1-2 |
| girth, lean | the stem's thickness for its height; how far the stems lean | 0.85-1.2; 0.6-1.4 of the species' |
| reach, angle | limb length for the stem; limbs more level or more upright | 0.85-1.18; -8 to +8 degrees |
| clear | where the crown begins on the stem | -0.1 to +0.1 of the stem (pine 0.15) |
| dense, leafy | how closely twigs are set; how much of a shoot is in leaf | 0.94-1.07; 0.88-1.1 |
| side | limbs longer toward the tree's open side, shorter away | 0 to 0.55, mostly small |
| dead | share of limbs and boughs that died: bare, bleached, twigs gone; the lowest twice as likely | 0 to 0.25, mostly small (pine to 0.35) |
| hue, tone, flush | leaves yellower or bluer, lighter or darker; this year's leaves at the shoot ends lighter | |

A tree with fewer stems than its kind's usual has thicker stems with more limbs each, so about as much leaf in
all. The traits have their own numbers, apart from the growth's: changing one does not reshuffle the tree.

What it gives, six seeds a species, open-grown: laurel 14.5-19 m tall, crown 10-17 m, LAI 1.3-4.2; heath
5.6-7.6 m; pine 21.5-26.6 m, LAI 1.4-2.7; olive crown 7-12 m; willow 9.6-14.5 m, crown 8-18 m. That spread in
leaf area is wide because every order of axis is longer on a larger tree and bears more: leaf area goes with
about the fourth power of size. The ranges are my judgement, not from a source.

## The light in the crown (2026-12-19)

The crown's own shade used to be a guess (darker toward the leaves' middle). It is now worked out
(`crownLight`): every leafy shoot's leaf area goes into a grid of cells about 1/36 of the crown across; from each
shoot 13 rays go to the sky (the zenith, six at 50 degrees, six at 15, the low ones half the weight), and each
loses light to the leaf area it crosses (Beer-Lambert, half the area in a ray's way). In a closed stand (`crowd`)
the neighbours shut the low rays (90% of the 15 degree ones, 40% of the 50 degree ones). Three things use it:

- **Shade**: a leaf's colour by its shoot's light (`CROWN_SHADE` 0.42 in full shade; a sun leaf, `SUN` 0.6 of the
  light at the tree's top or more, is unshaded). Bark on stems and limbs is shaded point by point.
- **Starved shoots**: under the species' `shadeLimit` (laurel 0.08, mangrove 0.12, olive 0.14, heath 0.15, pine
  0.18, willow 0.2 of open sky: my figures, in the order of the species' shade tolerance) a shoot keeps no leaves
  and a twig that is only its leaves is shed. Open-grown this takes 0 to 7% of shoots; forest-grown 15% of the
  laurel's, 33% of the pine's, 41% of the mangrove's, 59% of the willow's (the lower and inner crown goes bare,
  which is what happens; a willow does not grow in closed forest).
- **Sun and shade leaves** at the close level (below).

It is the tree's own shade only. It does not know the neighbours' actual crowns, only `crowd`.

## Leaf area: how thick a crown must be

Leaf area index (LAI) is leaf area over the ground under the crown. The first suite's laurel had 0.7 and could
be seen through. A real laurel forest is around 5 to 8, but a crown stops being see-through near 2.5 to 3, since
deeper leaves are hidden. The broadleaves got a fifth order of short shoots, where a real crown carries most of
its leaves. The reference values here are from memory of the literature and have not been checked against a
source.

Open-grown sizes and leaf area by individual are under "One tree among its kind".

## Canopy

Canopy is built from the same species, grown in the forest habit and stood close enough. It needs thicker
crowns, not larger or different trees. A 5 x 5 stand measured from above (level t3):

| Stand | Cover | Stand LAI |
|---|---|---|
| forest-grown laurel at 5.5 m (331 a hectare) | 95% | 7.3 |
| the same over heath at 2.5 m | 96% | 8.6 |
| forest-grown pine at 7 m (204 a hectare) | 89% | 4.2 |
| olive, lightly crowded, at 6 m | 44% | 1.3 |

(Measured again 2026-12-19. The pine stand lost leaf area, 7.2 to 4.2: a third of a forest pine's shoots are
now starved of light and bare.)

Kinds of different stature are layered (`under`), not mixed on one lattice: heath on the laurels' lattice sat
under them and the stand measured 26% cover.

## One tree down the ladder (2026-12-19, fourth session)

Justin: the whole tree must not be rolled again at each level; the trunk stays the same and the branches and
leaves get more or less detail. What was found and changed:

- **The skeleton was already one tree** at every budget (the same growth; a level only chooses what is drawn),
  and the island already gave a spot the same individual, turn and scale from 4,800 triangles down to 3.
- **The close tree was a different tree.** The nearest spots' 48,000-triangle trees were grown by the spot's
  own seed, size and crowding, so stepping to 4,800 swapped the whole tree. Now (`stand.js`) a close tree is
  the spot's individual of its kind's four, grown the same and scaled the same, drawn with more; one grown
  shape serves every spot that has that individual. Lost for now: the close tree's own crowding by the cover
  at the spot (every level is half forest-grown).
- **A stem keeps its path.** An axis gives up its points in one order at every level (`weigh()`: the point
  that stands furthest off the line through the points already taken is the next kept), so a coarser stem's
  points are among a finer one's. Before, each level took evenly spaced points of its own.
- **A stem keeps its thickness.** Whatever stands for an axis shows as wide as the round axis does on average
  over every side: a tube of few sides is drawn a little over its radius, a kept point is as thick as the
  stretch it stands for (the flared foot no longer thickens half a thinned stem), and under 200 triangles a
  stem is a strip through its kept points (`stemStrip()`, in place of a straight blade from foot to tip), with
  one more point where the stem's bend is wider than the stem.
- **Limbs go largest last.** Of the wood drawn as ribbons, the largest (thickness x length) are kept, as many
  as there is room for; before it was one in so many by the twig's own number, so a thick limb could go while
  a twig stayed, and a limb could come back at a coarser level. A limb inside a run's pad is wood like any
  other. Ribbons that do not all fit are straightened first (more limbs before bent ones).

**The measure**: `node tools/island/diag/flora-steps.mjs [kinds]`. The island's four individuals a kind at
every budget; each level against the next finer one, in pixels of the picture at the size where the step is
taken (400 px for the close tree's, then `floraPx`). All seven kinds, before > after: a stem's middle line
moves 0.11 > 0.08 px on average, worst 1.18 > 0.49 px (now the olive at 480 > 150); a stem's thickness changes
by at most 1.32 > 0.33 px (was the palm's column at 4,800 > 1,500); limbs drawn at a coarser level and not at
the finer one: 333 > 0 of 15,000. Stems are lost only at 12 > 3 (one stem is left). Building a tree takes as
long as before. In the page (`close-bench.mjs`, 1600 x 900, laurel and olive views) frames are 17-18 ms with
or without the close trees, as before.

What it does not cover: the leaves. A level's pads are still its own cut of the crown (nearly nested: the pad
of most leaf area is split first, whatever the budget; the last split, in runs, is not), and nothing eases
the step from one level's leaves to the next.

## Trimming down

Every level draws the same tree: the skeleton and each leaf's numbers are grown identically, and a level only
decides what gets a triangle (`LEVELS` in `flora.js` documents each field).

| Level | Wood | Leaves |
|---|---|---|
| literal | every point, tubes of 3 to 9 sides | every leaf, a folded blade of 4 triangles, a triangle a needle |
| t1 | half the points, fewer sides | 1 blade in 2, flat (2 triangles) |
| t2 | a third; twigs under 6 mm are ribbons; leafy shoots under 4 mm get no wood | 1 blade in 4; 1 wedge for 6 needle bundles; heath needles as the shoot's outline plus 1 bristle in 30 |
| t3 | a quarter; under 12 mm ribbons | 1 blade in 8; 1 wedge for 16 bundles; heath as outline only |
| t4 | a fifth; under 20 mm ribbons | 1 blade in 14; 1 wedge for 40 bundles |
| close | a third; under 9 mm ribbons; then by budget | by budget: see "The close tree" |

Rules that keep it honest: a blade that stands for several is drawn larger by the square root, so leaf area is
kept; a level's blade count is for a laurel-sized leaf, and a smaller-leaved species folds more of its leaves
into each drawn blade, so a drawn blade carries the same area in every species; which leaves are kept is decided
by each leaf's own number, not every n-th (every n-th of a spiral all face one way).

Triangles, seed 42, open-grown (forest-grown in brackets), measured again 2026-12-19 after the traits (seed 42
is a different individual now, and one seed is one tree: a large laurel is 205k at t2, a small one 51k):

| Tree | t2 | t3 | t4 |
|---|---|---|---|
| laurel | 86k (64k) | 46k (35k) | 30k (23k) |
| heath | 51k (37k) | 34k (26k) | 34k (25k) |
| pine | 35k (49k) | 16k (22k) | 10k (14k) |
| olive | 50k (31k) | 24k (16k) | 15k (10k) |
| palm | 17k | 14k | 10k |
| willow | 35k (17k) | 20k (10k) | 14k (7k) |
| mangrove | 70k (44k) | 38k (25k) | 25k (18k) |

Ribbon twigs used to lie level and vanished seen from the side; each is now turned about its twig by its own
number.

How they read: t1 and t2 are hard to tell from literal at whole-tree distance; close to the crown t2's leaves
are fewer and larger but still that species' leaves on its twigs. At t3 broadleaves look sparse and the pine's
wedges stop reading as needles. t4 is broken close up. The close tree is t2.

## The close tree (2026-12-19)

`close` is the tree one or two of which stand next to the player with no graphics card. It has a **budget**
(`tris`, 48,000; `woodShare` 0.3 of it): the same rules as the other levels, made finer or coarser by as much as
this tree needs to come in on the budget, whatever its size.

- **Wood**: limbs stay tubes while tubes fit in half the wood's share (else thinner limbs become ribbons too);
  of the twig ribbons the largest are drawn, as many as there is room for (since the fourth session; before:
  one for as many as it takes, by the twig's own number).
- **Leaves** get all the rest. A blade's count (how many leaves it stands for, leaf area kept) is solved so the
  tree lands on the budget: a small tree or a small-leaved one is drawn finer than t2 (down to every leaf its
  own), a large one coarser.
- **Sun and shade leaves**: a leaf in full shade stands for 3 times as many as a sun leaf (`shade`). Shade
  leaves are the larger and fewer on the plant too, and they are seen dark behind the sun leaves.
- **One triangle a blade** where the blade is 3.5 times longer than wide (olive, willow) or in deep shade (`one`).
- The palm is under the budget drawn in full (every leaflet pair): 22-25k.

Against t2 on the same trees: a mid laurel (seed 2) 80k -> 48k, a large one (seed 5) 205k -> 48k, with blades
about twice t2's size on the large one; the pine is hard to tell from t2 at any distance.

**Cost with no graphics card** (Chrome's software renderer, 960 x 540, no antialiasing, one tree filling the
view; the empty scene is 3.5 ms of each figure): close 10 to 14 ms (pine 10, laurel 12-13, heath 12, olive 13,
willow 14, mangrove 14, palm 8); the large laurel at t2 27 ms, literal 203 ms. By budget on a large laurel: 24k
8-10 ms, 36k 10, 48k 12, 60k 12.5, 90k 16.6. So a tree costs about 0.085 ms per 1,000 triangles plus 3 to 4 ms
for its pixels, which no trimming removes (a blade that stands for several covers their area). The island's base
with no card is about 66 ms a frame, so one close tree adds 10-15% and two that share the view a little more
than one. Timings wander by about 1 ms between runs.

Three things found on the way: antialiasing costs 3.5 times under the software renderer (a t2 laurel 57 ms with,
16 without; the island already turns it off there); sharing points between triangles saves nothing; lighting at
the points instead of the pixels (`suite.html`'s default material now, the same picture) saves about a tenth.

Building one takes 0.1 to 0.3 s in Node on this machine.

## Down the ladder: 10 to 300 times fewer triangles (2026-12-19)

The budget rule (`tris`, on the `close` level) now carries a tree from 48,000 triangles down to about 150, by
the generator's own rules, on the same grown tree. `suite.html?kind=laurel&seed=2&level=close&ladder=48000,4800,1500,480,150`
shows one tree at each budget.

- **Blades** while there is room for about one a shoot (leaf area kept, as before).
- **Pads** under that. A pad stands for all the leaves of a shoot, or of a bough and everything on it, or of a
  limb: a leaf-shaped piece of two triangles laid in the plane those leaves spread in most (long the way they
  spread furthest, wide the next), its area their leaf area (no wider than they spread), its tone their light
  from the crown-light model. It starts as one pad a stem; the pad with most leaf area is split into its
  branches' pads, again and again while the budget holds. Where a stem's limbs are more than what is left of
  the budget they are taken in runs up the stem, a pad a run (tiers).
- **Wood**: what is inside a pad is not drawn. The rest is thinned as before, further: fewer pieces and sides,
  limbs as ribbons, one ribbon for several; a stem stays a tube (three sides at the least).
- **The palm**: leaflet pairs thinned (one for up to 6), then a frond as two strips (its two rows of leaflets, a
  shallow V), then one flat strip of fewer pieces, then one frond for several; the column in fewer pieces and sides.
- The mangrove's prop roots go through the same wood budget.

All seven species land within a few per cent of 4,800, 1,500 and 480; at 150 they come in at 140-190. Building
one takes 0.03 to 0.27 s (the tree is grown in full first, whatever the budget).

How they read (seen side on, one seed a species): at 4,800 (10 times fewer) a tree a third of the picture's
height is hard to tell from the 48,000 one for the heath, pine and palm, and the laurel, olive, willow and
mangrove read as the same tree with coarser, darker foliage. At 1,500 (30 times) the habit and the species still
read; the crown is visibly made of pieces close up. At 480 (100 times) the stems, the crown's outline and its
colour hold, and the pieces are plainly cards unless the tree is small on screen. At 150 the broadleaves are a
handful of large cards and no longer read as leaves at any size shown.

What is wrong with it: a pad is flat, so a crown made of few pads thins seen along them; pads make a crown
darker and more solid than the blades they stand for (opaque area where leaves had gaps); a crown of pads is a
little smaller than the blades' crown; nothing here has been timed or put in the island yet, and nothing chooses
a budget by distance.

## In the island (2026-12-19)

The close trees are drawn by the island's page (`home/stand.js`, `close` in its settings; `home/flora-worker.js`
grows them off the page's thread). The `count` (2) spots nearest the viewer within `meters` (40) that the forest
says hold a tree get that spot's own tree: its kind, its height, a seed by its spot, forest-grown by the tree
cover there; the ~50-triangle tree at the spot is left out while it stands. (With the suite's trees at every
level, the default since the woods, it is the spot's individual instead: "One tree down the ladder".) Colour and light follow the forest's
rule, worked out at the points: the bake's colour of the kind at the spot times the leaf's own level, the scene's
sun and sky times the bake's light at the spot. A tree is replaced only by one a fifth nearer.

Address: `?close=N` (0: none), `?closeTris=N`, `?closeMeters=N`, `?only=close` (no other forest layer drawn).
Measure: `node tools/island/diag/close-bench.mjs <outDir> <gpu|cpu> "only=close&close=2" ...` (viewer on the
ground in the middle of the bake's largest stand of each kind, and at the spawn; `LAYERS=1` times each forest
layer).

Frame time with only the new trees as foliage (`?only=close`), viewer on the ground, median of still frames:

| | no trees | 2 trees | 4 (60 m) | 8 (60 m) |
|---|---|---|---|---|
| no graphics card (720 x 405: the base level's picture of a 960 x 540 window) | 40-67 ms | 46-70 | 50-82 | 70-99 |
| GTX 1060, 960 x 540 | 1.9-2.7 ms | 2.1-2.8 | | 2.4-4.0 |

(Five views; the heath view apart: its ground alone is 108 ms with no card, 398k triangles.) With no card a
tree in view costs 2 to 4 ms, which agrees with the sandbox's figure at this smaller picture. Turning is within
a few ms of standing still. Growing a tree does not hold a frame (worst frame while growing: the same as the
still frame).

**The old forest with no card is over a second a frame** when the viewer stands in a wood (1.0-1.2 s; 37-64 ms
with the forest hidden): of that the generator's ~50-triangle trees are 80-290 ms and the rest is the other
forest layers. Not looked into further: those layers are to be replaced. README's "15 fps with no card" is from
before the leaf shaders went onto them.

What is not right yet in the island: a close tree appears and goes at once (no fade against the tree it
replaces); among the old trees it is hidden by their large crown triangles and looks slight beside them; the
crowns' shadows on the ground and the far canopy skin are still the old forest's; no sun through the leaves.

## To a tree of a few pixels: pieces, the sheet, the woods (2026-12-19, later session)

**Pieces.** Under about 1,500 triangles a tree's leaves are *pieces*: a pad is a kite turned to the eye
(`flora.js` `PIECE_GLSL` `pieceAt`), shaped from its leaf cloud's spread (covariance), its area the cloud's
outline times the share of it the leaves cover (Beer-Lambert). Its colour is the mean of its leaves weighted by
how open each is to the sky (the leaves seen from outside); its light is from the mean facing of its leaves
(`pieceLight`), with the sun's dying through the crown as an ellipsoid of even leaf density and through the stand
(`SUN_GLSL` `crownSun`). So a piece answers the sun from any side. Under 100 triangles the wood is counted
exactly (stems as blades); budgets land: 48, 12 and 3 triangles are real trees (3 = one piece and a stem).

**The measure.** `ladder.html` (`tools/island/diag/flora-ladder.mjs <outDir> "kind=laurel&n=7&sun=90,40"`):
columns are budgets, rows the tree's height in pixels (160 to 2.5); the truth is the full tree drawn large and
averaged down. Laurel stand 7x7, suns from behind, the side and in front: every budget from 4,790 to 3 within
0.89 to 1.18 of the truth's brightness (back-lit runs 7-18% bright). By the sheet a tree needs about 1,500
triangles at 40-80 px, 480 at 20-40, 150 at ~20, 48 at ~10, 12 at ~5, 3 at ~2.5. Only the laurel was run.

**In the island.** A tree's level is by its height in the picture (`?floraPx=300,110,60,25,12,6`, each tree a
little sooner or later by its own number): 4,800 and 1,500 triangles in `stand.js` (as before, now with the
pieces' and the sun's rule), 480, 150, 48, 12 and 3 in `home/woods.js`, to 4.3-5 km; past that the ground's
canopy skin is the layer. The same four individuals a kind at every level. `woods.js`: `crownAt()` for a
1280 x 1280 square of 8 m cells into three pictures (again when the viewer has gone 32 cells), the trees' points
in a picture a level, drawn in chunks of cells; a chunk is drawn only if in view and its trees (lowest, tallest,
from the sheet summed in 16-cell blocks) could be at the level. With the woods on, the crown rings, canopy units
and block trees are off. `?woods=0` is without; `?floraDetail=0.7` steps the trees down sooner (the one knob;
`budget.js` does not turn it yet). The distances are a 1080-pixel picture's at the most.

**Speed** (GTX 1060, `close-bench.mjs`, quality 4): 960 x 540: 11-15 ms; 1920 x 1080: 18-21 ms (without the
woods 10-13; the old forest 10-19). 12-16 million triangles are sent, most of them trees a chunk holds that are
not at its level (thrown out at the point): that is where the time is.

**Wrong or not done.** No popping work (steps are hard). Sparse far slopes speckle (trees of 2-5 pixels dark
on light ground). The hand-over to the skin at 5 km is not matched in colour or checked. Shrubs past the stand
are not drawn. Only the laurel's ladder is measured; `suite.html` draws pieces unturned. No software-renderer path.

## Near trees: the close fade, 16 in full, the pieces fitted to the leaves (2026-12-19, seventh pass)

Three changes to the trees nearest the eye, each measured.

**A close tree fades in and out.** The full tree (48,000 triangles) used to replace its stand tree in one frame. Now it
comes over 0.6 s (`stand.js` `close.fade`) on a growing share of the pixels, and the spot's stand tree keeps the rest
(the same pixel pattern as the levels' blend: one whole tree at any moment). The share is a time, not a distance: a
tree is grown when it is asked for, so it arrives when it is ready. `tools/island/diag/pop-sweep.mjs` now waits for
fades to end before it reads a step (`stand.stats.close.fading`); before that its figures moved between runs.

**The 16 nearest trees are full trees** where there is a graphics card (`main.js`; was 2; `?close=N`). A crown that
fills the picture was too coarse at the stand's 4,800 triangles: it read as loose kites. Cost on the GTX 1060 at
1600 by 900, two runs each: 2 trees 21.2 / 25.4 to 26.0 ms (laurel / olive view), 16 trees 21.6 to 21.7 / 26.2 to
26.3, 32 trees 23.7 / 26.4. Popping over a sweep of 0.7 to 1.4 (per mille of blocks, mean / worst step):

| view | 2 full trees | 16 full trees |
|---|---|---|
| olive | 4.61 / 13.8 | 0.71 / 1.8 |
| laurel | 1.20 / 5.7 | 0.40 / 1.4 |
| broom | 2.95 / 5.5 | 2.85 / 5.5 (its near plants are shrubs: no full form in the page yet) |

**The pieces are fitted to the leaves** (`flora.js` `reference()`, `build(..., { fit })`; `?fit=0` off). A piece's
size is worked out as if its leaves faced every way. A kind's own leaves do not, and leaves drawn larger than life (a
heath's shoots) hide more than their area says. Measured on the ladder (`flora-ladder.mjs` with `COVER=1`: the share
of the picture a tree hides, over the full tree's): a laurel's pieces hid 1.13 times what its leaves hide, a heath's
0.56 to 0.73, a palm's strips 1.33. The fit counts every piece's leaf area the same number of times over, the number
that makes the pieces hide what the full tree's leaves hide, seen level from three sides (a grid of points, counted
in the worker). The number is steady down a kind's budgets: laurel 0.56 to 0.64, pine 0.57 to 0.72, heath 2.7 to 3.7.

| kind, 4,800 triangles at 320 px | off by, before | after | brightness, before | after |
|---|---|---|---|---|
| laurel | 18 | 7 | 0.82 | 1.07 |
| thermophile | 18 | 8 | 0.81 | 1.08 |
| heath | 17 | 4 | 1.65 | 1.11 |
| pine | 9 | 3 | 0.94 | 1.11 |
| willow | 20 | 8 | 0.82 | 1.05 |
| mangrove | 13 | 8 | 0.87 | 1.16 |

What the fit did not do, and what is wrong here:

- It does not reduce popping in the page. The picture with 16 full trees against the same view with none differs in
  144 to 160 per mille of blocks in the olive and broom views with the fit or without, and the laurel view went from
  91 to 108. A full tree and its pieces differ in form (fine leaves against kites a few of them wide), not in amount.
  The sweep's own figures went up a little with it (laurel 0.40 to 0.64, olive 0.71 to 0.81). It is on because the
  ladder is the measure with a truth in it, and a heath's brightness was far out. Unproven in the page.
- The pieces are now a little bright against the full tree (1.05 to 1.16), where they were dark. Not looked into.
- A palm's coarser levels are strips, not pieces, and are not fitted (cover 1.33, brightness 0.48 to 0.63 at 4,800).
- Where the fit runs to the end of its range (0.1 to 20: a moss cushion) the pieces are left as worked out. A grass
  tuft's number moves with the budget (1.2 to 7.6): not understood.
- It costs load time: a full tree is built for every kind and seed in each worker (about 0.3 s a tree), and a fitted
  build takes about twice as long. Not timed in the page.
- A try at a measure of the leaves' own tone on the ladder (lit on black over white on black) gave figures that
  moved with the view and disagreed with the brightness column; taken out.
- Still to do for the near trees: shrubs have no full form near the eye (the broom view), and the step from pieces to
  full leaves is still a change of form, softened only by the fade.

## What was measured about speed

GTX 1060, one tree filling a 900 px view: 0.5 to 0.9 ms at t2 and below, 0.8 to 1.4 ms literal (5.2 ms for the
literal heath). A 25-tree laurel stand at t3 (about a million triangles): 3 to 5 ms; the same over heath (2
million): 5.5 to 7 ms. No graphics card (Chrome's software renderer): one literal laurel 117 ms, one literal
pine 409 ms; the trimmed levels were not timed without a card.

**Leaves by shader lost to leaves by triangle.** One trial replaced each shoot's leaf triangles by two crossed
ribbons on which the fragment shader drew the same leaves from the same species numbers (`leaves: 'spray'`,
still in the code). Triangles halved; frames got slower everywhere: laurel 0.9 to 1.2 ms, pine 4.8 to 9.5 ms on
the card; laurel 117 to 163 ms, pine 409 to 979 ms without. A leaf triangle covers a few pixels; a ribbon covers
many, most of them empty, and each runs a loop. On this hardware small triangles are cheap and per-pixel work is
not. Earlier attempts to paint leaves onto flat crown triangles were dropped for a different reason: they read
as textures.

## What is wrong

- **Budget.** The close tree is settled at 48k (above). The stand around it cannot be at t3 (a million
  triangles for 25). The next checkpoint is the level between t3 and the island's present 50-triangle trees;
  the budget rule (`tris`) is the tool for it.
- **A large tree at the close level has large blades** (a large laurel: one blade for about 9 leaves in the
  sun). The lever is `tris`: 90k draws it like t2 for 4 ms more.
- **Individuals of the pine and the palm still look alike** next to the laurel's, olive's and willow's: one
  stem leaves only crown depth, limb reach and dead limbs to vary. No broken or forked leaders yet.
- **The pine's crown is see-through** (LAI 1.4 to 2.7 by individual, bare inside).
- **Heath close up** is a bristled outline at t2 and plain green rods at t3.
- **The olive** is thin: LAI 1.0 to 1.2 across six seeds, and olive stands are open (44% cover).
- **The pine** has dead limbs now (the trait) but no stubs below the crown and no cones.
- **Forest-grown heath and mangrove** come out narrow and over-dense (LAI 5 to 9); `crowd` = 1 is tuned for the
  tall trees.
- **Wood is plain**: tapered tubes, no bark relief, no buttresses but a flare at the foot.
- **No fruit, flowers, dead wood, epiphytes or moss**, and no wind.
- **The sandbox's light is flat**: sun and sky with no cast shadows; the crown's own shade is baked into leaf
  colour only.
- **Not on the island yet**: placement by the island's ecology, its colour and light rule, and the join with
  `forest.js` and `stand.js` are all still to do.
