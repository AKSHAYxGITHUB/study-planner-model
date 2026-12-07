# Start the app on a clean slate.
#
# Streamlit re-reads the page scripts on every rerun, but keeps imported modules
# (src/*.py) cached in memory. Editing the design system or the models while a
# server is running therefore gives you a half-old app — and a stale server also
# keeps port 8501, so a second `streamlit run` silently does nothing.
# This script kills any running server first, so what you see is what is on disk.
param([int]$Port = 8501)

$root = Split-Path -Parent $PSScriptRoot

Get-CimInstance Win32_Process -Filter "Name='python.exe'" |
    Where-Object { $_.CommandLine -like "*streamlit*" } |
    ForEach-Object {
        Write-Host "stopping existing server (pid $($_.ProcessId))"
        Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue
    }
Start-Sleep -Seconds 2

Get-ChildItem -Path $root -Filter __pycache__ -Recurse -Directory -ErrorAction SilentlyContinue |
    Remove-Item -Recurse -Force -ErrorAction SilentlyContinue

Write-Host "starting on http://localhost:$Port"
Set-Location $root
streamlit run app/Home.py --server.port $Port
