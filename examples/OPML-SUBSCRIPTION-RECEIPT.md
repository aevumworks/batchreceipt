# RSS subscription migration receipt (development source)

A migrated feed list can have the correct subscription count and still lose
the folders, per-feed refresh interval or mute setting. Compare two **trusted,
local UTF-8 ordinary RSS OPML exports**, before and after a migration. Use a
reference SHA-256 recorded independently before the migration; don't calculate
the expected hash from the candidate.

```sh
python -B examples/opml_subscription_receipt.py before.opml after.opml --expected-sha256 APPROVED_SHA256
```

Exit 0: selected declarations match; 1: mismatch; 2: unavailable/ambiguous.
No URLs, credentials, category labels or titles are printed by the CLI.
Identity is the exact folder path plus exact feed URL (no URL normalization);
same URL in two folders is two memberships. Order is intentionally ignored.
The selected values are the preferred label, exact FreshRSS signed refresh
interval and priority declarations, including absence. No default is invented.
This is not an application backup, settings migration, or feed validator.
It does not check article history, read/starred state, other extension fields,
empty folders, dynamic OPML, source lists, non-RSS types, non-UTF-8 inputs,
or live refresh. Unsupported folder/leaf forms and duplicate membership
identities are unavailable, not successful. Do not supply untrusted files.

## Actual local replay

With Python and listparser 0.20, parse local invented OPML bytes using the
documented public API. A deliberately minimal portable re-export retains
the documented feed URL, title and nested categories, but not FreshRSS-specific
extensions. This is an adapter experiment, not a claim that listparser promises
to preserve those extensions, nor a test of a running FreshRSS instance.

```sh
python -m pip install listparser==0.20 lxml==6.1.1
python -B -m examples.opml_native_replay
```

Two separately tested backends: listparser 0.20 with lxml 6.1.1, and listparser
with its standard-library fallback (no site packages). Each makes 96 parser
calls with two real CLI checks (384 checks total). All 192 XML roundtrip
controls match. The standard-library projection fails 88/96 due to extension loss. The lxml-backed projection fails 90/96: 22/24 declared
UTF-8 Chinese folder, 22/24 with BOM, 22/24 unmarked ASCII, and 24/24
unmarked UTF-8 Chinese folder. In the last group, the native optional lxml-backed
parser returned altered folder text despite a successful parse, while the
standard-library fallback retained the Chinese folder. The other projection
mismatches are selected extension loss. All counts stay at one subscription.
Captures record the exact digests of all fictional results and group counts.
No feed was fetched, no credentials or real exports were used, and no running
FreshRSS import was executed.

Sources: [FreshRSS OPML extension specification](https://freshrss.github.io/FreshRSS/en/developers/OPML.html),
[FreshRSS export source](https://github.com/FreshRSS/FreshRSS/blob/7d1f1fa48f392929f63cb777495acf9b4a8c15d6/app/Services/ExportService.php),
[listparser public API](https://listparser.readthedocs.io/en/latest/getting-started.html),
[listparser category mapping](https://listparser.readthedocs.io/en/latest/reference/object-categories.html).
