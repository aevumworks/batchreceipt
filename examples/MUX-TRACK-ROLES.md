# Preserve the meaning of Matroska tracks across remux

All decoded content can remain identical while playback defaults change. Actual FFmpeg 7.1.6 generated a fictional FFV1 video, two distinct PCM16 diagnostic tones and two SubRip text tracks. The approved source had no default subtitle; only the Japanese-label subtitle was forced. Bare stream-copy remux, in original or reversed track order, added a default subtitle flag. This is observed tool behavior, not necessarily an FFmpeg defect: automatic disposition selection is legitimate in other workflows.

Nine native remux comparisons: eight preserve the complete decoded payload roster, but six of those change at least one language/title/default/forced binding (including both bare remuxes). Explicit disposition controls preserved all five intended tracks in original and reversed order. A ninth deliberately omits a subtitle. A receipt based only on decoded stream bytes or stream counts cannot distinguish metadata binding failure.

## Read-only verifier

With local FFmpeg/FFprobe and Python, on stable trusted MKV inputs using only FFV1, PCM s16le and SubRip (up to eight total streams):

```sh
python -S -B -c "import json; from examples.mux_track_roles_receipt import capture; print(json.dumps(capture('approved.mkv')))" > approved.json
# Independently retain approved.json's SHA-256 after verifying that the source is correct.
python -S -B -m examples.mux_track_roles_receipt delivered.mkv approved.json --sha256 APPROVED_SHA256
```

Exit 0 match, 1 mismatch, 2 unavailable or ambiguous evidence. Reorder is allowed; identity is decoded kind, geometry/rate/channel count, byte count and SHA-256. Duplicate identical stream identity is refused because these observations cannot bind roles unambiguously. The exact approval is independent of stream index. Subtitle export includes its decoded text and SRT timestamps, not all original subtitle format features. PCM16 and RGB24 decoded equivalence isn't proof of every original field, audio layout, video timestamps, synchronization, color metadata or actual player selection. Stable sources only; bounded capture, not a sandbox for untrusted media. No provider, user media, or copyrighted music involved.

Reproduce fictional comparisons with `python -S -B -m examples.mux_track_roles_native`; local results are in [recorded observations](mux-track-roles-observed.json). The two bare remux outcomes are recorded rather than imposing one version's automatic disposition behavior on every release; explicit controls and deliberate mismatches must hold.
