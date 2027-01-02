# BatchReceipt

[![Cross-platform tests](https://github.com/aevumworks/batchreceipt/actions/workflows/test.yml/badge.svg)](https://github.com/aevumworks/batchreceipt/actions/workflows/test.yml)

**Exit zero is not a delivery receipt.** Check which artifacts an existing CLI actually delivered for each input, identify incomplete inputs, and verify a separate recovery stage. No new workflow engine required.

A tool can exit 0 while silently omitting one output or overwriting a same-named file. BatchReceipt compares the actual outputs to an independently declared contract and identifies the missing or incorrect input. It does not automatically authorize or run retries.

**中文：** 批处理成功退出，不代表文件全部交付。按输入 ID 核对每个应产出的文件，发现漏件或错件；单独验收补交，不自动重跑。

[Choose a use case and a working example](examples/README.md) · [Full research evidence, commands and limitations](REFERENCE.md)

**Media library check:** [download the independent portable episode and external-track preflight](examples/media-bundle/media-bundle.pyz) or read the [usage and limits](examples/EPISODE-BUNDLE-PREFLIGHT.md). It does not rename or upload media.

## Try the beta.2 preview (no installation)

**Python 3.10+**, no runtime packages, account, model API, or repository
checkout. Download [the 16.6 KiB standalone application](https://github.com/aevumworks/batchreceipt/releases/download/v0.1.0-beta.2/batchreceipt-0.1.0-beta.2.pyz)
into a new folder and run:

```sh
python batchreceipt-0.1.0-beta.2.pyz --demo
```

Use `python3` if that is your Python command, or `py -3` on Windows.
Current source builds identify themselves as development version
`0.1.0b3.dev0` (use `python batchreceipt.py --version`,
`batchreceipt --version`, or `python batchreceipt-source.pyz --version` for
a newly built zipapp). The published beta.2 wheel remains version
`0.1.0b2`; its files and checksums are unchanged. A dev build is not
a new release or a PyPI publication. Record the source commit or built
artifact SHA-256 as well if exact reproducibility matters.

The [beta.2 release page](https://github.com/aevumworks/batchreceipt/releases/tag/v0.1.0-beta.2)
also provides an installable wheel, SHA-256 checksums and the
[verified release CI run](https://github.com/aevumworks/batchreceipt/actions/runs/51785071456).
This is a pre-release on GitHub, not a PyPI publication.

[Which commands are in beta.2 versus development?](examples/PREVIEW-CAPABILITIES.md) · [Reproducible development zipapp builds](examples/PORTABLE-CHECKOUT-REPRODUCIBILITY.md)
The fixed beta.2 zipapp does not support `--version`; use its published
SHA-256. Newer acceptance flags and digest contracts require the source
build. The linked compatibility table was tested on both real zipapps.

The demo runs three local synthetic producers, all exiting zero.
Look for `demo_ok: true`: a complete delivery passes, a missing file
and a present JSON file with the wrong identity both identify input
`b` for retry. The demo cleans up only its own temporary files. Use a clean new folder and
a trusted Python environment; the published beta.2 does not include the
source demo child-process import-path isolation described below.

中文版：下载上面的便携版，直接运行 `--demo`。三个模拟任务都返回
退出码 0，但回执能区分完整交付、漏文件和错误身份，后两种都指出
需要重跑的输入 `b`。不用安装依赖，也不读取你的资料。


## Try an actual partial delivery (development source)

[Download the source ZIP](https://github.com/aevumworks/batchreceipt/archive/refs/heads/main.zip), extract it into a new directory and run these **local fictional** examples from its root. No third-party packages are needed.

```sh
python -I -S batchreceipt.py --demo
python -I -S batchreceipt.py --demo-recovery
```

The recovery example demonstrates why a successful later run cannot silently borrow a missing artifact from an older stage. It uses only its temporary fictional files; no real job runs.

To see the original partial batch in a new stage:

```sh
python -I -S batchreceipt.py --contract example.json --stage demo-out -- python fixture.py "{out}" partial
```

Expect exit 1 and `retry_candidates: ["b"]` even though the fictional producer exits 0. Use a fresh stage directory. See [complete contract and producer invocation](REFERENCE.md#point-it-at-your-cli) for real jobs; choose all expected paths independently and only execute commands you trust.

## Pick your workflow

| Need | Trial / guide (development source) |
| --- | --- |
| CSV exports with missing, duplicated or reordered row IDs | [Ordered CSV roster](REFERENCE.md#verify-the-ordered-csv-row-roster) · exact streaming check |
| Batch model/API outputs, without making API calls | `python -S -B -m examples.try_batch_recovery` · [Guide](examples/BATCH-ID-RECEIPT.md) |
| File copy reports success but a destination fails to commit | [PyArrow close-time receipt](examples/ARROW-COPY-CLOSE-RECEIPT.md) · native local test, existing digest contract |
| Exact sender-to-receiver handoff | [Combined artifact and transport acceptance](examples/DELIVERY-CHAIN.md) |
| Workbook delivery | `python -m pip install openpyxl==3.1.5`, then `python -B -m examples.try_xlsx_batch` · [Guide](examples/XLSX-BATCH-REVIEW.md) |
| Exact CSV-to-XLSX conversion | [Literal row-major writer](examples/CSV-LITERAL-XLSX.md) |
| Mixed Word/PowerPoint delivery | [Actual no-install demo](examples/OFFICE-DELIVERY-REVIEW.md) · check pictures and bibliography in one pinned batch |
| Word bookmark navigation | `python -S -B -m examples.try_docx_bookmark_batch` · [Guide](examples/DOCX-BOOKMARK-RECEIPT.md) |
| Word review comment attachment | [Read-only receipt and native replay](examples/DOCX-COMMENT-RECEIPT.md) · detects orphaned comments despite identical body text |
| Large TIFF writer output | `python -S -B -m examples.try_tiff_container` · [Guide](examples/TIFF-CONTAINER-RECEIPT.md) |
| Photo place thumbnails sharing city names | [Complete place representative roster](examples/PLACE-ROSTER-RECEIPT.md) · local SQLite experiment, separate unresolved locations |
| Muxed subtitles or ordered PDF pages | [Media](REFERENCE.md#check-a-muxed-subtitle-track) · [PDF](REFERENCE.md#check-the-ordered-pages-of-a-merged-pdf) |

These development trials are separate from the beta.2 release. Workbook QA requires the stated reader; the other listed command trials do not require Office, an account or a model API. Check each guide for its precise scope.

## Use it in your existing batch

1. Describe the expected relative output paths and their input IDs in a contract. Start with a [CSV plan](REFERENCE.md#start-with-a-spreadsheet-instead-of-hand-written-json) or [JSON](REFERENCE.md#point-it-at-your-cli).
2. Run a trusted producer pointing at a new stage using the documented `{out}` placeholder.
3. Inspect the receipt and select any rerun candidates yourself. Verify recovery against the original independently approved contract; never treat selection as permission or combine old and new stages implicitly.

[Complete worked examples](examples/README.md) · [Full command and evidence reference](REFERENCE.md) · [License](LICENSE)

- [Ordinary DOTX template package conversion](examples/DOCX-TEMPLATE-KIND.md): one explicit content-type change, independently verified against every other package member.
