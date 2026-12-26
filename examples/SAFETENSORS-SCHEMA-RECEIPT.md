# A loadable checkpoint is not a tensor-schema receipt

A model conversion can finish successfully and write a completely loadable
checkpoint with the same file size and tensor count, yet change a tensor key,
shape or dtype. The reference must represent the intended output schema (for
example, an approved conversion target), not necessarily the input model.

In an offline native safetensors 0.6.2 / NumPy 2.3.5 replay, a synthetic
checkpoint contained two tensors, a 2×3 float32 weight and a 2-element
float32 bias. All five files were 176 bytes and loaded as two tensors:

| Received file | Native load | Schema receipt |
| --- | --- | --- |
| Unchanged | 2 tensors | Exit 0 |
| `linear.weight` renamed to `linear.weighx` | 2 tensors | Exit 1, missing and added key |
| Weight shape changed from 2×3 to 3×2 | 2 tensors | Exit 1, changed shape |
| Weight dtype F32 changed to I32 | 2 tensors | Exit 1, changed dtype |
| Different weight values, same schema | 2 tensors | Exit 0 (out of scope) |

```sh
python -m pip install safetensors==0.6.2 numpy==2.3.5
python -m examples.safetensors_schema_receipt approved.safetensors received.safetensors
python -B -m unittest examples.test_safetensors_schema_receipt -v
```

The read-only receipt uses the native `safe_open` slice metadata API,
not a custom tensor parser. It checks the complete named key roster, dtype
and ordered dimensions without materializing tensor values. It allows one
file with 1–10,000 keys and an at-most-8 MiB header; an unavailable reader,
truncated file or unsupported input exits 2 rather than matching.
The schema report may disclose tensor names; keep sensitive models and
reports local. Work with trusted, stable local files. This is not an
untrusted-file sandbox, model authenticity or quality check, quantization
acceptance, full tensor-content check, or sharded-model index verifier.
For exact byte delivery use a separately approved SHA-256 contract in
BatchReceipt or PackReceipt. No model, API or GPU is required for this
synthetic replay.
