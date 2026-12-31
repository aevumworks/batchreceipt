# Preserve nested ordered lists through a Markdown handoff

[Pandoc #12298](https://github.com/jgm/pandoc/issues/12298) reports a
non-1 nested list start emitted by the Markdown writer that the Markdown
reader no longer recognizes. Other contributors are already investigating
fixes and workarounds; this receiver checks the delivered structure.

Prepare JSON ASTs for the independently approved source and the actual
delivered Markdown using Pandoc; retain and pin the approved AST before
the conversion. The narrow stdlib-only receipt compares the entire
plain-paragraph/list tree, item text, list nesting, ordered start and
numeric/alphabetic/Roman style. It treats DefaultStyle as decimal and
Plain/Para and ordinary line breaks as text, ignoring ordered delimiter
because HTML has no equivalent marker punctuation. Other block types,
formatted inlines and arbitrary raw HTML are refused. This is not a
general document semantic-equivalence or rendering check.

```sh
pandoc -f html -t json approved.html > approved.json
pandoc -f markdown -t json delivered.md > delivered.json
python -S -B -m examples.pandoc_list_tree_receipt approved.json delivered.json --approved-sha256 APPROVED_SHA256
```

Exit 0 matches, 1 differs, 2 unsupported/unavailable. Neither input file
is changed. List counts alone do not establish start/style preservation.

## Actual native round trips

The replay independently specifies five nested list styles and four
starts (1,2,3,5), all in simple synthetic two-parent lists.
Pandoc 3.9 (pypandoc-binary 1.17 bundle) matches 18/20: two Roman-start-5
cases keep counts but change style. Official Pandoc 3.15 Linux amd64
matches 5/20 (only start 1 cases); all 15 non-1 sublists become
plain text and lose one list and one item in the delivered AST.
Both native HTML readers matched the independently specified source trees.

The 3.15 official tarball SHA-256 was checked against the
[release asset](https://github.com/jgm/pandoc/releases/expanded_assets/3.15):
`b1b952cf00581713d9141f571b1855bc40fc766061ea97e51bba6f48efa0ddac`.

```sh
python -B -m examples.pandoc_list_tree_replay /path/to/pandoc --summary
python -S -B -m unittest examples.test_pandoc_list_tree_receipt
```

The full report is emitted without --summary. Historical report digests:
[3.9](pandoc-list-tree-39-summary.json), [3.15](pandoc-list-tree-315-summary.json).
