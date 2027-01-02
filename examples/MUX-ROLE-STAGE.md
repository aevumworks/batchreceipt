# Role-preserving local remux, with staged acceptance

[The receiver](MUX-TRACK-ROLES.md) can distinguish a changed default subtitle from unchanged media. This companion performs an explicit mapping and disposition declaration, stages a new Matroska file in the destination directory, reads back each decoded track and checks both the approved content-role binding and requested order. Only then does it publish a new filename using an exclusive hard link.

Use Python, FFmpeg/FFprobe and an existing trusted local MKV (only FFV1, PCM16 and SubRip, up to eight streams, file budget 64 MiB, decoded byte/time limits). Create and independently approve the source receipt first as documented in the receiver, then keep both the original source SHA-256 and the approved JSON SHA-256.

```sh
python -S -B -m examples.mux_role_stage original.mkv approved.json new.mkv --source-sha256 SOURCE_SHA256 --plan-sha256 PLAN_SHA256
```

Optionally add `--order 0 2 1 4 3` for an explicit full permutation of five source indices. Keep the original file. Existing destinations, a changed source/plan, duplicate track content, unapproved roles, other nonzero disposition flags, failed remux/readback, or unavailable exclusive publication are refused (exit 2). The original file's digest is rechecked before publishing. Source and destination directories must remain stable/trusted; hard-link support is required. Exit 0 reports an independently checked result. No re-encoding was requested; no guarantee of chapter/attachment/general metadata, arbitrary codecs, exact packet bytes, color, timing or player behavior. This is not a sandbox or a general-purpose media archival tool.

Actual FFmpeg 7.1.6 qualification uses synthetic diagnostic video, two PCM tone streams and two fictional caption tracks. Eight native CLI calls: three accepted orderings including mixed stream types; five refused (source pin, plan pin, duplicate order, existing destination, wrong approved role). The existing destination and source bytes remain unchanged. Run `python -S -B -m examples.mux_role_stage_native` for replay. Three additional offline safety controls exercise existing paths, stale hash and source=destination without invoking FFmpeg.
