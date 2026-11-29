# Build DinoRacer Ultimate cho Windows Desktop (Portable ZIP + optional Inno Setup Installer)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

Write-Host "=== 1. Kiểm tra & nén nhạc nền (nếu có ffmpeg/soundfile) ===" -ForegroundColor Cyan
python tools/compress_audio.py

Write-Host "=== 2. Chạy bộ kiểm thử tự động trước khi build ===" -ForegroundColor Cyan
$env:SDL_VIDEODRIVER = "dummy"
$env:SDL_AUDIODRIVER = "dummy"
python -m unittest discover -s tests -v
Remove-Item Env:SDL_VIDEODRIVER -ErrorAction SilentlyContinue
Remove-Item Env:SDL_AUDIODRIVER -ErrorAction SilentlyContinue

Write-Host "=== 3. Đóng gói bằng PyInstaller ===" -ForegroundColor Cyan
pyinstaller --noconfirm --clean --workpath build/work --distpath dist build/dino_racer.spec

Write-Host "=== 4. Nén bản Portable ZIP ===" -ForegroundColor Cyan
$ZipOut = "dist\DinoRacer_Windows_Portable_v1.0.zip"
if (Test-Path $ZipOut) { Remove-Item $ZipOut -Force }
Compress-Archive -Path "dist\DinoRacer\*" -DestinationPath $ZipOut -CompressionLevel Optimal
Write-Host "[OK] Portable ZIP: $ZipOut" -ForegroundColor Green

$Iscc = Get-Command "ISCC.exe" -ErrorAction SilentlyContinue
if ($Iscc) {
    Write-Host "=== 5. Tạo bộ cài Installer bằng Inno Setup ===" -ForegroundColor Cyan
    & $Iscc.Source "build\installer.iss"
    Write-Host "[OK] Installer built in dist\" -ForegroundColor Green
} else {
    Write-Host "[INFO] Không thấy Inno Setup (ISCC.exe). Bạn có thể chia sẻ ngay file Portable ZIP hoặc cài Inno Setup 6 để tạo .exe Setup." -ForegroundColor Yellow
}
