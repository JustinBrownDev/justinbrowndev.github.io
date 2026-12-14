"""Every lab the island needs, built or stubbed: one place, so nothing has to
be searched for again (home/LABS.md on master is generated from this:
`python diag/catalog.py md`).

Each entry is a fast test on this machine (seconds to ~12 minutes, a few GB
at most): one process, or one missing process, on a synthetic setup with a
metric for the thing itself. Status:
  built   the lab runs (`python diag/labs.py NAME`, or the runner named)
  stub    the process is in the model; its lab is not written yet
  new     the process is missing too: the lab is where it gets built
  later   deliberately not now (named by Justin or ISLAND.md)
Combos (a few processes meeting to make one feature) come after the stubs
are built; they are not listed here yet.

  python diag/catalog.py [GROUP|STATUS]    the list
  python diag/catalog.py NAME              one lab's card
  python diag/catalog.py md                the markdown for home/LABS.md
"""
import sys

G_CON, G_CLI, G_WAT, G_HIL, G_RIV, G_COA, G_CAR, G_3D, G_ECO, G_BRO, G_INF = (
    'construction', 'climate', 'water', 'hillslopes and soil', 'rivers', 'coast and sea',
    'carbonate and karst', 'caves and the 3D volume', 'ecology and flora', 'browser', 'integration')


def L(name, status, group, asks, code, setup, metric, refs, design, runner='labs.py', notes=''):
    return dict(name=name, status=status, group=group, asks=asks, code=code, setup=setup, metric=metric,
                refs=refs, design=design, runner=runner, notes=notes)


CATALOG = [
    # ------------------------------------------------------------------ construction
    L('lava', 'built', G_CON, 'Do lava flows build a shield free of the grid?', 'construct._flow',
      'one volcano erupting on a flat floor', 'reach/volume harmonics (4-, 8-fold vs noise), profile convexity, aspect',
      'Mauna Loa, Kilauea', 'ISLAND step 10 (flows)', notes='4-fold artefact open: D-infinity direction + separate lateral spread untried'),
    L('spread', 'built', G_CON, 'Is flank spreading free of the grid?', 'construct vertical.spreadShare',
      'a cone with rifts at az and az+30', 'rotation residual, axis-aligned gradient share', 'Hilina slump',
      'ISLAND step 10 (vertical)', runner='spreadlab.py', notes="north-toe bars not reproduced yet"),
    L('ctest', 'built', G_CON, "What outline and top does construction alone give on the real seeds?",
      'construct.seeds, Construction', 'construction only on the 120 m grid ($CTEST_DIR/drawn.npz)', 'land km2, top, coast jaggedness',
      'the drawing (scale, form, N-S chain only)', 'ISLAND step 10', runner='ctest.py'),
    L('collapse', 'built', G_CON, 'Which flanks fail, and do sectors come out grid-free?', 'erode.flank_collapse',
      'cones of 3/5/8/12 deg flanks', 'km3 and factor of safety per cone, rotation residual',
      "Nu'uanu, El Golfo", "ISLAND map: no home (flank collapse); palette: giant sea cliffs",
      notes='needs >=3 km, 12 deg, pore >=0.85; sector edges straight (residual 0.16); off in bakes'),
    L('rifts', 'built', G_CON, "Do rifts open across the least stress: along an older neighbour's flank, free flank to the sea?",
      'construct rifts', 'two volcanoes, the young one beside the old', "rift azimuth against the neighbour's direction; vent spread",
      "Kilauea's rifts along Mauna Loa", 'ISLAND step 10 (rift zones by stress)'),
    L('flexure', 'built', G_CON, 'Does the load sink the island with the right moat, bulge and lag?', 'construction.flexure, isostasy',
      'a growing load on a plate', 'moat depth and radius vs the kei solution; subsidence rate over time',
      "Hawaiian moat; Hawai'i 2.6 mm/yr, Kohala ~0.5 Myr", 'ISLAND step 10 (flexure)'),
    L('farload', 'built', G_CON, "Does the off-map island's bulge lift the old north as much as real arches do?",
      'erode.far_load_field, farLoad', 'a cone with farLoad on, old sea', 'lift along the azimuth; terraces left per highstand',
      "Lana'i's lift; Barbados, Huon terraces", 'old-side fudge (2026-12-07)',
      notes='t5: the late lift abandoned the north cliffs: balance against cliff retreat'),
    L('caldera', 'built', G_CON, 'Does a draining summit reservoir collapse into a caldera and pit craters, and refill?',
      '(none: construct needs a reservoir)', 'one shield through its life', 'caldera diameter/depth, ring faults, fill',
      "Kilauea, Moku'aweoweo, Sete Cidades", 'ISLAND step 10 (calderas and cones); palette: caldera lakes'),
    L('cones', 'built', G_CON, 'Do postshield vents build cinder cones at repose, and tuff/littoral cones where they meet water?',
      'construct postshield cinder cones (tuff, littoral: none)', 'a postshield summit; vents at the shore',
      'cone height/width ratio (~0.18), slope ~30 deg; tuff cone count at the shore', "Mauna Kea's cones; Diamond Head; Pu'u Hou",
      'ISLAND step 10; deferred list (tuff, littoral cones)', notes='tuff and littoral cones are new'),
    L('stage', 'built', G_CON, 'Which stage of its life is each volcano in when the run ends: repaved every step (Mauna Loa) or built, quiet and textured (Mauna Kea)?',
      'construct schedule: hotspot, volcano pulse, postshield', "the island's four summits, construction alone",
      'share of land by surface age; per volcano: stage, km3 in the last 100 kyr', 'Mauna Loa (90% under 4 kyr); Mauna Kea (10-300 kyr); Haleakala',
      'ISLAND step 10 (the volcano is built)'),
    L('isle', 'built', G_CON, 'Do structures of different ages work on each other as expected (an old cut volcano sinking under a young one, late lava in old valleys, a saddle fed from both)?',
      'construct + erode, every process, one coarse level', 'a small composed world (world.summitsKm), built in order while it erodes',
      "land, top, each volcano's age / lava / valley depth; lab-isle.npz for runaway, floors, tellapart", "Maui (West Maui + Haleakala), Tahiti Nui + Iti, O'ahu (Wai'anae + Ko'olau)",
      'ISLAND composing; LABS multi-structure labs'),
    L('canvas', 'built', G_CON, 'Does the long model take over a ready-made island (the instant canvas) and make its own coast, floors and small valleys on it?',
      'erode alone on diag/canvas/canvas.py\'s ground (no construction)', 'the canvas (LAB_CANVAS), sinking its 150 m in the run',
      'land, top, km3 taken, valley depth before and after; lab-isle.npz for runaway, floors, tellapart', "Tahiti, Kaua'i, Nuku Hiva (the bands in tellapart)",
      'LABS: the cheap canvas'),
    L('flowfield', 'built', G_CON, "Do flows leave a legible mosaic: pahoehoe vs 'a'a, age, kipuka, inverted relief?",
      '(construct records no kind or age per flow yet)', 'a shield with many flows over time',
      "share 'a'a by slope/distance; kipuka count and size; flows ponded in valleys", "Mauna Loa's flow field; kipuka at Kilauea",
      'ISLAND step 10 (each flow records age and kind); Flora 2 and 4 need it'),
    L('lavadelta', 'built', G_CON, 'Does quenching at the shore make the slope break and lava deltas?', 'construct subaqueous quench',
      'a flow reaching the sea', 'slope above vs below the shoreline; delta area', "Kilauea's 2018 delta; Kalapana",
      'ISLAND step 10 (flows: pillows and hyaloclastite)'),
    L('plateau', 'built', G_CON, 'Where does flat high ground come from (shield summits, ponded flows, old caldera floors)?',
      'construct, erode', 'a shield eroded through its life', 'area above 1000 m with slope < 5 deg; plateau edges',
      "Alaka'i (Kaua'i), Waimea", 'wins list: highlands; PHENOMENA Highlands (not worked on)'),
    L('geology', 'built', G_CON, 'Do beds, joints and dikes give the hardness contrasts the landforms need?',
      'geology.py (strata, dikes, joints, faults, hardness_at)', 'a block of the pile', 'hardness contrast per bed; joint spacing; dike share',
      "Ko'olau dike complex", 'ISLAND step 10 (the rock it leaves)'),
    L('columns', 'new', G_CON, 'Do thick cooling flows joint into columns the waves can quarry?', '(geology mentions columns; no process)',
      'a ponded flow, 3D', 'column width, share of faces columnar', "Staffa, Svartifoss", 'palette: scree, columns, sea caves; deferred list', runner='lab3d.py',
      notes='2026-12-07: sub-voxel (0.5-2 m joints vs 10 m voxels): browser skin; the joint spacing is what seacaves lacks'),
    # ------------------------------------------------------------------ climate
    L('rain', 'built', G_CLI, 'Does orographic rain give a wet windward, a cloud belt and a dry lee?', 'erode.rainfall, inversion',
      'a tall cone in the trade wind', 'windward/lee ratio, wettest/driest, height of the wettest, rotation residual',
      "Wai'ale'ale, Hilo, Kawaihae", 'ISLAND step 7 (climate split)'),
    L('fog', 'built', G_CLI, 'Does the cloud belt put fog drip into the ground, not only into the plants?',
      'ecology.fog (no drip into groundwater/weathering)', 'a cone through the inversion', 'fog water added in the belt (mm/yr) vs rain',
      'Anaga, Garajonay', 'ISLAND map: no home (fog drip); BROWSER-HANDOFF open item', notes='drip as water is new'),
    L('iceage', 'built', G_CLI, 'Does the climate cool with the ice-age sea, moving belts and the snowline?',
      '(the sea record is in; temperature through time is not)', 'a tall cone over the record', 'snowline and treeline through time',
      'Mauna Kea: ice-age snowline ~3800 m', 'ISLAND vision (climate changing through time); settled direction'),
    L('glacial', 'built', G_CLI, 'Does ice above the ice-age snowline carve cirques, leave moraines and a tarn?', '(none)',
      'a 4+ km summit over the record', 'cirque count, moraine volume, tarn', 'Mauna Kea, Lake Waiau; Kinabalu',
      'palette: glacial summit; ISLAND map (climate and glaciers)', notes='needs iceage'),
    L('periglacial', 'built', G_CLI, 'Does frost shatter summit rock into scree and sorted ground?', '(none)',
      'a summit above the frost line', 'loose coarse made by frost; patterned share', "Mauna Kea's summit; Skye",
      'ISLAND map: no home (periglacial ground)', notes='needs iceage'),
    L('wind', 'built', G_CLI, 'Does wind abrasion lower crests and drop the load downwind?', 'erode wind (windAbrasion, windCarryMeters)',
      'a ridge across the wind', 'crest lowering, downwind deposit', '-', 'ISLAND (wind)'),
    # ------------------------------------------------------------------ water
    L('groundwater', 'built', G_WAT, 'Is the water table right: basal lens, dike-held water, springs?', 'groundwater.py',
      'a 2000 m cone, rifts', 'table p50/p90 in and out of the dike complex, springs by height, seeping share',
      "Kona, Hilo; Ko'olau, Waiahole", 'ISLAND step 5', notes="perched water missing (see perched); rivers' baseflow not yet"),
    L('infiltration', 'built', G_WAT, 'Does young lava drink its storms, so channels come only as weathering clogs it?',
      'erode.overland_share, infiltration', 'a cone of fresh rock under orographic rain, on and off',
      'valleys crossing rings windward vs lee over time; runoff share by side', "Mauna Loa, Kona, Hilo; Kohala; Kaua'i; the Oregon Cascades",
      'ISLAND step 5 (water balance); map: no home (events: storms as a distribution)',
      notes='2026-12-07: off, 48 windward valleys by 400 kyr; on, none at 200 kyr, 4 at 400, 19 at 800 (clogKyr 40: 18 at 400); lee never runs off; cuts shallow (p90 7-14 m vs 60 off): erosionK was tuned with all rain running off, and no spring water returns to the valleys'),
    L('floods', 'built', G_WAT, 'Do floods over a threshold do the cutting, and does the water table give back what soaks in as springs?',
      'erode.flood_factor, water_table_springs; floods, baseflow', 'the infiltration cone, old or young ground, each piece on/off',
      'valleys and cut depth; springs by height, coast vs channels; flood factor on channels', "Kaua'i, Ko'olau (perennial streams); Kona's coastal springs",
      'ISLAND step 5 (baseflow); map: events (floods)'),
    L('perched', 'built', G_WAT, 'Does tight ground (ash beds, hardpans) perch water above the table?',
      '(groundwater is one aquifer)', 'a cone with a tight bed; a dune field with a hardpan',
      'perched heads, perennial springs high in windward valleys', "windward valleys' streams; K'gari's perched lakes",
      'ISLAND step 5 (ash beds spill water at cliff bands); palette: dunes and perched lakes'),
    L('lakes', 'built', G_WAT, 'Do hollows become lake, marsh or dry flat by water balance, and do lakes sit on the final ground?',
      'lakeBalance, hydro.settle_levels, settle_lakes', 'closed hollows of several sizes under wet and dry climates',
      'lake area/depth by climate; water above the rim (must be none)', 'Lake Waiau; Sete Cidades',
      'ISLAND step 5; rules to retire: settle_lakes; check.py: lake depth and slope in flat basins'),
    L('sapping', 'built', G_WAT, 'Does seepage at a wall foot eat valley heads back into amphitheatres?', '(none; groundwater gives the seeps)',
      'a valley cut into the dike-held water', 'head width/curvature, wall height, retreat rate', "Waipi'o, Na Pali",
      'ISLAND map: no home (sapping); palette: amphitheatre valleys'),
    L('wetlands', 'built', G_WAT, 'Does waterlogged ground make bog and freshwater marsh (plateau bog, behind beach ridges)?',
      '(ecology water; no bog or marsh process)', 'a wet flat plateau; a ridge-dammed flat', 'bog/marsh area, peat',
      "Alaka'i Swamp", 'palette: highland bog; ISLAND map: freshwater marsh behind beach ridges'),
    # ------------------------------------------------------------------ hillslopes and soil
    L('erosion', 'built', G_HIL, 'Do rain, rivers, hillslopes and the sea carve a cone into a valley hierarchy?', 'erode.evolve',
      'a cone in the trade wind', 'valley depth, spacing, peak sharpness, wind/lee incision, harmonics',
      "Kaua'i, Kohala", 'wins: mountains', notes='weak valley hierarchy (deepest over median 2.0)'),
    L('slides', 'built', G_HIL, 'Do landslides scar steep wet slopes, and do roots hold them?', 'erode._slide, slides, vegetation.rootCohesionMeters',
      'steep slopes under a rain gradient', 'scar density and depth by slope and rain; runout; with/without roots',
      "Ko'olau's slide-scarred walls", 'ISLAND step 6'),
    L('talus', 'built', G_HIL, 'Does rock shed from steep faces into talus aprons at repose?', 'erode._talus, coarse, volume.loose.shedFall',
      'a cliff and a gorge', 'apron slope (~34 deg), coarse share at cliff feet', "Skye's Cuillin", 'PHENOMENA Scree', notes='talus caves between blocks (ISLAND step 8) not yet'),
    L('soil', 'built', G_HIL, 'Does soil depth follow rain, slope and age (the wet side deeper)?', 'soil production, saprolite, vegetation (creep, wash, litter)',
      'a cone with a rain gradient', 'soil and saprolite depth by rain tercile and slope', "Kaua'i's deep oxisols",
      'ISLAND step 6; audit (wet third held less soil)'),
    L('duricrust', 'built', G_HIL, 'Does a crust form on old, stable, seasonally wet ground?', 'timeline.duricrust, duricrust',
      'an old gentle surface over a rain gradient', 'crust area and thickness by rain and stability', 'ferricrete caps', 'old-side materials'),
    L('provenance', 'built', G_HIL, "Does loose material keep its kind (soil, colluvium, alluvium, slide debris, lake fill) into the volume?",
      'timeline.provenance', 'a valley with each source', 'kinds by place; what reaches the volume', '-',
      "ISLAND step 0's remainder (boulder beaches, fans, storm ridges need it)"),
    # ------------------------------------------------------------------ rivers
    L('rivers', 'built', G_RIV, 'Do rivers and creeks reach the right density, and meander into oxbows on a plain?', 'meander.run, lateral',
      'a 1200 m cone with a 3 km plain', 'channels, drainage density, sinuosity, oxbows', 'Kinabatangan', 'wins: rivers; PHENOMENA Oxbow lakes'),
    L('channels', 'built', G_RIV, 'Do channel heads start by slope and area, and do courses sit in their valleys without fixed profiles?',
      'channelHeadSlope, snap_courses, river carving in bake-heightmap', 'a cone; its rivers.json',
      'head area by slope; course off the valley floor; every major valley carries a river',
      '-', 'ISLAND step 4; rules to retire: fixed profile, snap_courses; check.py: every major valley has a river'),
    L('lateral', 'built', G_RIV, 'Does lateral erosion widen valley floors by discharge?', 'erode._lateral, lateral',
      'a river in a V valley', 'floor width by drainage area', '-', 'ISLAND step 7 (meanders and lateral erosion)'),
    L('lips', 'built', G_RIV, 'Do falls on the 2D grid hold their drop and retreat by their plunge pools, cutting amphitheatre heads?',
      'erode.lips_find, lips_step, lips', 'a tilted plateau broken by a 200 m scarp', 'falls count and height, head retreat, pool depth',
      "Waipi'o, Waimanu (Kohala), Hi'ilawe; Moloka'i north shore", 'ISLAND map: no home (waterfalls, plunge pools)'),
    L('gorge', 'built', G_RIV, 'Does a slot gorge clear the rock its walls shed, or choke on it?',
      'erode._talus, _incise, _deposit, floods', 'a 200 m slot cut into a plateau, a stream down it',
      'floor fill depth, ponded pits, floor slope, width over time; each stage on the floor',
      "Waipi'o's and Waimanu's upper valleys (boulder beds, no ponds); Waimea Canyon", 'the falls lab: every head sits on its own rubble'),
    L('waterfalls', 'built', G_RIV, 'Do knickpoints form at a hard cap over soft rock, retreat, and leave hanging valleys?',
      '(falls.py only measures)', 'a stream over a hard bed; a cliff outrunning a stream',
      'falls count, step height, retreat, hanging valleys', "Hi'ilawe, Waimea Canyon; Moloka'i north shore",
      'ISLAND map: no home (waterfalls, knickpoints, hanging valleys)',
      notes='2026-12-07: falls as objects (lip, height, plunge pool, blocks): the base-level fall stays a fall, retreats 15 mm/yr at kp 1e-9 (Waipio-like), grows 200->273 m; no falls at hard cores'),
    L('falls', 'built', G_RIV, 'Where are the waterfalls in a heightmap (into the sea, valley heads, on streams)?', 'hydro (a measure)',
      'any bake or lab heightmap', 'counts and heights by kind', "Moloka'i", 'measure', runner='falls.py'),
    L('deltas', 'built', G_RIV, 'Do river mouths build deltas into a bay: lobes, fronts, avulsion?', 'erode._spread_mouth, _plume, subaqueous',
      'a river into a sheltered bay', 'delta area, front slope, lobes', 'Rewa delta', 'PHENOMENA Deltas'),
    # ------------------------------------------------------------------ coast and sea
    L('coast', 'built', G_COA, 'Cliffs, platforms, beaches and mud: an open coast and a sheltered bay', 'erode._sea_bed, _cliff_pass',
      'a sinking cone, windward coast and a lee bay', 'shore rise, cliff share, tidal flat, mangrove ground, carbonate on land',
      'Hamakua, Kohala', 'wins: sea cliff; PHENOMENA Sea cliffs', notes='wave breaking needs one shoaling model'),
    L('reef', 'built', G_COA, 'Does a fringing reef on a sinking cone become a barrier with a lagoon?', 'timeline.reef_growth, reef',
      'a sinking cone', 'crest alive, lagoon share/width/depth, limestone, mangrove ground', 'Bora Bora, Moorea',
      'palette: reefs, lagoons', notes='mangal drowned by the record: back-reef flat aggradation'),
    L('makatea', 'built', G_COA, 'Reef grown while sinking, then lifted: raised limestone', 'reef, farLoad-like lift',
      'a cone sinking then lifted', 'limestone on land, thickness, rim share, terraces', 'Mangaia, Niue', 'palette: karst',
      notes='rim around a lower interior needs time'),
    L('mangal', 'built', G_COA, 'Does mangal build its ground to the tides in calm warm water, and keep up with the sea?',
      'mangal (metersPerStep, calmEnergy), peat', 'a calm tidal flat under a rising sea', 'peat by height band, area at today\'s level',
      'Pohnpei, Belize, Rewa', 'wins: mangroves (#2)', notes='lever: back-reef flats aggrading (measure/mgmeas.py)'),
    L('beaches', 'built', G_COA, 'Are beaches sorted by exposure and made of their source (black, green, white)?',
      'erode._sea_bed onshore and longshore, timeline.provenance', 'a coast with basalt, olivine and reef sources, headlands and bays',
      'sand/gravel/mud by exposure; colour by source; spits', "Punalu'u, Papakolea, reef coasts", 'wins: beaches; PHENOMENA Beaches'),
    L('shoaling', 'built', G_COA, 'One shoaling model: do waves break on shallow platforms without killing the cliffs?',
      'erode.broken_exposure, breakDepthMeters', 'the coast lab with a reef and a platform', 'cliff share with breaking on, shore calm behind the reef',
      '-', 'HANDOFF open (wave breaking)'),
    L('tidal', 'built', G_COA, 'Do tidal flats build to high water, with creeks and drowned valleys refilled?',
      'seaLevel.tideMeters, erode._plume, tidal creeks, rias', 'a drowned valley under a rising sea', 'flat area to high water, creeks, mud on flats',
      'Pearl Harbor (a ria), Rewa', 'ISLAND step 7; PHENOMENA Swamps'),
    L('dunes', 'built', G_COA, 'Does the wind build dunes and foredunes downwind of dry beaches?', 'shore.dunes, dunes',
      'a dry beach facing the wind', 'dune height/reach, foredune, ridges vs blanket', "Maspalomas, K'gari; South Manitou's perched dunes",
      'ISLAND step 7 (dunes)', notes='still a blanket, not ridges'),
    L('cement', 'built', G_COA, 'Does carbonate sand cement into beachrock between tides and eolianite on old dunes?', 'timeline.cement, cement',
      'a carbonate beach and dune', 'beachrock and eolianite area/thickness', "Bermuda, Maha'ulepu", 'old-side materials'),
    L('swarms', 'built', G_HIL, "Does each step's great storm trigger landslide swarms under its footprint (dated events, not one design storm)?",
      'erode.storm_event, events, _slide', 'the infiltration cone, the event clock on/off', 'slid by side; per-step CV and the top steps share; corr with the peak',
      "Kaua'i April 2018; O'ahu 1988", 'ISLAND map: no home (events)'),
    L('ridges', 'built', G_COA, 'Do storm waves on the event clock throw boulder ridges onto low exposed shores, blocks at cliff feet?',
      'erode.storm_ridges, stormWaves', 'the infiltration cone with its sea, on/off', 'blocks within 500 m of the shore: area, crest height, inland reach; exposed vs sheltered',
      'Pacific basalt and atoll ridges +3-6 m; Aran Islands', 'ISLAND map: events (storm ridges); the storms lab in the run'),
    L('storms', 'built', G_COA, 'Do rare storms throw boulder ridges and breach barriers (events, not averaged rates)?', '(none)',
      'a coast with rare large events on the clock', 'boulder ridge height, breaches', '-', 'ISLAND map: no home (events)'),
    L('parrotfish', 'built', G_COA, 'Does the reef make white sand (bioerosion) as the carbonate source?', '(reef sandShare stands in)',
      'a reef flat', 'carbonate sand yield vs reef area', 'reef coasts', 'ISLAND map: no home (biogenic reef sand)'),
    # ------------------------------------------------------------------ carbonate and karst
    L('karst', 'built', G_CAR, 'Do streams off a cone sink into a ring of raised limestone?', 'karst, timeline.dissolve',
      'a cone with a limestone ring', 'valleys crossing the limestone, incision, limestone left', 'Mangaia, Barbados',
      'palette: karst, caves, cenotes', notes='rivers map routes across limestone; cenotes (roof collapse into a conduit) not yet'),
    L('conduits', 'built', G_CAR, 'Do stream caves form where streams sink into soluble rock?', 'conduits.py',
      'a limestone block with a sinking stream (block3d --stands)', 'conduit length, depth, closed caves', "Harrison's Cave",
      'PHENOMENA Caves', notes='2D: conduits.conduits on a cone with a limestone ring; in 3D: block3d --stands, bake-volume, lab3d'),
    # ------------------------------------------------------------------ caves and the 3D volume
    L('lab3d', 'built', G_3D, 'The volume pass in 3D on one chunk: overhangs, caves, notches, fallen rock', 'volume.py, bake-volume',
      'a chunk of a prepared bake or a block3d block', 'overhang volume/reach, closed caves, notches, fallen volume', '-',
      'ISLAND step 2 and 8', runner='lab3d.py'),
    L('tubes', 'built', G_3D, 'Lava tube caves under a gullied shield', 'tubes.py', 'a gullied shield',
      'caves, length, sinuosity, roof depth, grid-aligned share', 'Kazumura, Cueva del Viento', 'ISLAND step 8',
      notes='tubes follow guessed paths; with flowfield they come from each flow'),
    L('seacaves', 'new', G_3D, 'Do waves quarry caves along open joints at the waterline?', '(volume notches only)',
      'a jointed cliff block (block3d --rock)', 'cave depth and count at sea level', "Fingal's Cave", 'ISLAND step 8; palette', runner='lab3d.py',
      notes='2026-12-07: no notch in basalt even at 128 units (eolianite: 27 caves); the 3D notch is effectively off at the defaults; quarryContrast 3-8 only slows it: joints ~200 m apart, too sparse'),
    L('arches', 'new', G_3D, 'Do headlands notched from both sides become arches and stacks?', '(none)',
      'a narrow headland block', 'arches, stacks', '-', 'ISLAND map: no home (arches and stacks)', runner='lab3d.py',
      notes='2026-12-07: full10 has few narrow headlands, none over 26 m: no precondition; waits on seacaves'),
    L('fluting', 'new', G_3D, 'Does rain sheeting down near-vertical faces flute them?', '(none; volume weathering)',
      'a tall wet cliff block', 'flute spacing and depth', "Ko'olau pali", 'ISLAND map: no home (fluted cliffs)', runner='lab3d.py',
      notes='2026-12-07: cm-dm rain flutes are skin; the Koolau-scale grooves (tens of m) wait on waterfall lips and seeps'),
    L('banks', 'built', G_3D, 'Do floods undercut the rock of stream banks at their stage, deepest on the outside of bends and in soft beds?',
      'bake-volume.bank_field, volume._notch, volume.banks', 'a 3x3 block of a bake volume, banks off vs on', 
      'air under rock at the flood stage in bank columns; reach behind the lip; new undercut columns', 
      "Wailuku River (Boiling Pots, Rainbow Falls' cave), Waimea Canyon", 'ISLAND step 8 (openings: undercut banks)', runner='measure/banks.py OFF ON CX CZ'),
    L('volwater', 'built', G_3D, 'Does water run through the volume: rivers on the lowest open floor (under slabs, through arches), seeps on faces, gullies at 4 m?',
      '(rivers and lakes are 2D; the volume holds none)', 'blocks of 3x3 chunks of a bake volume (slab, valley, tubes, wall, cliff); tests/test_volwater.py fixtures',
      'water on the open floor under slabs; seep lines on faces; 4 m gullies', '-', 'ISLAND step 8 (water through the volume)', runner='volwater.py BAKE',
      notes='2026-12-07: routes over every air gap (Priority-Flood + Rho8); found the ground pass filling voids under the drainage base level (tubes 15% kept): volume.baseLevelVoids keep. full10: no channel under rock anywhere (nothing puts a void on a watercourse); falls at 4 m on scarps and joint slots; gully heads 4 m 31-48/km2 vs 15 m 23-38'),
    L('seams', 'built', G_3D, 'Is the volume the same across chunk edges, and does it hold its invariants?', 'volume.weather, settle, surface, decimate',
      'two neighbouring chunks of one block, and the block shifted by a chunk', 'seam difference; settle mass; watertight surface; frame round trip',
      '-', "HANDOFF tech debt 6 and 'tests missing (volume)'", runner='lab3d.py BAKE --seams auto|cx,cz',
      notes='chunk margin ignores speedFactor; _notch heap drops pushes; STACK_K 3 vs 6'),
    # ------------------------------------------------------------------ ecology and flora
    L('ecology', 'built', G_ECO, 'Plant cover on a tall cone: zones, treeline, forest, meadows', 'ecology.simulate',
      'a tall cone', 'treeline by side, forest and meadow shares, cover by band', 'Mauna Kea, Haleakala', 'wins: forest, meadows',
      notes='still the Canary flora'),
    L('substrate', 'built', G_ECO, "Does each cell's substrate follow flow age and kind (the Hawaiian chronosequence)?", '(no surface-age field)',
      'flows of several ages', 'substrate by age; bare lava to andisol to oxisol', 'the Hawaiian chronosequence', 'Flora 2', notes='needs flowfield'),
    L('pfts', 'built', G_ECO, 'Do 20-25 tropical types from the corpus replace the Canary 16 and zone right?', 'flora/ corpus, ecology.json pfts',
      'the ecology cone', "zonation vs Mauna Kea's (treeline 2800-3000 m), cloud forest, dry lee", "Mauna Kea; Kaua'i; Socotra (dry lee)",
      'Flora 3', notes="blockers first: browser arrays capped at 16 types; ecology.json climate is still the Canaries' (lat 28.3, summer drought)"),
    L('stands', 'built', G_ECO, 'Do communities fill stands, Hawaiian vs Mascarene by fit, mixed on borders?', 'flora/communities.json',
      'the ecology cone', 'community per cell, patch lengths, border mixing', 'Hawaii, Reunion', 'Flora 4'),
    L('roots', 'built', G_ECO, 'Does per-type root cohesion and litter replace the one rootCohesionMeters?', 'flora mixedRootCohesionKPa',
      'slopes under several stands', 'slide threshold by stand', '-', 'Flora 5; ISLAND step 6'),
    L('succession', 'built', G_ECO, 'Does vegetation take dated ground through primary succession?', 'flora/succession.json',
      'flows of several ages', 'cover and type by age', 'the Hawaiian chronosequence', 'ISLAND map: no home (primary succession)'),
    L('riparian', 'built', G_ECO, 'Does riverside wetness come from groundwater, not a fixed band?', 'riparianMeters, ecology HAND',
      'a valley with a stream', 'wet band width by water table', '-', 'ISLAND step 5; rules to retire: riparianMeters, HAND'),
    L('seagrass', 'built', G_ECO, 'Do seagrass beds grow in lagoons by light at the bottom?', '(none)',
      'a lagoon', 'seagrass area by depth', 'Moorea lagoon', 'Flora 7 (marine stands)'),
    # ------------------------------------------------------------------ browser
    L('plants', 'new', G_BRO, 'Corpus meshes at LOD 2-3 as fixed prototypes, chosen by hash', 'flora/geometry-core.mjs, home/forest.js',
      'a small test page with a few stands', 'triangles per km2, frame time, legibility from afar', '-', 'Flora 6', runner='browser'),
    L('canopy', 'built', G_BRO, 'Is the island blanketed in trees from afar, with few polygons?', 'home/forest.js, terrain.js',
      'shoot.mjs views over the current bake', 'forest coverage read from far views', '-', 'memory: forest impression', notes='server on 8123 (the master worktree); LAB_META: the shown bake island.meta.json'),
    L('seasonal', 'new', G_BRO, 'Seasonal colour', 'home/vegetation.js', 'shoot.mjs views', 'colour change by type and season', '-',
      'ISLAND browser track', runner='browser'),
    L('ground', 'built', G_BRO, 'Ground palette (sRGB-correct) and normal seams', 'ground.bin, terrain.js computeVertexNormals per piece',
      'a bake ground.bin (LAB_BAKE), lit as terrain.js lights it', 'normal angle and light step at points shared by pieces; palette lightness rock vs soil', '-', 'BROWSER-HANDOFF open items', notes='palette taste is Justin'),
    # ------------------------------------------------------------------ integration
    L('memory', 'built', G_INF, "Each stage's peak memory and time, extrapolated to the full map", 'every stage',
      'small sizes', 'GB and s per stage', '-', 'ISLAND: resources up front', notes="volume main process unmeasured; bake-ecology's surface pass"),
    L('checks', 'built', G_INF, "The audit's measures for check.py", 'check.py',
      'run on a small region of a bake', '3D bare share by slope vs 2D; mesh minus 2D by soil depth; near-planar 1 km windows; '
      'valleys per contour band; lake depth/slope in flat basins; coarse on shores by side; every valley a river', '-',
      "ISLAND 'Measures to add to check.py'", notes='on a bake (LAB_BAKE); the two 3D measures need the mesh'),
    L('budget', 'built', G_INF, 'Is mass conserved by every process, and where does it leak (coasts, map edge, the level hand-off)?',
      'erode._creep, wind, level hand-off', 'the erosion lab cone with a per-process budget', 'mass in, out, stored per process per step (leak = 0)',
      '-', 'HANDOFF tech debt 3 (mass leaks at coasts, budget log)'),
    L('sweeps', 'built', G_INF, 'Are the raster-order sweeps free of directional bias?', 'erode._spread_kernel, bed diffusion, _cliff_pass',
      'a round island turned 30 degrees', 'rotation residual and 4/8-fold harmonics of each sweep', '-', 'HANDOFF tech debt 7; principle 1 (no grid artefacts)'),
    L('scaleup', 'later', G_INF, 'The island ~2x linear', '-', '-', '-', 'Tenerife, Mallorca', 'ISLAND step 9: only with Justin'),
]

BY = {e['name']: e for e in CATALOG}
assert len(BY) == len(CATALOG), 'duplicate lab names'
ORDER = ['built', 'stub', 'new', 'later']


def card(e):
    return '\n'.join([
        f"{e['name']}  [{e['status']}]  ({e['group']}; run: {e['runner']})",
        f"  asks     {e['asks']}",
        f"  code     {e['code']}",
        f"  setup    {e['setup']}",
        f"  metric   {e['metric']}",
        f"  refs     {e['refs']}",
        f"  design   {e['design']}",
    ] + ([f"  notes    {e['notes']}"] if e['notes'] else []))


def md():
    out = []
    groups = []
    for e in CATALOG:
        if e['group'] not in groups:
            groups.append(e['group'])
    n = {s: sum(e['status'] == s for e in CATALOG) for s in ORDER}
    out.append(f"{len(CATALOG)} labs: " + ', '.join(f'{n[s]} {s}' for s in ORDER) + '.\n')
    for g in groups:
        out.append(f'### {g[0].upper() + g[1:]}\n')
        out.append('| Lab | Status | Asks | Metric | Model on | From the design | Notes |')
        out.append('|---|---|---|---|---|---|---|')
        for e in CATALOG:
            if e['group'] == g:
                nm = e['name'] if e['runner'] == 'labs.py' else f"{e['name']} ({e['runner']})"
                out.append(f"| `{nm}` | {e['status']} | {e['asks']} | {e['metric']} | {e['refs']} | {e['design']} | {e['notes']} |")
        out.append('')
    return '\n'.join(out)


def listing(filt=None):
    for g in dict.fromkeys(e['group'] for e in CATALOG):
        rows = [e for e in CATALOG if e['group'] == g and filt in (None, e['status'], g)]
        if rows:
            print(g)
            for e in rows:
                print(f"  {e['name']:12s} {e['status']:6s} {e['asks']}")


if __name__ == '__main__':
    a = sys.argv[1:]
    if not a:
        listing()
    elif a[0] == 'md':
        print(md())
    elif a[0] in BY:
        print(card(BY[a[0]]))
    else:
        listing(' '.join(a))
