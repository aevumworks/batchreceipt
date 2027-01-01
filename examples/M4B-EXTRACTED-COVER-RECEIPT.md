# Embedded cover versus downstream extracted image

A correct embedded JPEG does not prove the image selected by a media
application is correct. This independent acceptance tool checks both
the unique attached-picture stream and a separately saved, extracted
image. It does not modify the audiobook or launch any server.

The motivation is [Audiobookshelf #3697](https://github.com/audiobookshelf/audiobookshelf/issues/3697).
Credit sandreas for reporting the black cover and lieut-data for
investigating the stream ordering and the prior candidate
[#4988](https://github.com/audiobookshelf/audiobookshelf/pull/4988).
The public [v3.0.1 extractor source](https://github.com/audiobookshelf/audiobookshelf/blob/v3.0.1/server/utils/ffmpegHelpers.js#L46-L68)
selects the first video (`-map 0:v:0 -frames:v 1`). We ran these
selector options in actual FFmpeg 7.1.6 on four invented M4Bs
with AAC silence and generated geometric covers.

| Fixture | First video selected | Independent acceptance |
| --- | --- | --- |
| One 96×96 attached cover | 96×96 | matches |
| Ordinary 16×16 video followed by 96×96 attachment | 16×16 | extracted mismatch, embedded matches |
| One genuine 16×16 attached cover | 16×16 | matches |
| Two attached pictures | first 16×16 | ambiguous, single-cover contract fails |

An explicit copy of the unique attached picture matches all three
single-attachment fixtures. A separate same-size wrong red image also
fails despite matching dimensions and correct embedded data. This does
not imply that the largest artwork is always correct. Multiple-cover
semantics require a different approved contract.

**Scope:** the mixed sample is an ordinary video proxy, not a timed-thumbnail
reproduction (the disposition did not survive our muxer). No
Audiobookshelf service, library scanner, mobile app, or UI was run;
only the native selector command was tested. Do not infer released
server behavior or propose a universal upstream fix from this trial.

## Review your own local extracted artifact

Use FFmpeg/FFprobe and the source checkout:

```sh
python -S -B -m examples.m4b_extracted_cover_receipt approved.png book.m4b extracted.jpg --require-approved-sha256 APPROVED_SHA256
```

Pin the independent PNG reference before delivery. The embedded check
requires exact decoded non-rotated RGBA geometry and hash. The extracted
check requires exact geometry and compares every RGBA channel with two
independently chosen error bounds (default both zero). For a known
JPEG re-encode, explicitly choose `--max-mean-error 3 --max-channel-error 50`
only if that is an acceptable contract for the application; these are
illustrative demo bounds, not generic visual similarity thresholds.
The mean is an exact fraction, not a float. Exit 0 both pass, 1
difference, 2 unavailable. RGB/alpha byte-space comparison is not
perceptual similarity, orientation/color-profile verification or proof
of actual playback. Trusted stable local files only; input and pixel
limits are operational, not a sandbox.

```sh
python -S -B -m unittest examples.test_m4b_extracted_cover_receipt
python -B -m examples.m4b_extracted_cover_replay
```

[Native capture](m4b-extracted-cover-observed.json) records eight
actual CLI comparisons and an invalid approval control. The replay uses
stdlib-generated artwork and real FFmpeg/FFprobe; no external media.
The test checks expected outcomes rather than requiring identical JPEG
pixels across different FFmpeg versions.
