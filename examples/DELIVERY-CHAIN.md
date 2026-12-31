# Verify the output contract and the transport receipt together

Two different questions must be answered before trusting a delivered folder:
did the producer create the artifacts for each approved input, and did the
recipient get those exact bytes and paths? One check cannot replace the other.

The local integration uses the actual development versions of BatchReceipt
and PackReceipt, with no account, packages, model or API call. The synthetic
fixture runs a trusted producer that exits zero in all six cases:

| Case | Sender artifact check | Receiver artifact check | Exact transport |
|---|---|---|---|
| Complete | pass | pass | pass |
| Missing before manifest freeze | fail | fail | pass |
| Swapped input identity before freeze | fail | fail | pass |
| Content changed in transit but identity unchanged | pass | pass | fail |
| Missing during transfer | pass | fail | fail |
| Extra during transfer | pass | fail | fail |

Only the complete case meets all three gates. This does not prove semantic
quality beyond the explicitly approved artifact contract. The incomplete
sender fixtures are transported solely as deliberate synthetic controls;
real work should stop before publishing a failed sender stage. The
wrong independently approved transport digest is also refused.

## Try the actual tools

Obtain the [pinned PackReceipt source ZIP](https://github.com/aevumworks/packreceipt/archive/293af7b504cf9d2cec4511a91830d2fd8e667d90.zip)
and extract it into a separate trusted directory. Its Git tree is
`8e33dbecc3dba2134388b966d9833567b1b0b8a9` (verified on a fresh download).
From this BatchReceipt source checkout, run:

```sh
python -S -B -m examples.try_delivery_chain --packreceipt-root /path/to/packreceipt-source
```

[Actual six-case results](delivery-chain-observed.json). The trial creates
and cleans up only its own temporary synthetic files; it does not
download automatically or execute any user's producer.

## Use on an already received quiet folder

First run the ordinary BatchReceipt artifact contract at the sender, and
freeze its accepted delivery using PackReceipt scan. Preserve the two
independently approved source digests out of band. On receipt:

```sh
python -S -B -m examples.check_delivery_chain --packreceipt-root /path/to/packreceipt-source --contract approved.json --contract-sha256 CONTRACT_DIGEST --manifest manifest.json --manifest-sha256 MANIFEST_DIGEST --received received-folder
```

This command uses only those selected source files, invokes both actual
receipts, and returns separate matching flags. PackReceipt's HTML and JSON
comparison are placed only in a private temporary directory, then removed;
original inputs are read-only. Exit 0 means both selected checks match,
1 means review, 2 means evidence unavailable. No automatic publication,
retry, dispatch, authentication, or assertion of business correctness.
Use an independently trusted quiet directory and trusted local checkouts.
