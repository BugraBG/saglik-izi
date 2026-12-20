# Testleri AYRI test veritabanında (saglik_izi_test_dev) çalıştırır; geliştirme veritabanına (saglik_izi_dev ya da saglik_izi) dokunmaz.
# Kullanım (backend klasöründe):  .\test_calistir.ps1 [pytest argümanları]
# Yalnızca SAGLIK_IZI_TEST_DATABASE_URL ayarlanır (DATABASE_URL asla ayarlanmaz); adres ekrana yazdırılmaz.
# Test veritabanı, geliştirme veritabanının pg_dump yedeğinden pg_restore ile oluşturulur (bkz. docs).
$ErrorActionPreference = "Stop"
$env:PYTHONUTF8 = "1"
$env:PYTHONIOENCODING = "utf-8"
$satir = Get-Content "$PSScriptRoot\.env" -Encoding UTF8 | Where-Object { $_ -match '^DATABASE_URL=' }
$url = $satir -replace '^DATABASE_URL=', ''
$testUrl = ($url -replace '/saglik_izi(_dev)?$', '/saglik_izi_test_dev') -replace '@localhost:', '@127.0.0.1:'
if ($testUrl -notmatch '/saglik_izi_test_dev$') { throw "Test veritabanı adresi üretilemedi" }
$env:SAGLIK_IZI_TEST_DATABASE_URL = $testUrl
Remove-Item Env:\DATABASE_URL -ErrorAction SilentlyContinue
Set-Location $PSScriptRoot
$py = Join-Path $PSScriptRoot "..\.venv\Scripts\python.exe"
if (-not (Test-Path $py)) { $py = "python" }
& $py -m pytest -q @args
