# Verify the delivered audiobook cover

A lossless audio remux can silently strip the artwork; matching decoded
audio hashes alone do not establish a complete personal media delivery.

## Native evidence

FFmpeg 7.1.6 produced eight local synthetic M4B files with the same
decoded PCM hash. The original and a full-stream remux preserved the
approved cover. Six others did not: missing artwork, audio-only remux,
wrong color, two attached pictures, altered alpha, and a 16×64 picture
whose RGBA byte sequence is identical to the approved 32×32 picture.
The last case demonstrates why raw pixel hashing must include geometry.

## Review your own trusted files

From the repository root, with Python, FFmpeg and FFprobe available:

```sh
python -S -B -m examples.m4b_cover_receipt approved.png delivered.m4b --require-approved-sha256 APPROVED_SHA256
```

Pin the independent reference PNG's file SHA-256 before delivery.
The receiver expects exactly one video stream marked attached_pic, and
compares its first decoded, non-auto-rotated RGBA frame dimensions and
hash against the reference. Exit 0 = match, 1 = different, 2 = unavailable.
A wrong pin is unavailable rather than a false match.

This is precise pixel equality under the installed FFmpeg decoder,
not perceptual similarity, color-management, orientation, metadata,
audio fidelity or actual player validation. The synthetic replay checks
audio equality separately. No external or copyrighted audio is used,
and no hosted media-server behavior is tested. It reads trusted local
PNG and MPEG-4 files only; the file, pixel and time bounds are operational
limits, not a security sandbox. Files remain unchanged.

## Reproduce

```sh
python -S -B -m unittest examples.test_m4b_cover_receipt
python -B -m examples.m4b_cover_replay
```

No external Python packages are needed. The archived report retains
the exact local PCM hash; CI compares independent decoded-image
receipts and verdicts and checks that all generated audio hashes match
within that run, without assuming identical AAC encoder versions.
