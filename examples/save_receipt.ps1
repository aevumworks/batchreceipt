#requires -Version 7.4
<#
.SYNOPSIS
Run the existing synthetic BatchReceipt fixture and preserve its acceptance exit.
Only for a fresh stage and receipt path. Use a trusted local Python and beta zipapp.
#>
param(
    [Parameter(Mandatory=$true)][string]$Python,
    [Parameter(Mandatory=$true)][string]$App,
    [Parameter(Mandatory=$true)][string]$Stage,
    [Parameter(Mandatory=$true)][string]$Report,
    [ValidateSet("all","partial","failed")][string]$Mode = "partial"
)

$ErrorActionPreference = 'Stop'
# Preserve the native status explicitly, rather than relying on the
# caller's policy for whether native exit 1 generates a terminating error.
$PSNativeCommandUseErrorActionPreference = $false
if (Test-Path -LiteralPath $Report) {
    throw "Use a new receipt path."
}
$root = Split-Path -Parent $PSScriptRoot
$contract = Join-Path $root 'example.json'
$fixture = Join-Path $root 'fixture.py'
& $Python $App --contract $contract --stage $Stage -- $Python $fixture '{out}' $Mode |
    Tee-Object -LiteralPath $Report
$receiptExit = $LASTEXITCODE
exit $receiptExit
