# Did a sidecar deliberately clear its face roster?

[Immich #34640](https://github.com/immich-app/immich/issues/34640)
reports that clearing the last imported face does not clear stored faces.
A sidecar with **no region declaration** is not necessarily a sidecar
with an explicitly empty list. This is a local file-level receipt,
not a test of Immich's database or a proposed deletion policy.

Real ExifTool 13.69 read five synthetic MWG XMP sidecar files, including
an absent list, an explicit empty bag, one name, three names (including a
duplicate), and a Unicode name. Its flattened RegionName/RegionType
output is identical for absent and empty lists. Its structured output
distinguishes missing RegionInfo from RegionInfo.RegionList set to an
empty string. [Recorded actual reads](xmp-face-roster-observed.json).

Prepare an independently approved plan: `{"state":"present","names":[]}`
means an explicit empty collection; `{"state":"absent","names":[]}` means
no selected declaration. Non-empty lists use an array of exact names.
Multiplicity is retained, order is ignored. Names are not person IDs.

```sh
python -S -B -m examples.xmp_face_roster photo.xmp approved.json \
  --require-plan-sha256 APPROVED_PLAN_DIGEST
```

Exit 0 means the selected declarations match, 1 means a mismatch, and
2 means unsupported or unavailable evidence. The selected profile is
UTF-8 MWG Regions/RegionList with one RDF Bag or Seq, direct
named Face items (element or attribute Type/Name), and no alternate
region structure. No recognition, geometry, embedded EXIF, non-face
regions, database state, or authorization to remove faces is verified.
Read-only, limited to 1 MiB per input; no photos uploaded or changed.
All capture names are invented.

Run locally with the standard library:

```sh
python -S -B -m unittest examples.test_xmp_face_roster
python -B -m examples.xmp_face_roster_native /path/to/exiftool
```

The optional native replay uses the official
[ExifTool 13.69 source](https://github.com/exiftool/exiftool/tree/13.69)
with Perl and checks unchanged input bytes.
