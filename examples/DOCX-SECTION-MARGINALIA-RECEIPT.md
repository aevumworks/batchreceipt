# Section header/footer text and inheritance are independent of body text

A document can retain the exact body paragraphs yet lose a section's
header/footer relationship or change the first-page/even-page declarations.
The difference also matters to collaborative editing: duplicating the
currently inherited literal text as a new independent header preserves
its text today, but the later edit behavior is no longer shared.

Native python-docx 1.2.0 created a two-section fictional report.
Section 2 inherits the first section's default header and footer. Four
revisions were saved without changing any main-body paragraphs.

| Delivered document | Body paragraph strings | Scoped declaration receipt |
| --- | --- | --- |
| Unchanged reference | same | match |
| New section-2 header and changed literal text | same | header origin and text differ |
| Unlinked section-2 header with identical literal text | same | header origin differs |
| New section-2 footer and changed literal text | same | footer origin and text differ |
| Different-first-page and even/odd flags enabled | same | page role declarations differ |

The reader uses native ordinary WordprocessingML body section boundaries
and resolves the six explicit header/footer roles (default, first, even)
against internal part relationships. Absent role references inherit the
previous section's declaration, or known absence if there is no prior
source. It independently compares literal paragraph text, source section
ordinal, explicit first-page flag and document even/odd flag. Source
location and exact content are different gates. Adjacent literal text
runs are combined while paragraph boundaries are preserved.

```sh
python -B -m examples.docx_section_marginalia_receipt approved.docx delivered.docx \
  --require-approved-sha256 INDEPENDENT_APPROVED_DIGEST
```

Use a small trusted ordinary DOCX. Exit 0 = match; 1 = mismatch; 2 =
unavailable or unsupported evidence. The output contains section ordinals
and changed declaration field names, not text. No files are edited or
external links visited.

This is a **plain literal header/footer declaration check**, not page
layout or rendering validation. It does not evaluate field codes, page
numbers, tables, drawings, nested/tracked section declarations, effective
page assignment, typography, or all Word inheritance semantics. These
complex header/footer bodies are intentionally refused when encountered
in selected roles. A first/even role reference may be present while its
page-mode flag is off; declarations are compared, not actual visibility.

```sh
python -m pip install python-docx==1.2.0
python -B -m unittest discover -s examples -p test_docx_section_marginalia_receipt.py -v
```
