# Excel input rules are not the same as existing cell values

A data export can preserve every existing value but strip a template's
future-input constraints. Native openpyxl 3.1.5 creates a fictional Report
sheet with Status and Count columns, two rows, a list validation on A2:A10
and a whole-number validation on B2:B10. Pandas 2.2.3 reads the table and
writes a new XLSX file. The original and exported data frames match
exactly, but both validation declarations disappeared. A separate native
workbook changes the allowed list and target range, while preserving every
existing cell value and the number of rules.

| Delivery | Existing values | Validation declarations | Receipt |
| --- | --- | --- | --- |
| Approved | Identical | Two | Match |
| Pandas exported | Identical | None | Two missing |
| Changed list/range | Identical | Two | One missing/one added |
| Rule order reversed | Identical | Two | Order differs |

To check a selected worksheet against the approved template:

```sh
python -m examples.xlsx_validation_receipt approved.xlsx delivered.xlsx --sheet Report
```

The dependency-free receipt compares the exact declared range lists,
rule order, attributes (including error/input-message settings) and
formula text; container attributes except derived count also must match.
It reports range coordinates and SHA-256 rule digests, not formula or
message text. Exit 0 matches, 1 differs, 2 unavailable. This is a
declaration-fidelity check, not an equivalence checker, formula evaluator,
cell-value validator, or proof that Excel actually enforces an input rule.
Explicit defaults, alternative serialization, split ranges or changed
order may report differences even if behavior is equivalent. Referenced
names/ranges and lookup-sheet contents are not evaluated.

Scope: trusted ordinary transitional XLSX, explicit sheet, at most
8 MiB compressed, 64 MiB total expanded ZIP entries, 1,000 member names,
8 MiB per selected XML, 512 rules and 512 canonical ranges per rule.
Extended dataValidation namespaces, bad counts, duplicate declarations
and out-of-grid coordinates are refused. Source/delivery are read only.

```sh
python -m pip install openpyxl==3.1.5 pandas==2.2.3
python -m unittest examples.test_xlsx_validation_receipt -v
```
