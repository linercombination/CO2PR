param(
    [string]$Db = "data\notebook.sqlite",
    [string]$OldRepo = "E:\CO2PR",
    [string]$ZoteroDb = "C:\Users\16976\Zotero\zotero.sqlite"
)
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path -Parent $PSScriptRoot)
if (Test-Path -LiteralPath $Db) { throw "DB already exists: $Db. Move it aside or pass a new -Db path; this script never overwrites." }
$mapping = Join-Path $OldRepo 'docs\CO2PR-686-PDF-first\zotero-mapping.csv'
$screening = Join-Path $OldRepo 'docs\CO2PR-686-PDF-first\screening-review.csv'
$results = Join-Path $OldRepo 'docs\CO2PR-686-PDF-first\results.jsonl'
foreach ($p in @($mapping, $screening, $results, $ZoteroDb)) { if (-not (Test-Path -LiteralPath $p)) { throw "Missing input: $p" } }
$env:PYTHONUTF8 = '1'
python -m co2pr_nb import-zotero --db $Db --mapping $mapping --screening $screening --zotero-db $ZoteroDb --results $results --report 'artifacts\import-report.json'
