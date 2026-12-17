# Rally assembly experiment 83 — NOT a verified release

This is an isolated prototype based on v82; it is not the current mod source.
`PlatoonSquadGenerator/lua/runtime.lua`, `mod_info.lua` and the packaged README
are overrides; remaining archive files come from the current v82 mod directory.
Build the archive with `python tools/package_rally83_experiment.py`.

The intent is to observe departure toward the rally, then issue the route
without an extra side destination. Batches use native `IssueFormMove`, up to
eight units per batch. They are independent formations, so a single neat
combined formation and safe separation from other squads are NOT established.
This prototype no longer applies v82's area occupancy or shared reservations.
Do not use for multiplayer or a valuable match. Stop the test if nearby units,
other squads or factory exits are disturbed.

When this runtime was substituted for the v82 runtime and the full legacy suite
run, 58 behavior tests failed after excluding the release-layout count. Many
assert the retired side-staging model, but some cover occupancy and inter-squad
safety that are NOT replaced here. They must not be treated as passing for v83.
The isolated test suite runs those older tests against v82 and a smaller explicit
suite against v83; a green overall result is therefore not full v83 coverage.
No real gameplay, multiplayer or replay testing was performed.

Manual Stop close to the rally can be indistinguishable from arrival. Production
accounting is inherited from v78/v82 and remains ambiguous after interventions.
