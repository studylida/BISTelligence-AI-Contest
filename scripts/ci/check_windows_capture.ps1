# Synthetic CLI fixture: exercise a real Windows PowerShell capture boundary.
$ErrorActionPreference = 'Stop'
$captureRoot = Join-Path ([IO.Path]::GetTempPath()) ('tech-review-capture-' + [guid]::NewGuid())
$previousOutputEncoding = [Console]::OutputEncoding
$previousPythonUtf8 = $env:PYTHONUTF8
$previousPythonIoEncoding = $env:PYTHONIOENCODING
$captureUtf8 = [Text.UTF8Encoding]::new($false)

try {
    [IO.Directory]::CreateDirectory($captureRoot) | Out-Null
    [Console]::OutputEncoding = $captureUtf8
    $env:PYTHONUTF8 = '0'
    $env:PYTHONIOENCODING = 'cp949:strict'
    # Keep this script ASCII so Windows PowerShell 5.1 cannot silently corrupt
    # the fixture while loading a UTF-8 script without a BOM. The actual JSON
    # still contains Hangul, an emoji and a supplementary CJK character.
    $expectedIdea = (
        'Synthetic encoding ' + [char]0xD55C + [char]0xAE00 + ' ' +
        [char]::ConvertFromUtf32(0x1F9EA) + ' ' + [char]::ConvertFromUtf32(0x20000)
    )
    $createPath = Join-Path $captureRoot 'create.json'
    $createRequest = @{
        idea = $expectedIdea
        goal = 'Synthetic encoding round trip only; no technical recommendation.'
        idempotency_key = 'synthetic-windows-capture-create'
        research_mode = 'supplied_sources'
    }
    [IO.File]::WriteAllText($createPath, ($createRequest | ConvertTo-Json -Depth 10), $captureUtf8)
    $createLines = & uv run --locked tech-review call tr_case_create --workspace $captureRoot --input $createPath
    if ($LASTEXITCODE -ne 0) { throw 'CLI case creation failed.' }
    $created = ($createLines -join "`n") | ConvertFrom-Json
    if ($created.status -ne 'ok' -or $created.data.case.idea -cne $expectedIdea) {
        throw 'UTF-8 create output did not survive the PowerShell capture boundary.'
    }

    $getPath = Join-Path $captureRoot 'get.json'
    [IO.File]::WriteAllText($getPath, (@{case_id = $created.data.case.case_id} | ConvertTo-Json), $captureUtf8)
    $getLines = & uv run --locked tech-review call tr_case_get --workspace $captureRoot --input $getPath
    if ($LASTEXITCODE -ne 0) { throw 'CLI case readback failed.' }
    $readback = ($getLines -join "`n") | ConvertFrom-Json
    if ($readback.status -ne 'ok' -or $readback.data.case.idea -cne $expectedIdea) {
        throw 'Stored Unicode failed the PowerShell readback round trip.'
    }
    Write-Output 'Windows UTF-8 capture and stored Unicode round trip passed with a CP949 child stream.'
}
finally {
    [Console]::OutputEncoding = $previousOutputEncoding
    $env:PYTHONUTF8 = $previousPythonUtf8
    $env:PYTHONIOENCODING = $previousPythonIoEncoding
    if (Test-Path $captureRoot) { Remove-Item -LiteralPath $captureRoot -Recurse -Force }
}
