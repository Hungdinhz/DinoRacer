# Build DinoRacer Ultimate cho Web (HTML5 / WebAssembly qua Pygbag)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

Write-Host "=== 1. Nén nhạc nền sang OGG để tải Web nhanh ===" -ForegroundColor Cyan
python tools/compress_audio.py

Write-Host "=== 2. Build WebAssembly với Pygbag ===" -ForegroundColor Cyan
Write-Host "Luu y: Neu chua cai pygbag, chay: pip install pygbag" -ForegroundColor Yellow
python -m pygbag --build --ume_block 0 --title "DinoRacer Ultimate" --icon assets/images/ui/app_icon.png .

Write-Host "[OK] Web build hoàn tất tại: build\web\" -ForegroundColor Green
Write-Host "Ban co the nen thu muc build\web\ thanh file .zip de upload len itch.io (HTML5) hoac deploy len Cloudflare Pages / GitHub Pages." -ForegroundColor Cyan
