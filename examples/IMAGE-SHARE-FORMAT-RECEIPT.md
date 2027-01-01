# Check mobile-shared image file formats

[Immich #34592](https://github.com/immich-app/immich/issues/34592) reports a WebP preview delivered with a .jpg name on iOS. The public v4.0.1 [mobile repository source](https://github.com/immich-app/immich/blob/v4.0.1/mobile/lib/repositories/asset_media.repository.dart#L137-L148) assigns a literal -preview.jpg display name; the download task uses that name and selects the preview URL. This is static source inspection, not an iPhone or live Immich server reproduction.

Check up to 32 explicitly named local files before archival, sharing or upload:

```sh
python -B -m examples.image_share_format_receipt share-preview.jpg other.webp
```

Default requires Pillow to open and decode a bounded, single-frame JPEG, PNG or WebP. Signatures and filename suffixes are checked separately; JPEG aliases (.jpg, .jpeg, .jpe) are equivalent. Exit 0 all pass, 1 recognized format/suffix mismatch, 2 one or more unavailable. A known signature mismatch remains visible even if another file cannot be decoded. A missing path never suppresses later findings. The optional --signature-only performs header checks with the standard library; it does not claim valid compressed pixels, MIME transfer, or complete container integrity. Unknown suffixes and unsupported/animated formats are unavailable, not guessed. Max 64 MiB/file and 16M pixels per decoded file. No conversion, renaming, upload or original mutation.

The local native replay uses actual Pillow 13.0.0 and Sharp 0.35.6 encodings (two sizes, three formats, two writers), copies their exact bytes under each of three extensions and compares independent Pillow and Sharp decoding. All 36 named files are actual library-generated images: 12 correct names and 24 deliberately mislabeled names. Each batch also contains an absent control. No actual mobile session, private photos, or server requests.

```sh
python -S -B -m unittest examples.test_image_share_format_receipt
python -B -m unittest examples.test_image_share_format_receipt
python -B -m examples.image_share_format_native
```

## Try real delivered images

The [mislabeled preview](image-share-format-demo/preview.jpg) and [correctly named preview](image-share-format-demo/preview.webp) are exactly the same actual WebP bytes; the [JPEG control](image-share-format-demo/original.jpg) is independently encoded.

```sh
python -S -B -m examples.image_share_format_receipt --signature-only examples/image-share-format-demo/preview.jpg examples/image-share-format-demo/preview.webp examples/image-share-format-demo/original.jpg
```

Expected exit 1, ordered results review/pass/pass. Omit --signature-only with Pillow installed to also decode each actual image.

## Offline browser review and corrected-name copy

Download the [single HTML file](image-share-format-offline.html) and open it locally in Chrome. Choose up to 32 local files (16 MiB each), or try the built-in invented sample. The header receipt matches the command-line signature-only mode; no claim of complete integrity. For a known mismatch, select **Save matching-suffix copy**. The browser first attempts local decoding and checks the decoded dimensions, then downloads the same original bytes under the corresponding extension. It never re-encodes or modifies the source. An unavailable decode makes no copy. This optional user-triggered download is not a claim about every frame or decoder's behavior; only tested on local Chromium, not native Android/iOS.

The [browser capture](image-share-format-browser-observed.json) verifies sample and malformed/unknown inputs, exact signature receipt parity, successful byte-identical WebP copy with the corrected name, refusal to copy a truncated PNG, and zero HTTP(S) requests at a 390 × 844 viewport. No Node, Python or server is needed to use the HTML. Rebuild with `python -S -B examples/build_image_share_format_html.py`.
