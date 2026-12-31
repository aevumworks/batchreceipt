# Preserve photo tags and localized captions

A photo copied or re-saved with identical decoded pixels can lose
its organized tags and multilingual captions. This is a local
synthetic photo-archive acceptance tool, not a verification of any
specific hosted photo-management application.

## Native evidence

Pillow 13.0.0 generated thirteen 32×32 synthetic PNGs (including a
different-pixel control). Eleven main metadata variants have identical
decoded RGB bytes. A default native re-save loses the XMP packet.
Reordered tag entries and language alternatives preserve the intended
metadata; loss of one duplicate tag, translation omission/change,
missing or empty tags, and an empty caption do not. A duplicate
language or duplicate XMP packet is ambiguous and unavailable.

## Review a trusted image delivery

An independently approved JSON plan includes the exact source file
SHA-256 and explicitly expected metadata:

```json
{"source_sha256":"APPROVED_SOURCE_SHA256","tags":["港口","night","夜景","night"],"captions":{"x-default":"Harbor","zh-CN":"夜港","ja":"夜の港"}}
```

Tags are a literal **multiset** (order ignored, duplicate multiplicity
retained). Captions are a literal language-key map (order ignored).
Use `null` for an absent selected property, empty array/object
for a present but empty container, or an explicit empty string
for an empty caption. This tool does not normalize language tags,
Unicode, whitespace, or general RDF equivalence.

```sh
python -B -m examples.png_xmp_receipt approved.png delivered.png plan.json --require-plan-sha256 APPROVED_PLAN_SHA256
```

Requires Pillow, and Python standard-library XML/PNG parsing. Native
Pillow reads the exact packet, independently corroborated by bounded
uncompressed iTXt parsing and CRC checks. The source and plan pins
must be chosen independently of the delivery. Each of pixels
(dimensions and decoded RGB hash), tags and captions is reported
separately; 0 = all match, 1 = differences, 2 = unavailable.

Scope: trusted local single opaque RGB8 PNG, 16 MiB file/8 million
pixel bounds, one uncompressed XMP iTXt under
`XML:com.adobe.xmp`, one simple RDF Description with dc:subject
Bag and dc:description Alt containing simple literals. Other
metadata, external sidecars, complete RDF graphs, EXIF, color
management and actual gallery rendering are outside the claim.
An absent packet and an absent selected property are equivalent for
the selected property only. Duplicate or unsupported encodings
are refused, not assigned a fake match. No files are altered.
Bounds are operational, not a sandbox.

## Replay

```sh
python -S -B -m unittest examples.test_png_xmp_receipt
python -m pip install Pillow==13.0.0
python -B -m examples.png_xmp_replay
```

17 actual CLI controls include independent positive acceptance
of empty versus absent fields, a duplicate packet and language,
changed pixels, and a wrong plan pin. Source and delivery bytes
remain unchanged. No external photos or real user data are used.
