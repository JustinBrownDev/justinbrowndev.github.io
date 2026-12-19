# Flora: the tree suite

State on 2026-12-19. This is the starting point of the foliage work: trees built the way the plants are built,
then reduced step by step, to end at one pixel = one grove. The island's page does not use these trees yet; they
live in a sandbox (`/suite.html`). The older forest (`forest.js`, `stand.js`, `treegen.js`) is still what the
island draws.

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

- `home/flora.js`: the generator. `SPECIES` (the numbers), `LEVELS` (the reductions), `build(kind, seed, opts)`,
  `stand(kinds, n, spacing, seed, under)`. No dependencies; runs in the browser and in Node.
- `suite.html`: the sandbox. `?kind=pine`, `&level=t2`, `&crowd=1`, `&size=0.8`, `&seed=43`, `&view=leaf|crown`;
  a stand: `?plot=laurel&n=5&spacing=5.5&crowd=1&level=t3&under=heath&view=above|inside`; `&bench=40` times frames.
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

## A tree's own size and habit

- `seed`: every branch's place, angle and length, and the tree's own height (0.85 to 1.15 of the species').
- `size`: age and vigour; scales the tree.
- `crowd`, 0 open-grown to 1 forest-grown: taller by up to 30%, a clear stem to half its height (as many limbs,
  on the upper stem), limbs shorter and more upright, fewer stems from the base, standing straighter.
- The crown's own shade: a leaf deep in the crown is drawn darker (`CROWN_SHADE`), a property of the tree.

## Leaf area: how thick a crown must be

Leaf area index (LAI) is leaf area over the ground under the crown. The first suite's laurel had 0.7 and could
be seen through. A real laurel forest is around 5 to 8, but a crown stops being see-through near 2.5 to 3, since
deeper leaves are hidden. The broadleaves got a fifth order of short shoots, where a real crown carries most of
its leaves. The reference values here are from memory of the literature and have not been checked against a
source.

Open-grown, three seeds, measured: laurel 15 m tall, crown 11-12 m, LAI 2.1-2.6; heath 5-6 m, crown 3-4 m; pine
20-24 m, crown 9-12 m, LAI 2.2-2.7; olive 7-10 m, crown 6-10 m, LAI 1.1-1.8; palm 15-17 m, crown 8 m; willow
10-12 m, LAI 2.4-2.5; mangrove 8-10 m, LAI 2.6-3.0.

## Canopy

Canopy is built from the same species, grown in the forest habit and stood close enough. It needs thicker
crowns, not larger or different trees. A 5 x 5 stand measured from above (level t3):

| Stand | Cover | Stand LAI |
|---|---|---|
| forest-grown laurel at 5.5 m (331 a hectare) | 89% | 7.1 |
| the same over heath at 2.5 m | 92% | 8.6 |
| forest-grown pine at 7 m (204 a hectare) | 93% | 7.2 |
| olive, lightly crowded, at 6 m | 41% | 1.3 |

Kinds of different stature are layered (`under`), not mixed on one lattice: heath on the laurels' lattice sat
under them and the stand measured 26% cover.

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

Rules that keep it honest: a blade that stands for several is drawn larger by the square root, so leaf area is
kept; a level's blade count is for a laurel-sized leaf, and a smaller-leaved species folds more of its leaves
into each drawn blade, so a drawn blade carries the same area in every species; which leaves are kept is decided
by each leaf's own number, not every n-th (every n-th of a spiral all face one way).

Triangles, seed 42, open-grown (forest-grown in brackets where measured):

| Tree | t2 | t3 | t4 |
|---|---|---|---|
| laurel | 88k (64k) | 46k (33k) | 29k (21k) |
| heath | 81k (46k) | 55k (32k) | 55k (32k) |
| pine | 48k (70k) | 20k (30k) | 12k (17k) |
| olive | 65k (57k) | 25k (25k) | 14k (14k) |
| palm | 15k | 12k | 9k |
| willow | 54k (29k) | 31k (17k) | 21k (12k) |
| mangrove | 61k (82k) | 33k (45k) | 22k (29k) |

How they read: t1 and t2 are hard to tell from literal at whole-tree distance; close to the crown t2's leaves
are fewer and larger but still that species' leaves on its twigs. At t3 broadleaves look sparse and the pine's
wedges stop reading as needles. t4 is broken close up. The close tree is t2.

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

- **Budget.** A closed crown costs triangles: a close laurel is 64-88k at t2, and the island's whole frame is
  budgeted at 300k. One or two close trees fit; the stand around them cannot be at t3 (a million triangles for
  25). The next checkpoint is the level between t3 and the island's present 50-triangle trees.
- **Heath close up** is a bristled outline at t2 and plain green rods at t3.
- **The olive** is steadier than it was but still varies from LAI 1.1 to 1.8 between seeds, and olive stands are
  open (41% cover).
- **The pine** has a rounded crown now but no dead lower stubs, no cones, and a perfectly regular whorl spacing.
- **Forest-grown heath and mangrove** come out narrow and over-dense (LAI 5 to 9); `crowd` = 1 is tuned for the
  tall trees.
- **Wood is plain**: tapered tubes, no bark relief, no buttresses but a flare at the foot.
- **Ribbon twigs lie level**, so they thin out seen edge-on.
- **No fruit, flowers, dead wood, epiphytes or moss**, and no wind.
- **The sandbox's light is flat**: sun and sky with no cast shadows; the crown's own shade is baked into leaf
  colour only.
- **Not on the island yet**: placement by the island's ecology, its colour and light rule, and the join with
  `forest.js` and `stand.js` are all still to do.
