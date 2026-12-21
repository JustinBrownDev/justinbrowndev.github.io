Read-only 30 m snapshot of the island bake that is live on main (manifest build e3248e1e5f1e): bake dir work/exp/eco-stands2 on the island workstation (ecology from island-eco 5006c482; volume, groundwater, rivers, hardness, settings and island.meta.json from full-g3-coast-caves-contacts, which eco-stands2 links). Same bake as island-landtype-data (land30/resources30).

base.npz and height15.npz are split into 95 MB parts (GitHub's file limit). Rejoin and check:
  cat base.npz.part* > base.npz; cat height15.npz.part* > height15.npz; sha256sum -c SHA256SUMS
