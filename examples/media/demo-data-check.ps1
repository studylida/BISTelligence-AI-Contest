# 시연 녹화용: SECOM에 data-check를 돌리고 검사 결과를 한 줄씩 보여 줍니다.
# 사용(저장소 최상위 폴더에서): powershell -NoProfile -File examples/media/demo-data-check.ps1 -Csv data/secom.csv
param([Parameter(Mandatory)][string]$Csv)

$ErrorActionPreference = "Stop"
try { [Console]::OutputEncoding = [Text.Encoding]::UTF8 } catch { Write-Host "(콘솔 인코딩을 바꿀 수 없어 한글이 깨질 수 있습니다)" }
$env:PYTHONUTF8 = "1"
$repo = Resolve-Path "$PSScriptRoot\..\.."
$out = Join-Path ([IO.Path]::GetTempPath()) ("tr-demo-" + [guid]::NewGuid().ToString("N") + ".json")
$claim = "센서 데이터로 불량을 92% 정확도로 예측할 수 있고, 상관이 가장 높은 센서가 불량 원인이다"

Write-Host "> tech-review data-check --csv secom.csv --target fail --time timestamp --claim `"$claim`"" -ForegroundColor Cyan
$sw = [Diagnostics.Stopwatch]::StartNew()
& "$repo\.venv\Scripts\tech-review.exe" data-check --csv $Csv --target fail --time timestamp --claim $claim --output $out | Out-Null
$code = $LASTEXITCODE
$sw.Stop()
if ($code -ne 0) { throw "data-check가 종료 코드 $code 로 실패했습니다." }

$result = Get-Content $out -Raw -Encoding UTF8 | ConvertFrom-Json
Write-Host ""
foreach ($f in $result.findings) {
    if ($f.triggered) { Write-Host ("[{0}] TRIGGERED " -f $f.check) -ForegroundColor Red -NoNewline }
    else { Write-Host ("[{0}] ok " -f $f.check) -ForegroundColor Green -NoNewline }
    Write-Host $f.message
}
Write-Host ""
Write-Host ("실행 시간 {0:N1}초 (로컬 계산, 모델 호출 없음)" -f $sw.Elapsed.TotalSeconds) -ForegroundColor Yellow
Remove-Item $out, ([IO.Path]::ChangeExtension($out, ".txt")) -ErrorAction SilentlyContinue
