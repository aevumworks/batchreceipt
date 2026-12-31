# Audiobook and long-form audio chapter delivery receipt

A finished M4B may play the same audio while its chapter navigation has
changed. This matters when exporting long-form narration, podcasts,
or an owned audiobook library to a personal media server.

## Actual native evidence

FFmpeg 7.1.6 generated six seconds of synthetic silence, then copied
the audio stream into six M4B files with an independent chapter plan.
Decoded mono PCM hashes were equal for every file, yet five chapter
contracts failed: no chapters, shifted boundary, wrong title,
swapped titles and an intended sub-millisecond boundary. The correct
file passed. In the sub-millisecond case, the requested 1.250123 s
boundary was reported at 1.25 s by the native probe. The approval
requires the original time, so the difference is reported, not rounded
away. A wrong approval pin returns unavailable.

No external or copyrighted audio is used. This study does not exercise
Audiobookshelf or any other hosted player. Native playback engines may
interpret containers differently.

## Review a delivered trusted local MPEG-4 file

The independent approved file lists ordered chapter titles and integer
microsecond positions:

```json
[{"title":"Opening","start_us":0,"end_us":1250000},
 {"title":"第二章","start_us":1250000,"end_us":3750000},
 {"title":"Ending","start_us":3750000,"end_us":6000000}]
```

```sh
python -S -B -m examples.m4b_chapter_receipt approved.json delivered.m4b --require-approved-sha256 APPROVED_SHA256
```

The receiver requires FFprobe. It compares the exact rational positions
derived from the reported native integer ticks and time base, not
rounded display strings. Titles are literal, ordered, and may be empty;
a missing title differs from empty. Exit 0 means the chapter contract
matches, 1 different, 2 unavailable. The CLI does not modify files.
It validates the chapter roster, **not audio fidelity**; the replay
separately compares decoded audio hashes only for its synthetic fixture.

Trusted local M4B/M4A/MP4 only, 512 MiB and 10,000 chapters, up to 30 days.
Bounds are operational, not a sandbox. An approved chapter plan must
contain nonoverlapping ordered positive intervals.

## Reproduce

```sh
python -S -B -m unittest examples.test_m4b_chapter_receipt
python -B -m examples.m4b_chapter_replay
```

The archived report and native CI check semantic verdicts and exact
native rational times independently of the FFmpeg version string.
