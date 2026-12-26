# Three requested video segments, only two delivered

A video editor or automated content pipeline can successfully run FFmpeg
yet deliver fewer clips than the timeline asked for. This experiment uses
the published, installation-free BatchReceipt beta.2, not a new release.

## Reproduce in a fresh directory

Requirements: Python 3.10+, FFmpeg and FFprobe (with libx264 available).
The following commands use a POSIX shell. Download the
[beta.2 zipapp](https://github.com/aevumworks/batchreceipt/releases/download/v0.1.0-beta.2/batchreceipt-0.1.0-beta.2.pyz)
as `batchreceipt.pyz` and verify its SHA-256 against the
[release checksums](https://github.com/aevumworks/batchreceipt/releases/tag/v0.1.0-beta.2).
No customer files, network inference, or installation are required after
downloading the zipapp.

Generate six seconds of synthetic video, with keyframes at 0 and 4 seconds:

```sh
ffmpeg -hide_banner -loglevel error -f lavfi \
  -i testsrc2=size=160x90:rate=10:duration=6 \
  -c:v libx264 -g 40 -keyint_min 40 -sc_threshold 0 \
  -pix_fmt yuv420p '片源 01.mp4'
ffprobe -v error -select_streams v:0 -skip_frame nokey \
  -show_entries frame=best_effort_timestamp_time \
  -of csv=p=0 '片源 01.mp4'
```

Declare the three requested outputs **before** running FFmpeg. Save this CSV
as `交付单.csv` in UTF-8 (a spreadsheet's UTF-8 BOM is also accepted).
The IDs are planned clip slots, not proof of clip contents.

```csv
input_id,path,kind
001,片段 000.mp4,nonempty
002,片段 001.mp4,nonempty
003,片段 002.mp4,nonempty
```

```sh
python batchreceipt.pyz --compile-contract '交付单.csv' --out '合同.json'
```

Try stream copying with a requested two-second segment time. Use a fresh
stage. This command intentionally returns 1, so run it separately rather
than placing it in a shell script that stops at the first error.

```sh
python batchreceipt.pyz --contract '合同.json' --stage '复制输出' -- \
  ffmpeg -hide_banner -loglevel error -i '片源 01.mp4' \
  -map 0:v:0 -c copy -f segment -segment_time 2 \
  -reset_timestamps 1 '{out}/片段 %03d.mp4' > copy.json
echo "$?"
```

For this particular constant-frame-rate fixture, re-encode the video with
keyframes at the requested cut times. This is a second, independent run
with a new stage, not a retry of just the missing filename.

```sh
python batchreceipt.pyz --contract '合同.json' --stage '重新编码' -- \
  ffmpeg -hide_banner -loglevel error -i '片源 01.mp4' \
  -map 0:v:0 -c:v libx264 -force_key_frames 'expr:gte(t,n_forced*2)' \
  -sc_threshold 0 -f segment -segment_time 2 -reset_timestamps 1 \
  '{out}/片段 %03d.mp4' > encode.json
echo "$?"
```

Check duration and frame counts independently:

```sh
for f in */*.mp4; do
  printf '%s: ' "$f"
  ffprobe -v error -select_streams v:0 \
    -show_entries stream=duration,nb_frames -of csv=p=0 "$f"
done
```

## Observed results

Linux, Python 3.12.16, FFmpeg/FFprobe 7.1.6, the published beta.2 zipapp
(SHA-256 `562cdc809b301d18117318ab93852fb2e5dc09f52203477103790c5a297d3971`).
The replay used a directory name containing spaces and Chinese characters,
and the CSV was exported with a UTF-8 BOM.

| Producer | FFmpeg exit | BatchReceipt exit | Present clips | Video duration / frame count |
| --- | ---: | ---: | ---: | --- |
| Stream copy | 0 | 1 | 2/3 | 4 s / 40, 2 s / 20 |
| Re-encode with forced keyframes | 0 | 0 | 3/3 | 2 s / 20 each |

The first receipt names slot `003` as missing; the second has no retry
candidates. FFmpeg's [segment muxer documentation](https://ffmpeg.org/ffmpeg-formats.html#segment)
explains the keyframe-dependent boundary behavior. This is not an FFmpeg
bug, nor is the encoding command a universal solution for arbitrary
timestamps, audio, variable frame rate or lossless delivery.

**Important:** BatchReceipt's `nonempty` check certifies neither duration
nor clip identity. In the stream-copy run, even clip slot `001` has the
wrong duration despite passing its file check. Fix the splitting process
and rerun with a fresh stage; do not assume rerunning only slot `003`
would fix the timeline. Independently validate exact source-frame ranges,
timing, audio and quality wherever they matter. The FFprobe observations
above are separate from the artifact receipt.

## Extra output segments

A separate case checks over-delivery rather than missing files. In the
current development source (not beta.2), two declared nonempty output
paths, clip-000.mp4 and clip-001.mp4, can be checked with `--exact-stage`.
On a POSIX shell, make a private temporary directory (`work=$(mktemp -d)`) and save the following contract as `"$work/contract.json"`:

```json
{"version":1,"inputs":[{"id":"0","artifacts":[{"path":"clip-000.mp4","kind":"nonempty"}]},{"id":"1","artifacts":[{"path":"clip-001.mp4","kind":"nonempty"}]}]}
```

Run this from the source checkout, using new stage paths each time:

```sh
python batchreceipt.py --contract "$work/contract.json" --stage "$work/example-clips" --exact-stage -- ffmpeg -v error -f lavfi -i testsrc2=size=64x64:rate=10:duration=6 -an -c:v libx264 -g 20 -sc_threshold 0 -f segment -segment_time 2 -reset_timestamps 1 '{out}/clip-%03d.mp4'
```

On FFmpeg 7.1.6/Linux (original generated test pattern, no audio), all
three clips were produced. Without `--exact-stage`, the receipt returned
0. With it, the receipt returned 1, producer exit 0, no retry IDs,
and `unexpected_files: ["clip-002.mp4"]`. The two expected artifacts
are still adequate. Approving or removing the extra is a separate
delivery decision, not an automatic producer rerun. Declaring all three
clips beforehand passes exact inventory. This counts paths, not clip
duration, frame identity, or semantic correctness.
