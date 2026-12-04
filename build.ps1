param(
    [string]$Python = "$PSScriptRoot/.venv/Scripts/python.exe",
    [switch]$DesktopShortcut,
    [switch]$Package
)

$ErrorActionPreference = 'Stop'
$project = $PSScriptRoot
$upstream = Join-Path $project 'upstream'
$entry = Join-Path $project 'testlab.py'
$name = 'GTA-VI-TestLab'
$versionLine = Select-String -LiteralPath $entry -Pattern "^VERSION = '(\d+\.\d+\.\d+)'$"
$version = $versionLine.Matches.Groups[1].Value
if (-not $version) { throw 'Application version is missing' }
$versionTuple = $version.Replace('.', ', ') + ', 0'
$build = Join-Path $project 'build'
$app = Join-Path $project "dist/$name"
New-Item -ItemType Directory -Force -Path $build | Out-Null
$versionFile = Join-Path $build 'windows-version.txt'
@"
VSVersionInfo(
    ffi=FixedFileInfo(filevers=($versionTuple), prodvers=($versionTuple), mask=0x3f,
                      flags=0, OS=0x40004, fileType=1, subtype=0, date=(0, 0)),
    kids=[StringFileInfo([StringTable('040904b0', [
        StringStruct('FileDescription', 'GTA VI Test Lab'),
        StringStruct('FileVersion', '$version'),
        StringStruct('OriginalFilename', '$name.exe'),
        StringStruct('ProductName', 'GTA VI Test Lab'),
        StringStruct('ProductVersion', '$version'),
        StringStruct('CompanyName', 'DKSuspect'),
    ])]), VarFileInfo([VarStruct('Translation', [1033, 1200])])],
)
"@ | Set-Content -LiteralPath $versionFile -Encoding ascii

& $Python -m PyInstaller $entry --name $name --windowed --onedir --noconfirm --clean --noupx `
    --version-file $versionFile --distpath "$project/dist" --workpath "$build/work" --specpath $build `
    --paths "$upstream/engine" --paths "$upstream/engine/workers" --paths "$upstream/vendor" `
    --hidden-import poc.dt_discovery --hidden-import poc.dt_local_saves --hidden-import poc.dt_metadata `
    --hidden-import poc.dt_source --hidden-import poc.dt_pair --hidden-import dl_worker
if ($LASTEXITCODE -ne 0) { throw 'PyInstaller failed' }

# Windows supplies these through Microsoft's Visual C++ Redistributable.
foreach ($runtime in @('VCRUNTIME140.dll', 'VCRUNTIME140_1.dll')) {
    $runtimeFile = Join-Path $app "_internal/$runtime"
    if (Test-Path -LiteralPath $runtimeFile -PathType Leaf) { Remove-Item -LiteralPath $runtimeFile }
}
$notices = Join-Path $app 'upstream'
New-Item -ItemType Directory -Force -Path "$notices/vendor" | Out-Null
Copy-Item -LiteralPath "$upstream/LICENSE", "$upstream/NOTICE", "$upstream/CREDITS.md" -Destination $notices
Copy-Item -LiteralPath "$upstream/vendor/README.md" -Destination "$notices/vendor"
Copy-Item -LiteralPath "$project/LICENSE", "$project/README.md", "$project/CHANGELOG.md", "$project/CONTRIBUTORS.md", "$project/docs" `
    -Destination $app -Recurse

if ($Package) {
    $assets = Join-Path $project 'dist/release'
    New-Item -ItemType Directory -Force -Path $assets | Out-Null
    $zip = Join-Path $assets "$name-v$version-windows-x64.zip"
    Compress-Archive -LiteralPath $app -DestinationPath $zip -Force
    $checksum = (Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash.ToLowerInvariant()
    "$checksum  $(Split-Path $zip -Leaf)" | Set-Content -LiteralPath "$assets/SHA256SUMS.txt" -Encoding ascii
    Write-Output $zip
}

if ($DesktopShortcut) {
    $desktop = [Environment]::GetFolderPath('DesktopDirectory')
    $shortcutPath = Join-Path $desktop 'GTA VI Test Lab.lnk'
    $previous = Join-Path $desktop 'Test Lab GTA VI.lnk'
    if ((Test-Path -LiteralPath $previous) -and -not (Test-Path -LiteralPath $shortcutPath)) {
        Move-Item -LiteralPath $previous -Destination $shortcutPath
    }
    $shell = New-Object -ComObject WScript.Shell
    $shortcut = $shell.CreateShortcut($shortcutPath)
    $shortcut.TargetPath = Join-Path $app "$name.exe"
    $shortcut.WorkingDirectory = $app
    $shortcut.Description = 'GTA VI story-mode save testing for PS5'
    $shortcut.Save()
    Write-Output $shortcutPath
}
