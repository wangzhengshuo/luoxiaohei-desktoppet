[CmdletBinding()]
param(
    [string]$Python,
    [string]$ModelPath,
    [string]$OutputDirectory
)
$ErrorActionPreference = 'Stop'
Push-Location -LiteralPath $PSScriptRoot
$previousModel = $env:LUOXIAOHEI_VOICE_MODEL
try {
    if (-not $Python) { $Python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe' }
    if (-not (Test-Path -LiteralPath $Python)) { throw 'Build Python not found. Install requirements-build.txt into a Python 3.12 x64 environment first.' }
    & $Python -c 'import sys,PyInstaller; assert sys.version_info[:2] == (3,12) and sys.maxsize > 2**32'
    if ($LASTEXITCODE -ne 0) { throw 'Use Python 3.12 x64 with requirements-build.txt installed.' }
    if (-not $ModelPath) {
        $ModelPath = Join-Path $PSScriptRoot 'data\vosk-model-small-cn-0.22'
        if (-not (Test-Path -LiteralPath (Join-Path $ModelPath 'am\final.mdl'))) {
            & $Python (Join-Path $PSScriptRoot 'setup_voice.py')
            if ($LASTEXITCODE -ne 0) { throw 'Voice model download failed.' }
        }
    }
    $env:LUOXIAOHEI_VOICE_MODEL = (Resolve-Path -LiteralPath $ModelPath).ProviderPath
    if (-not $OutputDirectory) { $OutputDirectory = Join-Path $PSScriptRoot 'dist' }
    $OutputDirectory = [IO.Path]::GetFullPath($OutputDirectory)
    if (Test-Path -LiteralPath (Join-Path $OutputDirectory 'luoxiaohei-deskpet')) { throw 'Output bundle already exists. Choose an empty -OutputDirectory to avoid overwriting it.' }
    & $Python -m PyInstaller --noconfirm --distpath $OutputDirectory --workpath (Join-Path $PSScriptRoot 'build\pyinstaller') (Join-Path $PSScriptRoot 'packaging\desktop-pet.spec')
    if ($LASTEXITCODE -ne 0) { throw 'Executable build failed.' }
    $bundle = Join-Path $OutputDirectory 'luoxiaohei-deskpet'
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'LICENSE') -Destination $bundle
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'NOTICE.md') -Destination $bundle
    $guide = [IO.File]::ReadAllText((Join-Path $PSScriptRoot 'docs\PORTABLE.txt'), [Text.Encoding]::UTF8)
    [IO.File]::WriteAllText((Join-Path $bundle '使用说明.txt'), $guide, (New-Object Text.UTF8Encoding $true))
    Write-Host ('Portable bundle ready: ' + $bundle) -ForegroundColor Green
} finally {
    $env:LUOXIAOHEI_VOICE_MODEL = $previousModel
    Pop-Location
}
