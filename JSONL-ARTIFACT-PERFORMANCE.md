# Reuse one strict JSONL decoder across records

The JSONL artifact receipt now reuses a decoder for its text stream.
It still rejects duplicate members at any nesting level, non-JSON
constants, blank/malformed records, and multiple values on one physical
line. Each record must decode independently. ASCII identity strings
skip the surrogate scan (ASCII cannot contain a surrogate); Unicode
identities retain the exact original validation. The approved identity
roster and digest-pin behavior are unchanged.

Synthetic 100,000-record (5,700,000 character) LF input, Python 3.12.16,
three alternating trials, median seconds for the parsing/checking phase:

| Contract | Previous | Current |
| --- | ---: | ---: |
| Exact row count | 0.491 | 0.276 |
| Exact row count and ID roster | 0.474 | 0.254 |

The complete receipt status was identical. This is a local in-memory
parser benchmark, not a filesystem or model throughput claim.

```python
import io,time
from batchreceipt import inspect_jsonl_stream
n=100000
data=''.join('{"custom_id":"%06d","data":{"rows":[1,2,3],"ok":true}}\n'%i
             for i in range(n))
art={"expected_rows":n,"jsonl_identity_key":"custom_id",
     "expected_jsonl_ids":[f"{i:06}" for i in range(n)]}
stream=io.StringIO(data)
start=time.perf_counter()
print(inspect_jsonl_stream(stream,art),time.perf_counter()-start)
```

The existing native jq and SQLite/zipapp tests and an additional
late-record failure/ASCII-surrogate comparison test exercise the actual
receiver path, not a replacement JSON parser.

```sh
python -B -m unittest test_jsonl_artifact test_jsonl_roster
```
