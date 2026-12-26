# Retry the damaged inputs, then check the entire fresh delivery

A partial retry improves throughput only when it recovers the correct
inputs. A producer may report success while copying the wrong contents
to existing names. This replay connects the optional CSV SHA-256 column,
per-input retry IDs, and a full fresh-stage verification.

```sh
python -m examples.known_digest_retry_replay
```

Requires development source after beta.2, Python only, about 200 MiB of
temporary disk space, and no external data. It creates 1,024 independently
generated deterministic 32,768-byte files (32 MiB intended delivery).
A child process copies the files; it returns success despite two
same-size wrong-content swaps and one omission. Two fresh executions
produced exactly the same aggregate JSON:

| Gate / attempt | Exit | Retry IDs | Observed files |
|---|---:|---|---:|
| First, names/kinds only + exact inventory | 1 | 1023 | 1023 |
| First, also approved SHA-256 | 1 | 0007, 0512, 1023 | 1023 |
| Retry the three inputs in a separate stage | 0 | none | 3 |
| Copy the accepted artifacts and valid retries into a new full stage | 0 | none | 1024 |
| Inject one independent same-length byte change during later assembly | 1 | 0999 | 1024 |

The example separately hashes the source and prior attempts before and
after the fresh assemblies. They remain unchanged. This shows why
the successful partial retry does not remove the need for one final
check against the full original approved plan. The example uses only
its own synthetic source and locally generated receipts; it does not
automatically trust arbitrary external receipt files, merge customer
files, overwrite a prior delivery, publish an archive, or promise
production time savings. For a real batch, obtain expected digests
independently and freeze the accepted attempt before constructing a
retry or publication plan.
