#!/usr/bin/env bash
# Save stdout from one trusted BatchReceipt invocation in a new report directory.
# Usage: bash examples/save_receipt.sh REPORT_DIR python batchreceipt.py [args...]
set -u
if [[ $# -lt 2 ]]; then
    printf '%s\n' 'Expected a new report directory and an explicit command.' >&2
    exit 2
fi
report_dir=$1
shift
if ! mkdir -- "$report_dir"; then
    exit 2
fi
# Do not pipe the native command through tee: its exit would mask the receipt.
# The report directory must be private to this invocation.
if "$@" > "$report_dir/receipt.json"; then
    receipt_exit=0
else
    receipt_exit=$?
fi
# The user can still inspect stdout, but failing to display it is not success.
if ! cat -- "$report_dir/receipt.json"; then
    exit 2
fi
exit "$receipt_exit"
