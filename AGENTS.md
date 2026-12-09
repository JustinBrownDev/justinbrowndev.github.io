# JWEB agent entrypoint

The site (`/`, jweb.dev) is the island world: `index.html`, `home/` (the
browser side), `assets/island/` (the published bake) and `tools/island/`
(the model that bakes it). The old city and its tools were removed from
`main` on 2026-12-08; they remain in the history before that commit.

Read `home/ISLAND.md` first (vision, principles, roadmap, working agreements),
then `home/HANDOFF.md` (the live state and what to do next),
`home/PHENOMENA.md` (each feature: how it forms, what the model gives it,
what it produced), `home/LABS.md` (the labs' results) and `home/README.md`
(technical map, setup and paths). Key rules: one world with no randomness;
simulate rather than place; every design choice is a setting; one piece at
a time, and keep going through the roadmap (a map with no order: each agent
chooses the best piece for the state it finds) without stopping to ask
unless you genuinely need the user; architectural calls are yours, but be
on the same page with the user about the model's limits, blockers,
shortcuts and scope; commit freely at good checkpoints.

Keep machine-specific paths out of the repository: scratch work goes under
`$ISLAND_WORK` (default `tools/island/work/`, ignored), and docs write it
as `$WORK`.
