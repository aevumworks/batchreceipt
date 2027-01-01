# Check explicit episode names before importing a media library

A read-only preflight for a JSON list of relative media paths. It identifies
explicit Season/Episode labels separated by a comma, disagreed parent seasons,
duplicate episode identities, and candidate filename collisions. It uses
case-folded NFC collision keys conservatively and never opens media or renames
anything. Unsupported naming conventions are marked unassessed, not passed.
The roster must include all files relevant to collision review; multiple versions
of an episode may legitimately share its identity, so review rather than delete.

```json
[
  "Demo/Season 05/Season 05, Episode 01 One.mkv",
  "Demo/Season 05/Season 05, Episode 02 Two.mkv",
  "Demo/Season 05/S05E03 Three.mkv"
]
```

Save the list as roster.json, then run:
```sh
python -B -m examples.episode_name_preflight roster.json
```

Exit 0: all supported names passed; 1: review required; 2: invalid roster.
Candidates are suggestions, not rename instructions. The checker only supports
single explicit episodes, selected video extensions, and Season N directories.
No metadata provider, video decoder, or Jellyfin server is accessed.

## Evidence
[Jellyfin issue 19062](https://github.com/jellyfin/jellyfin/issues/19062)
reports misplaced episode numbers for comma-separated labels. We ran three
exact regex expressions from the pinned
[NamingOptions.cs](https://github.com/jellyfin/jellyfin/blob/8d9b2e8f7a75476ef4a9830960d8a38991f7144a/Emby.Naming/Common/NamingOptions.cs)
(Git blob 097f52aae3c4c89d9fe2fe27ca762ddd2da70384) using .NET 11.0.100.
The source-level first-match probe selected the fallback for nine comma paths;
eight parsed the wrong number, while nine space-only and nine SxxEyy names
all produced the intended episode. This is a native regex probe, not a
full-server or actual library scan reproduction. Earlier expressions outside
the three tested rules are not modeled. The upstream reporter already intends
a fix, so no duplicate PR was submitted.

The [native probe](jellyfin_episode_regex_native.cs) expects the exact
NamingOptions.cs as its first argument. Run it in a .NET 11 console project,
with no packages, and compare the [27 observations](jellyfin-episode-regex-observed.json).
The independent preflight's 165-file synthetic roster test confirms candidate
identities remain distinct and unchanged. It does not establish that the server
will import every filename, nor inspect files not listed.
