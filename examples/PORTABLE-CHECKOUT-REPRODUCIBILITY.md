# Same source commit, different portable application?

A ZIP builder can fix member timestamps and permissions yet still
produce different bytes when Git changes text line endings at checkout.
BatchReceipt's portable builder deliberately embeds the exact source
and license bytes, so the correct place to enforce a canonical
checkout is the repository attributes, not a silent rewrite inside the
builder. The new attributes pin LF for those two members.

## Actual Git and portable CLI experiment

The replay prepares separate temporary Git repositories using the actual
BatchReceipt source and license and checks the stored Git blobs against
their original bytes. It compares an unmarked checkout with the current
attributes across four pairs of `core.autocrlf` and `core.eol`. Each
export builds a standalone app, then executes `--version`, `--demo` and
`--demo-recovery` using isolated Python from a separate directory.
It never changes the real repository's Git configuration and needs no
network access.

From a trusted development checkout, with Python 3.10+ and Git:

```sh
python -B -m scripts.portable_checkout_replay
python -B -m unittest test_portable_checkout
```

Observed with Git 2.56.1 on Linux, using checkout settings that may also
be selected on Windows (not a claim about physical Windows execution):

| Git checkout mode | Unmarked input | LF-pinned input |
| --- | --- | --- |
| autocrlf=false, eol=lf | canonical | canonical |
| autocrlf=true, eol=lf | different | canonical |
| autocrlf=input, eol=lf | canonical | canonical |
| autocrlf=false, eol=crlf | canonical | canonical |

All eight applications passed both demos, so a functional smoke test
alone cannot establish byte identity. In the divergent checkout, Git
converted 1,889 source lines and 21 license lines to CRLF. Both Git blob
hashes had matched the original independently before checkout. With
the LF attributes, every generated app was byte-identical to the
canonical source build.

[Archived observations](portable-checkout/git-2.56.1-linux.json)
contain the exact source/member digests, ZIP length, version and verified
demo results. The canonical development artifact SHA-256 at the
observed source snapshot was
`783ec6f2d48ada307780e3bd91778ececae0712bf49a6d3de6c75c7c4adc566b`;
the unmarked CRLF checkout produced
`f66be7bc90daf6d3d2b094616de99af02afa934443f4763db0f404dc3be467ee`.
These pins are historical measurements, not current release hashes.

## Build for yourself

```sh
python -B scripts/build_zipapp.py --out batchreceipt-source.pyz
python -I -S batchreceipt-source.pyz --demo
python -I -S batchreceipt-source.pyz --demo-recovery
```

Use a fresh clean checkout after the attributes change and a new output
path. The builder prints the artifact SHA-256 and refuses an existing
output. This does not overwrite or normalize local edits, verify the
checkout's trustworthiness, sign artifacts, or make the application a
new published release. The original beta.2 remains unchanged.
