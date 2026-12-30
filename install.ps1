[CmdletBinding()]
param(
    [switch]$Voice,
    [string]$Python
)

$ErrorActionPreference = 'Stop'
Push-Location -LiteralPath $PSScriptRoot
try {
    $probe = 'import sys,tkinter,venv; assert sys.version_info[:2] == (3,12) and sys.maxsize > 2**32'
    $candidates = @()
    if ($Python) {
        $candidates += @{ Path = $Python; Arguments = @() }
    } else {
        $launcher = Get-Command py.exe -ErrorAction SilentlyContinue
        if ($launcher) { $candidates += @{ Path = $launcher.Source; Arguments = @('-3.12') } }
        $pythonCommand = Get-Command python.exe -ErrorAction SilentlyContinue
        if ($pythonCommand -and $pythonCommand.Source -notlike '*WindowsApps*') {
            $candidates += @{ Path = $pythonCommand.Source; Arguments = @() }
        }
        foreach ($path in @("$env:LOCALAPPDATA\Programs\Python\Python312\python.exe", 'C:\Python312\python.exe')) {
            if (Test-Path -LiteralPath $path) { $candidates += @{ Path = $path; Arguments = @() } }
        }
    }
    $selected = $null
    foreach ($candidate in $candidates) {
        try {
            $candidateArguments = @($candidate.Arguments)
            & $candidate.Path @candidateArguments -c $probe 2>$null
            if ($LASTEXITCODE -eq 0) { $selected = $candidate; break }
        } catch { continue }
    }
    if (-not $selected) {
        throw 'Python 3.12 (64-bit), including Tcl/Tk, was not found. Install it from python.org, then run this installer again. You can also supply -Python <path-to-python.exe>.'
    }
    $environmentPython = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
    if (-not (Test-Path -LiteralPath $environmentPython)) {
        Write-Host '[1/3] Creating the project environment...'
        $selectedArguments = @($selected.Arguments)
        & $selected.Path @selectedArguments -m venv (Join-Path $PSScriptRoot '.venv')
        if ($LASTEXITCODE -ne 0) { throw 'Unable to create the project environment.' }
    }
    & $environmentPython -c $probe
    if ($LASTEXITCODE -ne 0) { throw 'The existing .venv is not a compatible Python 3.12 x64 environment. Rename it and run the installer again.' }
    $requirements = if ($Voice) { 'requirements-voice.txt' } else { 'requirements.txt' }
    Write-Host '[2/3] Installing dependencies into .venv...'
    & $environmentPython -m pip install -r (Join-Path $PSScriptRoot $requirements)
    if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed. Check your connection and retry.' }
    & $environmentPython -m pip check
    if ($LASTEXITCODE -ne 0) { throw 'Dependency consistency check failed.' }
    Write-Host '[3/3] Checking the installation...'
    & $environmentPython -c 'import tkinter,numpy,pystray; from PIL import Image; from winrt.windows.media.control import GlobalSystemMediaTransportControlsSessionManager'
    if ($LASTEXITCODE -ne 0) { throw 'A required component could not be loaded.' }
    Write-Host 'Xiaohei Wander: dependencies ready.'
    if ($Voice) {
        & $environmentPython (Join-Path $PSScriptRoot 'setup_voice.py')
        if ($LASTEXITCODE -ne 0) { throw 'The pet is installed, but the optional voice model download failed. Run the installer with -Voice again to retry.' }
    }
    Write-Host 'Done. Double-click the pet launcher in this folder. Voice stays off until you enable it in the pet menu.' -ForegroundColor Green
} finally {
    Pop-Location
}
