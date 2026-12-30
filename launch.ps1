[CmdletBinding()]
param([switch]$Appearance)

$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$environmentPython = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
$windowedPython = Join-Path $PSScriptRoot '.venv\Scripts\pythonw.exe'
if (-not (Test-Path -LiteralPath $environmentPython)) {
    Add-Type -AssemblyName System.Windows.Forms
    [System.Windows.Forms.MessageBox]::Show('请先完整解压项目，并双击“安装依赖.cmd”。安装完成后再启动小黑。', '小黑漫游') | Out-Null
    exit 1
}
& $environmentPython -c 'import tkinter,numpy,pystray; from PIL import Image' 2>$null
if ($LASTEXITCODE -ne 0) {
    Add-Type -AssemblyName System.Windows.Forms
    [System.Windows.Forms.MessageBox]::Show('项目依赖不完整。请重新运行“安装依赖.cmd”，再启动小黑。', '小黑漫游') | Out-Null
    exit 1
}
if (-not (Test-Path -LiteralPath $windowedPython)) { $windowedPython = $environmentPython }
$startupArguments = '"' + (Join-Path $PSScriptRoot 'main.py') + '"'
if ($Appearance) { $startupArguments += ' --appearance' }
Start-Process -FilePath $windowedPython -ArgumentList $startupArguments -WorkingDirectory $PSScriptRoot -WindowStyle Hidden
