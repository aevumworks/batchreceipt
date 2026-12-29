"""Source compatibility entry point for the packaged XLSX range receipt."""
from batchreceipt import (xlsx_filter_column as column, xlsx_filter_expected as expected,
                          xlsx_filter_review as review, xlsx_filter_bounds_main as main)

if __name__=="__main__":raise SystemExit(main())
