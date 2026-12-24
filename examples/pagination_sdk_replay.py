"""Optional offline replay with actual SDK iterators and fictional pages."""
import json
from unittest.mock import patch

from pagination_receipt import check


def replay(cls):
    trace = []

    def observed(request, ids, more, next_cursor):
        trace.append({"request":request, "next":next_cursor, "has_more":more, "ids":ids})
        return cls(data=ids, has_more=more, next=next_cursor)

    def advance(self):
        if self.next == "c1":
            return observed("c1", [], True, "c2")
        if self.next == "c2":
            return observed("c2", ["last"], False, None)
        raise AssertionError("unexpected continuation")

    start = observed(None, ["first"], True, "c1")
    with patch.object(cls, "get_next_page", advance):
        exported = list(start)
    return check(trace, exported)


def main():
    import openai
    from openai.pagination import SyncNextCursorPage, SyncTokenPage
    print(json.dumps({"sdk":openai.__version__,
                      "next_cursor":replay(SyncNextCursorPage[str]),
                      "token":replay(SyncTokenPage[str])}, indent=2))


if __name__ == "__main__":
    main()
