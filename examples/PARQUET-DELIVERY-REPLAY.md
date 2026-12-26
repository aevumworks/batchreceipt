# From source values to a verified data delivery

A delivery can be complete at one layer and wrong at another. This run
combines the existing core BatchReceipt file contract, two typed-value
receipts and PackReceipt. It uses four fictional rows with both nullable
text and fixed-scale decimal amounts, actual PyArrow CSV parsing and
Parquet writing, and ordinary file copies to a new receiver directory.
No external data, inference service, or cloud storage is required.

Using PyArrow 25.0.1, BatchReceipt source at
[1310895](https://github.com/aevumworks/batchreceipt/tree/1310895b7eaee6648de209dc386fa88cfb41f75a)
plus the replay script, and PackReceipt
[b993d68](https://github.com/aevumworks/packreceipt/tree/b993d689c69bc94d36402b13f30e11c2703f1810),
the following actual outcomes were observed:

| Case | Structural producer | Received decimal | Received nullable text | Byte receipt |
| --- | --- | --- | --- | --- |
| Complete | pass | pass | pass | pass |
| Bad CSV null policy before snapshot | pass | pass | fail | pass |
| Bad binary64 bridge before snapshot | pass | fail | pass | pass |
| Guide omitted during delivery | pass | pass | pass | fail (removed 1) |
| Report replaced during delivery | pass | fail | pass | fail (modified 1) |

All three original producers exited zero and supplied both nonempty
artifacts: report.parquet and guide.txt. The corrupt semantic variants
retain four rows and the intended column types. Snapshotting a known
wrong production output is a deliberate negative control, **not** a
recommended workflow. Validate both typed-value checks before freezing
an accepted stage; then compare a received folder against the frozen
byte receipt, and repeat the relevant domain checks if necessary.

The output includes the producer's actual two semantic results separate
from the receiver's outcomes. It does not claim that the core understands
Parquet semantics, that comparing two selected fields validates all data,
or that a matching byte snapshot establishes provenance. No automatic
repair or publication is performed.

## Run it from fresh source checkouts

```sh
git clone https://github.com/aevumworks/batchreceipt.git
git clone https://github.com/aevumworks/packreceipt.git
cd batchreceipt
python -m pip install pyarrow==25.0.1
python examples/parquet_delivery_replay.py --packreceipt-root ../packreceipt
```

For individual checks, see [decimal values](PARQUET-DECIMAL-RECEIPT.md)
and [nullable text](PARQUET-TEXT-RECEIPT.md). The integration replay uses
the checked-out tools and cleans only its own temporary fixtures.
