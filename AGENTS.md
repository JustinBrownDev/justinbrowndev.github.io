# JWEB agent entrypoint

For JWEB code changes, preserve the current architecture and use the repository's existing tests/tools rather than inventing parallel systems.

## The homepage island (`/`)

The homepage is the island world: `home/`, `tools/island/`, `assets/island/`.
Read `home/ISLAND.md` first (vision, principles, roadmap, working agreements),
then `home/HANDOFF.md` (the live state and what to do next),
`home/PHENOMENA.md` (each feature: how it forms, what the model gives it,
what it produced) and `home/README.md` (technical map). Key rules: one
world with no randomness; simulate rather than place; every design choice
is a setting; one piece at a time, and keep going through the roadmap (a
map with no order: each agent chooses the best piece for the state it finds)
without stopping to ask unless you genuinely need the user; architectural
calls are yours, but be on the same page with the user about the model's
limits, blockers, shortcuts and scope; commit freely at good checkpoints.
The city sections below apply to the old city at `/world/` only.

## Pushzip requests

If the user asks for a **pushzip**, **push ZIP**, **push package**, or a package that will commit/push `main`, read these first:

1. `tools/jweb-pushzip/GPT-ENTRYPOINT.md`
2. `tools/jweb-pushzip/DOCTRINE.md`
3. `tools/jweb-pushzip/README.md`

Do not invent a new Windows deployment script when the canonical tooling can express the cut. New reusable failure lessons belong back in the pushzip tooling/doctrine.

The operator uses Windows `cmd.exe`. A delivered pushzip must always include its one-line Downloads extract/run command.

## Visual / artistic work on the city (`/world/`)

Before inventing one-off screenshot or debug-render code for the city, read `tools/visual-harness/GPT-ENTRYPOINT.md`.
(For the island, see the "Working agreements" in `home/ISLAND.md`; the harness's `serve.mjs` is still the local server.)

The harness is a normal implementation tool, not only a bug-hunt tool. Use REAL CITY mode (`?visualProbe=1` / `window.__debug.visualProbe.install()`) when a change depends on neighboring architecture, actual streaming/publication, materials, lighting, post-processing, or player-scale context. Use `captureArtPass()` while iterating on composition, massing, facade language, materials/color, circulation legibility, and general visual readability. Use generator specimens or direct geometry fixtures when the full city would only add noise.
