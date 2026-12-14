# 시연 녹화용: SECOM에 data-check를 돌리고 검사 결과를 한 줄씩 보여 줍니다.
# 사용: powershell -NoProfile -File demo-data-check.ps1 -Csv <secom.csv 경로>
param([Parameter(Mandatory)][string]$Csv)

$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$env:PYTHONUTF8 = "1"
$repo = Resolve-Path "$PSScriptRoot\..\.."
$out = Join-Path ([IO.Path]::GetTempPath()) "tr-demo-check.json"
$claim = "센서 데이터로 불량을 92% 정확도로 예측할 수 있고, 상관이 가장 높은 센서가 불량 원인이다"

Write-Host "> tech-review data-check --csv secom.csv --target fail --time timestamp --claim `"$claim`"" -ForegroundColor Cyan
$sw = [Diagnostics.Stopwatch]::StartNew()
& "$repo\.venv\Scripts\tech-review.exe" data-check --csv $Csv --target fail --time timestamp --claim $claim --output $out | Out-Null
$sw.Stop()

$result = Get-Content $out -Raw -Encoding UTF8 | ConvertFrom-Json
Write-Host ""
foreach ($f in $result.findings) {
    if ($f.triggered) { Write-Host ("[{0}] TRIGGERED " -f $f.check) -ForegroundColor Red -NoNewline }
    else { Write-Host ("[{0}] ok " -f $f.check) -ForegroundColor Green -NoNewline }
    Write-Host $f.message
}
Write-Host ""
Write-Host ("실행 시간 {0:N1}초, 모델 토큰 0" -f $sw.Elapsed.TotalSeconds) -ForegroundColor Yellow
Remove-Item $out
