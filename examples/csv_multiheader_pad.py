"""Compatibility entry point for the portable exclusive CSV padding tool."""
from batchreceipt import pad_multiheader_csv as pad, multiheader_pad_main as main

if __name__=="__main__":
    raise SystemExit(main())
