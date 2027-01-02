# Photo collection: same city name, different place

Identical city labels do not prove geographical identity. A personal
photo library may contain Springfield in multiple states, or 星城 in
different countries. Independently verify the representative asset
roster using a complete, explicitly approved country/state/city tuple.

Motivation: [Immich #34682](https://github.com/immich-app/immich/issues/34682).
The [public mobile source at 9fb8ce7](https://github.com/immich-app/immich/blob/9fb8ce76f51f86d7d84e876dc7628e8fc3f00278/mobile/lib/infrastructure/repositories/remote_asset.repository.dart)
uses city-only grouping in its place thumbnail projection. The
[native study](place-roster-observed.json) verifies the source file SHA-256
and that exact group-by expression, then executes its restricted
relational projection on six disposable SQLite databases (three invented
rosters, both insertion orders). This is **not** an actual Immich
installation, Drift-generated SQL trace, or a mobile/browser UI test.
No private photo, location or account data is involved.

| Fictional selected roster | Complete place tuples | City-only representative coverage |
|---|---:|---|
| Distinct city names | 2 | 2 (both insertion orders) |
| Same city, different states | 2 | 1 (both orders) |
| Mixed country/state, two unresolved records | 6 | 2 or 1 (depends on insertion order) |

All six complete-tuple projections match the independent selected-roster
contract; four city-only projections fail. The alternative SQL chooses
a deterministic representative ID per complete tuple. It is a local
experiment, not a patch or claim that textual tuples solve all geographic
identity. In particular, missing/blank country, state or city is kept
unresolved, not silently grouped; same complete tuple can still describe
different places, and no geocoder, GPS coordinate or alias matching is used.
An explicitly selected input roster is required; no account or visibility
selection is performed by this tool.

## Verify a representative list without a server

Approved JSON rows have exactly `id`, `country`, `state`, `city`;
the delivered JSON is a list of representative asset IDs. One representative
per complete tuple must be present, and any asset outside the selected
complete roster is rejected. Unresolved source IDs are reported separately.
No complete source evidence is unavailable, not a green result.

Try the actual SQLite captures:

```sh
python -S -B -m examples.place_roster_receipt examples/place-roster/approved.json examples/place-roster/city-only.json --require-approved-sha256 d0cc49ee727888380477b0b0225d91b9dc79ae38146899ca6a2ad85fb03055c2
python -S -B -m examples.place_roster_receipt examples/place-roster/approved.json examples/place-roster/explicit-tuple.json --require-approved-sha256 d0cc49ee727888380477b0b0225d91b9dc79ae38146899ca6a2ad85fb03055c2
```

Exit 1 and 0 respectively. Exit 2 is invalid/unavailable. Input bytes
are unchanged; no server migration or asset mutation. A matched result
only covers complete literal tuples in the independently approved roster.
