# Check a filename transform before copying

Normalizing Unicode or lowercasing filenames can collapse distinct source
identities. A copy tool may still return success. This matters when moving
creative archives and multilingual filenames between systems. We tested
the official checksum-verified rclone 1.76.1 Linux executable, using its
[documented transforms](https://github.com/rclone/rclone/blob/v1.76.1/lib/transform/transform.md)
on seven tiny invented local source/empty-destination pairs, no remote or
existing user file.

All seven actual copy commands returned exit 0. Three injective
transforms (NFC, NFD, ASCII lowercase) each delivered two correct files.
For each corresponding three-file collision control, only two files
were delivered. A seventh control merges two differently cased source
directories and retains both file bytes but loses the distinction
between parent directory identities. The strict preflight catches all
four cases. Source bytes stay unchanged; no claim about transfer order,
which file wins, or any macOS/Windows filesystem equivalence.

The tool independently transforms every explicit relative file path and
implied directory component, checking for file/file, directory/directory
and file/directory collisions. It provides the proposed mapping for an
injective plan, and can independently compare exact target paths and
content hashes in an actual delivered roster. It never copies, deletes,
walks directories, runs rclone or accesses the source files itself.

```sh
python -S -B -m examples.name_transform_preflight examples/name-transform-demo/unique.json --require-plan-sha256 65d37dcc5c489e9d3af903e0154809c6a9fd4a7e6ec53fccd6a3d451aebfba8f --observed examples/name-transform-demo/delivered.json
python -S -B -m examples.name_transform_preflight examples/name-transform-demo/collision.json --require-plan-sha256 8479f4899a7721b5fada8ea19947310b15060a074016910fe671c1047f03eb5e
```

The second intentionally exits 1. Source plan must be independently
approved before the transfer; each file has path and SHA-256, and the
transform is NFC, NFD or ASCII-only lowercase. Unicode normalization
uses the Python runtime's Unicode data, not a filesystem comparator.
Implied directories only, no empty-directory, symlink, case-insensitive
volume or arbitrary rclone transform semantics. This is a deliberately
strict policy that refuses even a non-destructive directory merge.
Exit 0 approved/accepted, 1 conflict or output mismatch, 2 unavailable.
The actual delivered JSON is captured from a native copy control.

```sh
python -S -B -m unittest examples.test_name_transform_preflight
python -S -B -m examples.name_transform_native /absolute/path/to/rclone
```

## Preserve both files instead of picking a winner

The separate archive adapter is an explicitly selected disambiguation
policy, not an automatic retry of a failing copy. At each original
parent directory it reserves all normalized sibling names, gives
every colliding sibling a stable suffix derived from its original
UTF-8 path, and allocates separate directories before allocating their
children. Existing base names are reserved even if they resemble
generated suffixes. Full original-to-target mapping accompanies every
file and implied directory in the ZIP.

For the three-file NFC collision example, the previously missing file
and its sibling both survive under distinct normalized names. Try the
actual preserved archive without installing packages:

```sh
python -S -B -m examples.name_transform_archive examples/name-transform-demo/collision.json --require-plan-sha256 8479f4899a7721b5fada8ea19947310b15060a074016910fe671c1047f03eb5e preview
python -S -B -m examples.name_transform_archive examples/name-transform-demo/collision.json --require-plan-sha256 8479f4899a7721b5fada8ea19947310b15060a074016910fe671c1047f03eb5e review examples/name-transform-demo/collision-preserved.zip
```

Export from a chosen local POSIX source root using an independently
approved file roster:

```sh
python -S -B -m examples.name_transform_archive examples/name-transform-demo/collision.json --require-plan-sha256 8479f4899a7721b5fada8ea19947310b15060a074016910fe671c1047f03eb5e export /chosen/source/root --out preserved.zip
```

The export reads only explicit listed regular files, verifies their
approved byte digests and refuses symlink traversal within the chosen
root. It stages a new verified ZIP and links it to an exclusive path;
it never updates a destination tree or changes source files. This is
bounded to 16 MiB source payload; no empty-directory, metadata, file
permissions or full macOS/Windows portability guarantee. Preview and
ZIP review are dependency-free and do not touch the source tree.

Across the same seven local source fixtures, all seventeen original
file payloads are retained and independently checked in new ZIPs.
The original three problematic copies lost three file identities;
the archive also preserves the separate parents in the directory-merge
case. This is one deterministic naming policy, not a claim that
renaming without explicit mapping is always acceptable.
