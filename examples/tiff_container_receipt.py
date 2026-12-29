"""Source-compatible example entry point for the installed BatchReceipt checker."""
import sys
from batchreceipt import inspect_tiff_container as inspect, review_tiff_container as review, tiff_container_main

def main():
    return tiff_container_main(sys.argv[1:])

if __name__=="__main__":raise SystemExit(main())
