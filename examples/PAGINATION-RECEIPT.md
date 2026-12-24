# Did the export follow the recorded pagination chain?

Matching the exported ID count to the IDs seen by an iterator does not
establish that the iterator followed the final advertised continuation.
This local check takes a page trace recorded **before filtering** and the
final ordered array of exported string IDs.

```json
[
  {"request":null,"next":"c1","has_more":true,"ids":["first"]},
  {"request":"c1","next":"c2","has_more":true,"ids":[]},
  {"request":"c2","next":null,"has_more":false,"ids":["last"]}
]
```

Save that as `pages.json` and `["first","last"]` as `export.json`:

```sh
python examples/pagination_receipt.py pages.json export.json
```

This example's explicit contract is a full sequential export beginning
with a null request cursor, boolean `has_more`, and unique nonempty IDs.
An empty page with true `has_more` requires the recorded next cursor to
be followed; false `has_more` is the terminal marker, even if a
nonempty leftover cursor exists. A missing boolean is invalid.
The verifier rejects a broken chain, repeated cursor or ID, a page
after the declared terminal, premature end or a different ID sequence.
A valid empty terminal page is accepted. Reports contain positions
and counts, not ID or cursor values. Protect the input trace locally.

Exit 0 means the observed chain reaches its declared terminal and the
export exactly matches the observed ID sequence. Exit 1 means the
observed chain or export disagrees with that contract; exit 2 means
invalid input or unreadable evidence. It makes no requests or retries.
It cannot detect records never disclosed by the producer, a fabricated
or incomplete trace with a false terminal claim, changing server
snapshots, or semantics of endpoints with other pagination contracts.
It is not a generic API adapter or proof of complete server data.

## Real SDK, synthetic pages

[OpenAI Python issue #4393](https://github.com/openai/openai-python/issues/4393)
discusses a potential empty-intermediate-page discrepancy. We built
current main (feea9da036222246eecef6fcdd8778c57734be6b, SDK 3.76.1) and
ran its actual synchronous iterators with an in-memory page producer.
With the three pages above, NextCursorPage stopped after the empty
second page while TokenPage followed the next cursor. The exact
same count as the observed input would have passed both exports.

| Local SDK iterator | Observed records | Exported records | Receipt |
| --- | ---: | ---: | --- |
| NextCursorPage | 1 | 1 | 1: stopped before terminal |
| TokenPage | 2 | 2 | 0: trace and export agree |

An in-memory get_next_page stub supplied fixed pages; no API request,
credentials or production endpoint behavior were tested. Different
pagination types may intentionally have different contracts. The
example is a receipt pattern, not a new bug report or a claim that
any live endpoint returns these pages.

To repeat the optional experiment in an isolated environment where this
SDK version is installed:

```sh
python examples/pagination_sdk_replay.py
```

The replay reports both observed results rather than requiring a
particular SDK failure; a future corrected implementation can pass
both receipts.
