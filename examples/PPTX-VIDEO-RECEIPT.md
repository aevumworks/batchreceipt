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
