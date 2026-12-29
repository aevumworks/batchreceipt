"""Compatibility entry point for the portable two-header CSV verifier."""
from batchreceipt import (
    MULTIHEADER_MAX_BYTES as MAX_BYTES,
    MULTIHEADER_MAX_CELLS as MAX_CELLS,
    read_multiheader_csv as _read,
    review_multiheader_csv as review,
    multiheader_review_main as main,
)

if __name__=="__main__":
    raise SystemExit(main())
