$ErrorActionPreference = 'Stop'
$entry = Join-Path $PSScriptRoot 'core/toolkit.py'
if ($env:TOOLKIT_PYTHON) {
    & $env:TOOLKIT_PYTHON -I -B -X utf8 $entry uninstall @args
} else {
    & py -3.12 -I -B -X utf8 $entry uninstall @args
}
exit $LASTEXITCODE
