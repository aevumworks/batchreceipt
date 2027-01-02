# Check visible extras for a multi-part movie

A movie may have all its parts and a trailer or bonus file in the
library, yet the movie's displayed extras omit an item. Verify the
actual visible extra IDs against a separately approved movie roster.
Inspiration: [Jellyfin #19091](https://github.com/jellyfin/jellyfin/issues/19091).
The [pinned upstream Video.cs](https://github.com/jellyfin/jellyfin/blob/208076efc56bcabe0168e56a6fca7d0262cf08dd/MediaBrowser.Controller/Entities/Video.cs)
contains an owned-version projection of the primary item and local
alternates. This experiment checks the source hash and expression,
then contrasts two **synthetic SQLite query models**: primary and
alternate IDs only, versus the full explicitly related part roster.
It does not execute Jellyfin or its refresh path, and does not establish
the root cause of the reported live server issue.

Both invented movie groups retain their visible movie entry, but
the primary/alternate model misses two extras on secondary parts.
The independent acceptance also rejects a deliberately swapped extra
between movie IDs and an omitted movie with no extras. All-parts
and reordered rosters pass; identical bonus filenames are not identity.
No video or private metadata is used.

Approved JSON is a list of `{"movie":"ID","expected_extras":["extra-ID"]}`
objects. Actual JSON uses `visible_extras` instead. Movie IDs must
be unique, and the approved extra IDs must belong to exactly one
approved movie. Use exact stable IDs, not display titles or basenames.
This is a contract for a selected export or observed view, not an
automatic association algorithm, file scan, migration, or server API.

```sh
python -S -B -m examples.movie_extra_roster examples/movie-extra-roster/approved.json examples/movie-extra-roster/all-parts.json --require-approved-sha256 c6430b2318e862384b6ebcaf244d7b5a741e5d936c57a5edbb0bcb1864eaa682
python -S -B -m examples.movie_extra_roster examples/movie-extra-roster/approved.json examples/movie-extra-roster/primary-and-alternate.json --require-approved-sha256 c6430b2318e862384b6ebcaf244d7b5a741e5d936c57a5edbb0bcb1864eaa682
```

First exits 0, second exits 1; malformed/unavailable evidence exits 2.
Both inputs remain unchanged. The [native local projection](movie-extra-roster-observed.json)
is reproducible from the pinned public source and fictional rows.
