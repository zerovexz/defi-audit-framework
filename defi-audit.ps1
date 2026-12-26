# Windows entry point for the private local assessment prototype.
$ErrorActionPreference = 'Stop'
$python = Get-Command python -CommandType Application
$entry = Join-Path $PSScriptRoot 'src/assessment.py'
if ($args.Count -eq 0) {
    & $python.Source -I -S -B $entry audit guide
} else {
    & $python.Source -I -S -B $entry @args
}
exit $LASTEXITCODE
