# Merging video and audio can silently select both wrong streams

[MoviePy #2657](https://github.com/Zulko/moviepy/issues/2657) reports
default FFmpeg stream selection when both inputs already include audio
and video. We ran actual MoviePy distribution 2.2.1 (its module reports
2.1.2), system FFmpeg/FFprobe 7.1.6, with tiny lossless FFV1/PCM
Matroska diagnostic fixtures. The video inputs use different solid
colors and the audio inputs distinct nonmusical test tones.

Nine pairs vary intended vs other video sizes and audio channel counts,
including equal-size/equal-channel cases. All nine merges complete,
but seven of nine native outputs select the wrong video and/or audio:
six wrong video, three wrong audio, two both. Explicit mapping of
the intended input streams matches all nine controls.

In the distribution tested, `ffmpeg_merge_video_audio(video,audio,...)`
passes the audio input first and the video input second. The control
therefore uses `-map 1:v:0 -map 0:a:0 -c copy` with that input order.

The independent receiver compares decoded RGB24 frame bytes, dimensions
and frame counts, and decoded interleaved PCM-s16le bytes, channels,
sample rate and sample counts to separately captured intended streams.
Even the same dimensions/channels do not prove content identity.
The receipt is a small lossless-fixture reference, not an arbitrary
media-validation or timing/sync certificate. The capture helper now hashes stdout incrementally; its byte/time limits
apply to the Python capture, not all decoder internal allocations.
Do not use it as a sandbox for untrusted media.

```sh
python -m pip install moviepy==2.2.1
# Install FFmpeg and FFprobe from your platform's supported packages.
python -B -m examples.mux_stream_identity_replay
python -S -B -m unittest examples.test_mux_stream_identity_receipt
```

[Recorded observations](mux-stream-identity-observed.json).

## Use a bounded local decoded-stream receipt

For approved, stable local Matroska files, each containing exactly one
video and exactly one audio stream, independently capture the intended
sources before the merge (requires FFmpeg and FFprobe, not MoviePy):

```python
from examples.mux_stream_identity_receipt import capture
video = capture("intended-video.mkv")
audio = capture("intended-audio.mkv")
approved = {"video": video["video"], "audio": audio["audio"]}
# Save as approved.json and independently retain its SHA-256.
```

```sh
python -S -B -m examples.mux_stream_identity_receipt delivered.mkv --approved approved.json --require-plan-sha256 APPROVED_SHA256 --max-decoded-bytes 67108864 --seconds 30
```

Exit 0 matches, 1 mismatch, 2 evidence unavailable. Each decode's
byte budget refuses excess bytes rather than accepting a truncated prefix;
the deadline applies per child subprocess. The probe is separately bounded.
The two inputs and output are never modified. Original files must remain
stable throughout capture; a stat comparison is not an atomic snapshot.
This helper does not validate frame timestamps, audio/video synchronization,
color metadata, all codecs, or decoder memory/RSS.

A real 180-frame 256×256 diagnostic clip decodes to 35,389,440 RGB bytes.
Streaming and buffered SHA-256 agree. Local Python tracemalloc peak
was 70,911,665 bytes buffered versus 143,263 bytes streaming (not total
process memory). A 4 MiB cap refuses that same clip. Seven actual CLI
checks also reject wrong same-shape audio/video, a stale pin and an
insufficient decode budget, while the approved merge passes.

Two additional native receiver controls preserve the correct first video
and audio but add an extra audio stream, or omit the required audio
stream. Both are refused (exit 2); matching the first streams is not
proof that the delivered stream roster is correct.
