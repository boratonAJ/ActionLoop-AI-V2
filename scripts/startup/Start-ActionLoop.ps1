$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "../..")
python scripts/run_local.py @args
