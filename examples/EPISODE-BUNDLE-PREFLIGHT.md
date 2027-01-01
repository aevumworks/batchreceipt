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

## Download and run without cloning the repository

Download [the standalone 12 KiB Python application](media-bundle/media-bundle.pyz).
It requires Python 3.10+ but no other installed packages, account, server,
or media decoder. Its source modules plus the repository MIT license are
included, and the deterministic archive is verified byte-for-byte in CI.

SHA-256: `8f87b1359dae456ef647d40d3ae1799362b97f6651840b076dc60eae1ddcd2cd`.

```sh
python -I -S -B media-bundle.pyz demo
python -I -S -B media-bundle.pyz scan "/path/to/library"
python -I -S -B media-bundle.pyz scan "/path/to/library" --json
```

The demo shows an invented invalid pair and its coordinated candidate and
does not scan the disk. Use scan for one trusted local media root. The
default report shows up to 20 review rows, counts remaining rows, and labels
all suggestions as candidates only. The JSON mode returns every row and
unassessed entry. The exit codes retain the original scan contract. On
Windows, use `py -3` if that is how Python is installed.

The archive can be rebuilt without network access at an unused destination:
```sh
python -B -m examples.build_media_bundle_zipapp ./rebuild.pyz
```
