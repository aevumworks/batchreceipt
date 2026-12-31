# Word batch worker: measure package lifetime, not just RSS

[python-docx #1646](https://github.com/python-openxml/python-docx/issues/1646)
reports that document and package reference cycles retain native document
trees until cyclic collection. We tested a workload different from the
issue's creation example: repeatedly load and save an independently
generated 1,800-paragraph document in an isolated child process, then drop
strong document references. Weak references to packages allow us to
count retained objects without keeping them alive.

Three repetitions, each 24 document loads/saves per policy, CPython
3.12.16, python-docx 1.2.0, lxml 6.1.1, Linux:

| Policy | Peak retained packages (post-item sample) | Median peak RSS KiB | Median seconds |
| --- | ---: | ---: | ---: |
| Default GC | 8 | 77,168 | 1.176 |
| Default + collect after every 4 | 3 | 50,204 | 1.149 |
| Default + collect after every 1 | 0 | 34,192 | 1.344 |
| GC disabled (diagnostic control only) | 24 | 184,828 | 1.418 |

Each policy produced 72 identical main-document XML payloads, and every
package was gone after an explicit final collection in all 12 processes.
Peak process RSS is from the operating system's high-water counter,
not Python allocation accounting or a guarantee that freed native memory
returns to the OS. The benchmark samples weak references after each item's
optional collection; it does not measure a lifetime bound inside the item.
The four-item setting reduced median peak RSS by about 35% in this workload;
the timing differences are descriptive, not generalized speed claims.

A long-running batch worker can use this type of evidence to choose a
collection policy based on document size and measured memory/latency.
Avoid globally disabling or changing GC in shared workers. A forced
collection does not free still-referenced packages or prove that all
document metadata/visible layout is preserved. We do not change
python-docx internals or claim an upstream patch.

```sh
python -B -m examples.docx_batch_retention_replay
python -B -m unittest discover -s examples -p test_docx_batch_retention.py -v
```

[Three actual runs and medians](docx-batch-retention-observed.json).
The native CI test asserts retention bounds and unchanged document XML,
not host-dependent elapsed time or absolute RSS.
