[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string]$EngineRoot,
    [switch]$VerifySnapshot,
    [switch]$BuildEditor
)
$ErrorActionPreference = 'Stop'
$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$EngineRoot = (Resolve-Path -LiteralPath $EngineRoot).Path
$Version = Get-Content -LiteralPath (Join-Path $EngineRoot 'Engine/Build/Build.version') -Raw | ConvertFrom-Json
if ($Version.MajorVersion -ne 5 -or $Version.MinorVersion -ne 9 -or $Version.PatchVersion -ne 0) {
    throw 'UE 5.9.0 is required for this saved snapshot.'
}
if ($Version.Changelist -ne 61469031) {
    Write-Warning "Engine changelist differs from the recorded build (61469031). Exact template hashes must still match."
}
$Template = Join-Path $EngineRoot 'Templates/TemplateResources/High/Characters/Content/Mannequins'
$Destination = Join-Path $ProjectRoot 'Game/Content/Characters/Mannequins'
$Stock = @(Get-Content -LiteralPath (Join-Path $ProjectRoot 'Docs/mannequins.sha256.json') -Raw | ConvertFrom-Json)
function Confirm-Hash([string]$Path, [string]$Expected) {
    if (!(Test-Path -LiteralPath $Path -PathType Leaf)) { throw "Missing file: $Path" }
    if ((Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash -ne $Expected) { throw "SHA-256 mismatch: $Path" }
}
function Join-Checked([string]$Base,[string]$Relative) {
    $Full = [IO.Path]::GetFullPath((Join-Path $Base $Relative))
    $Prefix = $Base.TrimEnd([char]'/',[char]'\') + [IO.Path]::DirectorySeparatorChar
    if (!$Full.StartsWith($Prefix,[StringComparison]::OrdinalIgnoreCase)) { throw "Invalid manifest path: $Relative" }
    return $Full
}
# Validate every source and existing destination before any copy.
foreach ($Entry in $Stock) {
    $Source = Join-Checked $Template $Entry.path
    $Target = Join-Checked $Destination $Entry.path
    Confirm-Hash $Source $Entry.sha256
    if (Test-Path -LiteralPath $Target) { Confirm-Hash $Target $Entry.sha256 }
}
foreach ($Entry in $Stock) {
    $Source = Join-Checked $Template $Entry.path
    $Target = Join-Checked $Destination $Entry.path
    if (!(Test-Path -LiteralPath $Target)) {
        New-Item -ItemType Directory -Path (Split-Path -Parent $Target) -Force | Out-Null
        Copy-Item -LiteralPath $Source -Destination $Target
    }
    Confirm-Hash $Target $Entry.sha256
}
Write-Host "PASS: $($Stock.Count) stock mannequin files restored and verified."
# Unreal package files must never remain unresolved Git LFS pointer files.
Get-ChildItem -LiteralPath (Join-Path $ProjectRoot 'Game/Content') -Recurse -File | Where-Object { $_.Extension -in '.uasset','.umap' -and $_.Length -lt 1024 } | ForEach-Object {
    if ((Get-Content -LiteralPath $_.FullName -Raw -ErrorAction Stop).StartsWith('version https://git-lfs.github.com/spec/v1')) {
        throw "Unresolved Git LFS pointer: $($_.FullName). Re-download the repository; this snapshot stores full binary files."
    }
}
if ($VerifySnapshot) {
    $Snapshot = @(Get-Content -LiteralPath (Join-Path $ProjectRoot 'Docs/project-snapshot.sha256.json') -Raw | ConvertFrom-Json)
    foreach ($Entry in $Snapshot) { Confirm-Hash (Join-Checked $ProjectRoot $Entry.path) $Entry.sha256 }
    Write-Host "PASS: $($Snapshot.Count) snapshot files match SHA-256."
}
$Project = Join-Path $ProjectRoot 'Game/Brineworks.uproject'
if ($BuildEditor) {
    $Build = Join-Path $EngineRoot 'Engine/Build/BatchFiles/Build.bat'
    & $Build BrineworksEditor Win64 Development "-Project=$Project" -MaxParallelActions=6 -WaitMutex -NoHotReload
    if ($LASTEXITCODE -ne 0) { throw "UnrealBuildTool failed (exit $LASTEXITCODE)." }
    Write-Host 'PASS: BrineworksEditor Win64 Development built.'
}
Write-Host "Project: $Project"
