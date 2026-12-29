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
media-validation or timing/sync certificate. The current capture helper
buffers decoded data before enforcing the fixture size limit; use only
these bounded synthetic samples, not untrusted or large media.

```sh
python -m pip install moviepy==2.2.1
# Install FFmpeg and FFprobe from your platform's supported packages.
python -B -m examples.mux_stream_identity_replay
python -S -B -m unittest examples.test_mux_stream_identity_receipt
```

[Recorded observations](mux-stream-identity-observed.json).
