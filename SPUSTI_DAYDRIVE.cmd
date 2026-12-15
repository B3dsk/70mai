@echo off
setlocal
set "DAYDRIVE_FILE=%~f0"
set "DD_OFFLINE=0"
if /i "%~1"=="--offline" set "DD_OFFLINE=1"
echo B3D DayDrive - START 03 - kontrolujem aplikaciu...
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoLogo -NoProfile -Command "$ErrorActionPreference='Stop'; $s=[IO.File]::ReadAllText($env:DAYDRIVE_FILE); & ([scriptblock]::Create(($s -split '###DAYDRIVE###',3)[2]))"
if errorlevel 1 (
 echo Spustenie zlyhalo. Prenosny ZIP najdes na
 echo https://github.com/B3dsk/70mai/releases/tag/daydrive-dev
 pause
 exit /b 1
)
exit /b 0
###DAYDRIVE###
$ErrorActionPreference='Stop'
$ProgressPreference='SilentlyContinue'
[Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12
$root=Join-Path $env:LOCALAPPDATA 'B3D\DayDrive\portable'
[IO.Directory]::CreateDirectory($root) | Out-Null
function Read-Digest($file) {
    $stream=[IO.File]::OpenRead($file)
    $sha=[Security.Cryptography.SHA256]::Create()
    try {return [BitConverter]::ToString($sha.ComputeHash($stream)).Replace('-','')}
    finally {$stream.Dispose();$sha.Dispose()}
}
function Start-DayDrive($dir) {
    $exe=Join-Path $dir 'DayDrive.exe'
    $app=Start-Process -FilePath $exe -WorkingDirectory $dir -PassThru
    for($i=0;$i -lt 80;$i++) {
        Start-Sleep -Milliseconds 250
        $app.Refresh()
        if($app.HasExited){throw 'DayDrive sa predcasne ukoncil.'}
        if($app.MainWindowTitle -like 'B3D DayDrive*'){return}
    }
    Write-Warning 'Proces stale bezi. Nespustam dalsiu kopiu.'
    exit 1
}

function Test-Package($dir) {
    if(!(Test-Path -LiteralPath (Join-Path $dir 'DayDrive.exe') -PathType Leaf)){return $false}
    $inner=Join-Path $dir '_internal'
    if(!(Test-Path -LiteralPath $inner -PathType Container)){return $false}
    if(!(Get-ChildItem -LiteralPath $inner -Recurse -Filter 'ffmpeg*.exe' -File | Select-Object -First 1)){return $false}
    $manifest=Join-Path $dir 'files.json'
    if(Test-Path -LiteralPath $manifest){
        $items=Get-Content -LiteralPath $manifest -Raw -Encoding UTF8 | ConvertFrom-Json
        foreach($item in $items){
            $file=Join-Path $dir $item.path
            if(!(Test-Path -LiteralPath $file -PathType Leaf) -or (Read-Digest $file) -ne $item.hash){return $false}
        }
    }
    return $true
}
function Get-Latest {
    $meta=Invoke-RestMethod 'https://api.github.com/repos/B3dsk/70mai/releases/tags/daydrive-dev' -Headers @{'User-Agent'='DayDrive-03'} -TimeoutSec 8
    $asset=$meta.assets | Where-Object {$_.name -eq 'DayDrive-Windows-x64.zip' -and $_.state -eq 'uploaded'} | Select-Object -First 1
    if(!$asset -or $asset.digest -notmatch '^sha256:[a-f0-9]{64}$'){throw 'GitHub neposkytol platny odtlacok ZIP.'}
    return $asset.digest.Substring(7)
}
function Install-DayDrive($digest) {
    $tmp=Join-Path $root ([guid]::NewGuid().ToString('N'))
    [IO.Directory]::CreateDirectory($tmp) | Out-Null
    try {
        $zip=Join-Path $tmp 'package.zip'
        $local=Join-Path (Split-Path -LiteralPath $env:DAYDRIVE_FILE) 'DayDrive-Windows-x64.zip'
        if((Test-Path -LiteralPath $local) -and (Read-Digest $local) -eq $digest){
            Copy-Item -LiteralPath $local -Destination $zip
        } else {
            Write-Host 'Stahujem overenu verziu z GitHub Releases...'
            Invoke-WebRequest 'https://github.com/B3dsk/70mai/releases/download/daydrive-dev/DayDrive-Windows-x64.zip' -UseBasicParsing -TimeoutSec 120 -OutFile $zip
        }
        if((Read-Digest $zip) -ne $digest){throw 'ZIP nema ocakavany SHA-256.'}
        $folder=Join-Path $tmp 'app'
        Add-Type -AssemblyName System.IO.Compression.FileSystem
        [IO.Compression.ZipFile]::ExtractToDirectory($zip,$folder)
        if(!(Test-Package $folder)){throw 'Neuplny balik.'}
        $items=Get-ChildItem -LiteralPath $folder -Recurse -File | ForEach-Object {
            [pscustomobject]@{path=$_.FullName.Substring($folder.Length+1);hash=(Read-Digest $_.FullName)}
        }
        $items | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $folder 'files.json') -Encoding UTF8
        $dir=Join-Path $root ('dev-'+[guid]::NewGuid().ToString('N'))
        [IO.Directory]::Move($folder,$dir)
        Start-DayDrive $dir
        [IO.File]::WriteAllText((Join-Path $dir 'ready.txt'),$digest)
    } finally {Remove-Item -LiteralPath $tmp -Recurse -Force -ErrorAction SilentlyContinue}
}
$cached=@(Get-ChildItem -LiteralPath $root -Directory | Where-Object {
    $_.Name -match '^(\d+|dev-[a-f0-9]{32})$' -and (Test-Path -LiteralPath (Join-Path $_.FullName 'ready.txt'))
} | Sort-Object CreationTimeUtc -Descending)
$digest=$null
if($env:DD_OFFLINE -ne '1'){
    try {$digest=Get-Latest} catch {Write-Warning $_.Exception.Message}
}
$tried=@{}
function Try-Cached($item) {
    $dir=$item.FullName
    if($tried[$dir]){return}
    $tried[$dir]=$true
    try {
        if(!(Test-Package $dir)){throw 'Poskodena kopia.'}
        Write-Host 'Spustam lokalnu verziu...'
        Start-DayDrive $dir
        exit 0
    } catch {Write-Warning $_.Exception.Message}
}
if($digest){
    foreach($item in $cached){
        if((Get-Content -LiteralPath (Join-Path $item.FullName 'ready.txt') -Raw -ErrorAction SilentlyContinue) -eq $digest){Try-Cached $item}
    }
    try {Install-DayDrive $digest;exit 0} catch {Write-Warning $_.Exception.Message}
}
foreach($item in $cached){Try-Cached $item}
throw 'Ziadna funkcna lokalna kopia. Pouzi prenosny ZIP alebo skontroluj pripojenie.'
