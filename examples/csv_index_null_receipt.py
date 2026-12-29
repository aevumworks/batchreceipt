"""Compatibility entry point for the standalone CSV leading-index contract."""
from batchreceipt import (
    INDEX_MAX_BYTES as MAX_BYTES,
    INDEX_MAX_ROWS as MAX_ROWS,
    INDEX_MAX_COLUMNS as MAX_COLUMNS,
    index_csv_schema as schema,
    index_csv_records as records,
    index_csv_expected as expected,
    normalize_index_csv_header as normalize_header,
    review_index_csv as review,
    index_csv_parse_json as parse_json,
    index_csv_read as read,
    index_csv_review_main as main,
)

if __name__=="__main__":
    raise SystemExit(main())
