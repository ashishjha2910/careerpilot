# Verifies the running stack end to end (PowerShell version of smoke-test.sh).
#   powershell -ExecutionPolicy Bypass -File scripts/smoke-test.ps1
$ErrorActionPreference = "Stop"
$Api = if ($env:API) { $env:API } else { "http://localhost:8000" }
$Web = if ($env:WEB) { $env:WEB } else { "http://localhost:5173" }

function Pass($m) { Write-Host "  [ok] $m" -ForegroundColor Green }
function Fail($m) { Write-Host "  [FAIL] $m" -ForegroundColor Red; exit 1 }

Write-Host "JobPilot smoke test"
try { $h = Invoke-RestMethod "$Api/api/v1/health" } catch { Fail "backend not reachable at $Api" }
if ($h.status -eq "ok") { Pass "backend healthy" } else { Fail "backend degraded" }
if ($h.migration_revision -eq "0007_renumber_positions") { Pass "database migrated" } else { Fail "migrations not applied" }

try { $page = Invoke-WebRequest "$Web/" -UseBasicParsing } catch { Fail "frontend not reachable at $Web" }
if ($page.Content -match '<div id="root">') { Pass "frontend serving at $Web" } else { Fail "unexpected frontend response" }
try { $p = Invoke-RestMethod "$Web/api/v1/health" } catch { Fail "frontend -> backend proxy failed" }
if ($p.status -eq "ok") { Pass "frontend -> backend proxy works" } else { Fail "proxy returned degraded" }

try { Invoke-WebRequest "$Api/api/v1/dashboard/summary" -UseBasicParsing | Out-Null; Fail "dashboard reachable without a session" }
catch { if ($_.Exception.Response.StatusCode.value__ -eq 401) { Pass "protected routes require sign-in" } else { Fail "unexpected status" } }
Write-Host "All checks passed."
