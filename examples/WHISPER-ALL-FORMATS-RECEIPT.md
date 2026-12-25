# Whisper: one completed input does not mean the entire batch completed

This guide is for an existing local Whisper CLI workflow. It does not
download a model or evaluate transcript quality.

For a Whisper version supporting TXT, VTT, SRT, TSV, JSON and JSONL
outputs, choose two recordings with distinct basenames. In this
example they are `good.wav` and `partial.wav`. Create an explicit UTF-8
CSV plan (adjust identities and names to the actual recordings):

```csv
input_id,path,kind
good,good.txt,file
good,good.vtt,file
good,good.srt,file
good,good.tsv,file
good,good.json,json
good,good.jsonl,file
partial,partial.txt,file
partial,partial.vtt,file
partial,partial.srt,file
partial,partial.tsv,file
partial,partial.json,json
partial,partial.jsonl,file
```

With the portable [beta.2 zipapp](https://github.com/aevumworks/batchreceipt/releases/tag/v0.1.0-beta.2)
and your already installed Whisper and local model:

```sh
python batchreceipt-0.1.0-beta.2.pyz --compile-contract all-formats.csv --out all-formats.json
python batchreceipt-0.1.0-beta.2.pyz --contract all-formats.json --stage transcripts -- whisper good.wav partial.wav --model /path/to/local-model.pt --output_format all --output_dir "{out}"
```

Use a new stage for each run. The contract must declare only the
formats your installed version actually emits. The `file` check
accepts an empty regular file, since silence can legitimately produce
no text or JSONL records. `json` also checks that the document parses.

## Observed boundary

At the proposed [Whisper PR #2959](https://github.com/openai/whisper/pull/2959)
head [6786710](https://github.com/aevumworks/whisper/commit/6786710f3dd3a740db462833e5f4f39011e7a24f),
a contributor reported partial-output behavior with `--output_format
all`. We independently replayed the actual CLI function, actual
FFmpeg audio loader and actual writers from that pinned snapshot in a
small offline adapter. Model loading and transcription were stubbed;
the audio files were generated 0.1-second silent WAVs. The adapter
created a same-named directory at `partial.json` inside its own new
stage to simulate a writer obstruction, not in a real user's output.

| Cases | Whisper producer exit | BatchReceipt exit | Retry candidates |
|---|---:|---:|---|
| Complete input alone | 0 | 0 | none |
| Partially written input alone | 1 | 1 | partial |
| Partial then complete | 0 | 1 | partial |
| Complete then partial | 0 | 1 | partial |

In both mixed cases TXT, VTT, SRT and TSV for the partial input were
regular files; JSON was not a regular file, JSONL was missing. The
other input's six artifacts passed. A real CSV-compiled contract
repeated the latter mixed-case result using the published beta.2
zipapp. This tests delivery accounting rather than model inference.

The upstream proposal intentionally leaves the mixed-batch exit code
at zero. BatchReceipt adds a per-input report without changing that
producer behavior. It does not replace Whisper's diagnostics, infer
which artifacts you wanted, automatically retry a recording, or
measure transcript accuracy. The upstream proposed change was not
assumed merged for this experiment.

## Native package replay

The earlier adapter-based result was independently reproduced with
the actual imported Whisper package. At the updated PR head
[c0c7810](https://github.com/aevumworks/whisper/commit/c0c781076ad170450a1808fcd8e909c7913d5ccb),
the reviewer-requested three cases are now in its CLI test suite.
A native CPU run passed 19 selected CLI, audio, tokenizer and
normalizer tests (including all three new cases), with real
FFmpeg and actual format writers and synthetic transcription.
No model checkpoint was downloaded or executed.

For readers who already have a trusted Whisper CPU development
environment and the released beta.2 portable app, run the complete
[optional native receipt replay](whisper_native_receipt_replay.py):

```sh
git clone --depth 1 --branch fix/cli-all-inputs-failed-exit https://github.com/aevumworks/whisper.git whisper-pr
git -C whisper-pr rev-parse HEAD
python examples/whisper_native_receipt_replay.py --whisper-checkout whisper-pr --app batchreceipt-0.1.0-beta.2.pyz
```

The replay requires exactly the pinned commit above and a clean
checkout; if the branch advances, obtain that exact revision instead.
It independently checks the portable app's published SHA-256
and runs its CSV compiler and batch acceptance entry point in each
of the four cases. The fixed temporary wrapper imports the actual
CLI, stubs model loading and transcription, and calls the actual
audio decoder and format writers. Every generated artifact remains
in a new temporary stage. It does not install dependencies or
execute model inference.

Measured with CPython 3.12.16, CPU-only PyTorch 2.5.1+cpu, FFmpeg 7.1.6:

| Input order | Producer exit | Released batchreceipt.pyz exit | Retry |
| --- | ---: | ---: | --- |
| good | 0 | 0 | none |
| partial | 1 | 1 | partial |
| partial, good | 0 | 1 | partial |
| good, partial | 0 | 1 | partial |

The actual native controls reproduced all prior rows. In both mixed
orders the good input's six paths pass; the partial input's first
four pass, JSON is not a regular file and JSONL is absent. The
replay explicitly checks these six artifact outcomes, not only
the aggregate exit. This is useful where the existing producer's
mixed-batch exit semantics differ from the desired delivery
acceptance contract. It is not a claim of actual ASR performance,
and the upstream PR remains an independent proposal.
