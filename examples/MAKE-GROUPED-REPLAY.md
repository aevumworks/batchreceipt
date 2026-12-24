# GNU Make freshness and per-input delivery are different contracts

GNU Make's grouped targets (`&:`) express a recipe that updates multiple
outputs. A recipe is responsible for writing the targets correctly.
For some existing batch jobs, that assumption is precisely what needs
independent verification.

This replay uses the existing fictional JSON producer and a real GNU
Make 4.4.1 with a grouped rule declaring two output files. The same
recipe is run directly and through BatchReceipt, each in its own fresh
directory. The recipe intentionally violates its own output contract in
two cases.

| Recipe output | Make exit | Subsequent `make -q` | Receipt exit | Retry candidates |
| --- | ---: | ---: | ---: | --- |
| Both correct | 0 | 0 | 0 | None |
| Missing b.json | 0 | 1 | 1 | b |
| Both exist, identities swapped | 0 | 0 | 1 | a, b |

The missing output is detected by a subsequent Make freshness check,
so this is not a capability exclusive to BatchReceipt. The identity
swap remains fresh by Make's rules, but violates the independent
per-input identities in this example. Make could express equivalent
validation in a custom recipe; BatchReceipt supplies a reusable
receipt without changing the existing producer.

```sh
python examples/make_grouped_replay.py
python -m unittest examples.test_make_grouped_replay -v
```

Requires Python 3.10+, POSIX, and GNU Make 4.3 or newer with a
whitespace-free temporary directory. No dependencies are installed;
all inputs are generated locally. This is a narrow contract comparison,
not a defect report, general build-system benchmark or replacement for
Make. See the [GNU Make manual on grouped targets](https://www.gnu.org/software/make/manual/make.pdf#page=50).
