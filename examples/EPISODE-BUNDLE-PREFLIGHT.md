# Check media episode bundles before changing library names

The episode-only preflight needs a path list. This companion takes one
explicit local library directory, enumerates a bounded ordinary tree, and
reviews videos with subtitle and audio companions together. It never reads
media bytes, modifies paths, contacts a server, or invokes a rename command.

```sh
python -B -m examples.episode_bundle_preflight /path/to/library
```

Run on a trusted, stable directory above the show and Season N folders.
Output includes local filenames: keep the report private if the collection is
private. It proposes SxxEyy candidates for the narrow comma-label pattern,
checks existing destinations including directories, and retains exact
sidecar suffixes for a unique literal same-folder stem owner. It never
decides language or flags. Multiple possible owners, orphan sidecars,
uncertain names, repeated episode identities, and occupied or colliding
candidates need review. Candidate names are not a declaration of safe rename.
Exit 0: reviewed names passed; 1: review/unassessed; 2: unreadable or outside
bounds. The 8,192-entry and depth-8 budgets include other directory entries;
symlinks/reparse points and special entries are reported unassessed without
intentional traversal. This is not a sandbox for hostile concurrent trees.
Only listed video and external subtitle/audio extensions are checked; other
artwork and metadata companions are not inferred.

## Why coordinated names matter

Jellyfin's [external files documentation](https://jellyfin.org/docs/general/server/media/external-files/)
describes the video basename plus external track suffixes. Renaming an
episode alone can leave its track names referring to the old stem. For the
reported comma-label issue and native source-level regex evidence, see
[episode name preflight](EPISODE-NAME-PREFLIGHT.md).

## Actual filesystem controls

The tests created eight invented files and a destination directory, checked
the original file byte hashes, reported the occupied subtitle candidate and
an unrelated subtitle, and preserved language/title suffix strings. A
second actual 11-season directory tree contains 165 invented video files and
495 external tracks: the independent candidate roster has all 660 names,
all companions associated and no identity collision. The original inventory
is unchanged. Ambiguous literal prefix controls and symlink handling are
tested separately. These are filesystem/name controls, not playable media or a
deployed Jellyfin import.

```sh
python -S -B -m unittest examples.test_episode_bundle_preflight examples.test_episode_name_preflight
```
