# Embedded PowerPoint video delivery

A video may be present in a PPTX while a slide references the wrong clip,
poster or timing node. An inventory of media files alone cannot establish
which clip is used. [python-pptx #1171](https://github.com/scanny/python-pptx/issues/1171)
also illustrates that playback options are not all exposed by the writer.

This read-only receipt follows the ordered presentation slide identities,
top-level named video pictures, both internal video/media relationships,
the poster relationship and each explicit shape-target volume. Compare
with a pinned contract of intended source MP4 and poster hashes and
volume declarations (0 to 100000). It does not run Office or promise
actual rendering, audio, autoplay, repeat, or player compatibility.

Try a real generated deck, four video placements using two original
silent 32×32 clips and two distinct poster images:

{"approved_sha256": "928d1ce357c93d4026d376b2df6b1b8c5f7852d189708250476dad98196678d2", "changed_slide_ordinals": [], "matched": true, "received_sha256": "778c840ffd41a0ec24a9039b8ee7ee57a2fc01fd3666164e56112e4ba04e4cf7", "slides": 2, "videos": 4}

The independent plan is derived from the four original source assets
and the intended slide/name/volume roster, not from the received deck.
Actual python-pptx 0.6.22 and 1.0.2 create correct controls. In each,
a video association swap, poster swap and volume change fail (exit 1),
despite the full media-member name/hash inventory remaining exactly
unchanged. Missing timing is refused (exit 2). Both native decks
pass unchanged (exit 0). The default volume is 80000, so a separately
approved 0-volume declaration also fails before any playback test.

Defaulting to user installation because normal site-packages is not writeable
Requirement already satisfied: python-pptx==1.0.2 in /opt/codex/runtimes/codex-primary-runtime/dependencies/python/lib/python3.12/site-packages (1.0.2)
Requirement already satisfied: Pillow>=3.3.2 in /opt/codex/runtimes/codex-primary-runtime/dependencies/python/lib/python3.12/site-packages (from python-pptx==1.0.2) (13.0.0)
Requirement already satisfied: XlsxWriter>=0.5.7 in /opt/codex/runtimes/codex-primary-runtime/dependencies/python/lib/python3.12/site-packages (from python-pptx==1.0.2) (3.3.5)
Requirement already satisfied: lxml>=3.1.0 in /opt/codex/runtimes/codex-primary-runtime/dependencies/python/lib/python3.12/site-packages (from python-pptx==1.0.2) (6.1.1)
Requirement already satisfied: typing-extensions>=4.9.0 in /opt/codex/runtimes/codex-primary-runtime/dependencies/python/lib/python3.12/site-packages (from python-pptx==1.0.2) (4.16.0)
{"correct": 0, "media_swap": 1, "missing_timing": 2, "poster_swap": 1, "volume": 1}

Scope: ordinary transitional PPTX, directly embedded MP4 and PNG/JPEG
posters, unique named top-level videos, explicit simple timing volume.
Grouped videos, external links and missing/ambiguous timing are
unavailable. No source or received file changes. The included video
assets were generated with FFmpeg color sources, no external footage
or audio. No claim about the audible effect of volume in an actual player.

## Set only the approved explicit volume declarations

A source-pinned companion changes existing numeric volume attributes in
a new output package. For the actual example, the desired plan requests
0, 100000, 25000 and 80000 across the four named placements:

{"changed_slides": 2, "changed_videos": 3, "output_sha256": "ac98bf7dbd79a1da0f080289d360cfef50770c22e99b755b499772dd827e12db", "source_sha256": "778c840ffd41a0ec24a9039b8ee7ee57a2fc01fd3666164e56112e4ba04e4cf7"}
{"approved_sha256": "6684853abc02efff7314dc8c80ae42e512eaf0e353aa8a6dcc5a351233a0ae85", "changed_slide_ordinals": [], "matched": true, "received_sha256": "ac98bf7dbd79a1da0f080289d360cfef50770c22e99b755b499772dd827e12db", "slides": 2, "videos": 4}

The adapter refuses media, poster, slide or shape changes, malformed or
ambiguous bindings, signatures under the standard XML-signature part path,
and nonexisting volume declarations. It patches just existing decimal
attribute tokens rather than serializing XML, so all other slide bytes
and ZIP member payloads are preserved. ZIP container bytes need not be
identical. A no-op returns the original bytes. The output is staged and
checked, then linked to an exclusive new path (no overwrite; unsupported
filesystems refuse). It does not guarantee physical sound or playback.

Four selective assignments on each of two actual releases produce eight
successful final-package receipts, each reapplicable without another
byte change. For 0.6.22, use Python 3.11 and Pillow 9.5.0; the older
release requires that Pillow range and Python 3.12's source build failed
in CI. The 1.0.2 case uses Python 3.12 and Pillow 13.0.0. Both runtime
identities were verified in the corrected local replay.

{"cases": [{"changed_members": ["ppt/slides/slide1.xml"], "changed_slides": 1, "changed_videos": 1}, {"changed_members": ["ppt/slides/slide2.xml"], "changed_slides": 1, "changed_videos": 2}, {"changed_members": ["ppt/slides/slide1.xml", "ppt/slides/slide2.xml"], "changed_slides": 2, "changed_videos": 3}, {"changed_members": [], "changed_slides": 0, "changed_videos": 0}], "pillow": "13.0.0", "pptx": "1.0.2"}
