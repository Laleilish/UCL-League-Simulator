$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ProjectRoot

$Python = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $Python)) {
    $Python = "python"
}

Write-Host "==> Running test suite..." -ForegroundColor Cyan
& $Python -m pytest -q
if ($LASTEXITCODE -ne 0) {
    throw "Pytest failed with exit code $LASTEXITCODE"
}

Write-Host "==> Cleaning previous build/dist outputs..." -ForegroundColor Cyan
if (Test-Path "build") {
    Remove-Item "build" -Recurse -Force
}
if (Test-Path "dist\SiKupingBesar") {
    Remove-Item "dist\SiKupingBesar" -Recurse -Force
}
$ZipPath = Join-Path $ProjectRoot "dist\SiKupingBesar-Portable-Windows.zip"
if (Test-Path $ZipPath) {
    Remove-Item $ZipPath -Force
}

Write-Host "==> Building PyInstaller onedir bundle..." -ForegroundColor Cyan
& $Python -m PyInstaller --clean --noconfirm "ucl-league-simulator.spec"
if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller failed with exit code $LASTEXITCODE"
}

$DistDir = Join-Path $ProjectRoot "dist\SiKupingBesar"
$InternalDir = Join-Path $DistDir "_internal"

Write-Host "==> Verifying bundled runtime assets..." -ForegroundColor Cyan
$RequiredPaths = @(
    (Join-Path $DistDir "SiKupingBesar.exe"),
    (Join-Path $InternalDir "streamlit\static\index.html"),
    (Join-Path $InternalDir "app.py"),
    (Join-Path $InternalDir ".streamlit\config.toml"),
    (Join-Path $InternalDir "ui\templates\hero.html"),
    (Join-Path $InternalDir "assets\fonts\Inter-Variable.woff2"),
    (Join-Path $InternalDir "assets\logos\logo-app-mark.png"),
    (Join-Path $InternalDir "assets\logos\arsenal.png"),
    (Join-Path $InternalDir "assets\depelover\febri.png"),
    (Join-Path $InternalDir "assets\depelover\pembimbing.png"),
    (Join-Path $InternalDir "data\Dataset Gabungan\matches.csv"),
    (Join-Path $InternalDir "data\Dataset Gabungan\backtest_2025_26.csv"),
    (Join-Path $InternalDir "data\UEFA\uefa_association_coefficients_2025_26.csv"),
    (Join-Path $InternalDir "data\UEFA\uefa_club_coefficients_2026_27.csv"),
    (Join-Path $InternalDir "data\UCL\ucl_2026_27_teams.csv")
)

foreach ($Path in $RequiredPaths) {
    if (-not (Test-Path $Path)) {
        throw "Missing required bundled file: $Path"
    }
}

$TrimmedDir = Join-Path $InternalDir "data\Liga Domestik 2025-2026"
if (Test-Path $TrimmedDir) {
    throw "Unused domestic dataset folder should not be bundled: $TrimmedDir"
}

Write-Host "==> Packaging portable ZIP..." -ForegroundColor Cyan
Compress-Archive -Path $DistDir -DestinationPath $ZipPath -Force

$FolderBytes = (Get-ChildItem $DistDir -Recurse -File | Measure-Object -Property Length -Sum).Sum
$ZipBytes = (Get-Item $ZipPath).Length

Write-Host ("Build complete!") -ForegroundColor Green
Write-Host ("  Folder : {0} ({1:N1} MB)" -f $DistDir, ($FolderBytes / 1MB))
Write-Host ("  Archive: {0} ({1:N1} MB)" -f $ZipPath, ($ZipBytes / 1MB))
