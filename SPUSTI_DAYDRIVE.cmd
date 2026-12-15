@echo off
setlocal
set "DAYDRIVE_FILE=%~f0"
echo B3D DayDrive - kontrolujem aplikaciu...
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoLogo -NoProfile -Command "$ErrorActionPreference='Stop'; $s=[IO.File]::ReadAllText($env:DAYDRIVE_FILE); & ([scriptblock]::Create(($s -split '###DAYDRIVE###',3)[2]))"
if errorlevel 1 (
 echo DayDrive sa nepodarilo spustit. Skontroluj internet alebo pouzi ZIP z GitHubu.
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
$api='https://api.github.com/repos/B3dsk/70mai/actions'
$headers=@{'User-Agent'='B3D-DayDrive-Launcher'}
$id=[long]16930672082
$hash='7e865af5e32d53167c93830fe7b78a2c3a1d2376a8114784c59358f14d77f378'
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
    throw 'Okno DayDrive sa nezobrazilo do 20 sekund. Skontroluj beziace aplikacie.'
}
$old=Get-ChildItem -LiteralPath $root -Directory | Where-Object {
    $_.Name -match '^\d+$' -and (Test-Path -LiteralPath (Join-Path $_.FullName 'ready.txt')) -and (Test-Path -LiteralPath (Join-Path $_.FullName 'DayDrive.exe'))
} | Sort-Object {[long]$_.Name} -Descending | Select-Object -First 1
try {
    $list=Invoke-RestMethod "$api/artifacts?per_page=30" -Headers $headers -TimeoutSec 5
    foreach($a in $list.artifacts) {
        if($a.expired -or $a.workflow_run.head_repository_id -ne 1498346394 -or $a.workflow_run.head_branch -ne 'main' -or $a.name -notlike 'DayDrive-*-DEV-Windows-x64' -or $a.digest -notmatch '^sha256:[a-f0-9]{64}$' -or [long]$a.id -le $id){continue}
        $run=Invoke-RestMethod "$api/runs/$([long]$a.workflow_run.id)" -Headers $headers -TimeoutSec 5
        if($run.conclusion -eq 'success' -and $run.path -eq '.github/workflows/windows.yml' -and $run.head_sha -eq $a.workflow_run.head_sha -and $run.head_branch -eq 'main'){
            $id=[long]$a.id
            $hash=$a.digest.Substring(7)
            break
        }
    }
} catch {Write-Host 'Kontrola aktualizacii nie je dostupna.'}
if($old -and [long]$old.Name -ge $id){Start-DayDrive $old.FullName; exit 0}
$stage=Join-Path $root ([guid]::NewGuid().ToString('N'))
[IO.Directory]::CreateDirectory($stage) | Out-Null
try {
    $zip=Join-Path $stage 'DayDrive.zip'
    $local=Join-Path (Split-Path -LiteralPath $env:DAYDRIVE_FILE) 'DayDrive-0.1-DEV-Windows-x64.zip'
    if((Test-Path -LiteralPath $local) -and (Read-Digest $local) -eq $hash) {
        Copy-Item -LiteralPath $local -Destination $zip
    } else {
        Write-Host "Stahujem prenosny balik $id cez nightly.link..."
        Invoke-WebRequest "https://nightly.link/B3dsk/70mai/actions/artifacts/$id.zip" -UseBasicParsing -TimeoutSec 180 -OutFile $zip
    }
    if((Read-Digest $zip) -ne $hash){throw 'Neplatny SHA-256 balika.'}
    Write-Host 'Kontrola SHA-256 OK. Rozbalujem...'
    $folder=Join-Path $stage 'app'
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    [IO.Compression.ZipFile]::ExtractToDirectory($zip,$folder)
    if(!(Test-Path -LiteralPath (Join-Path $folder 'DayDrive.exe')) -or !(Test-Path -LiteralPath (Join-Path $folder '_internal'))){throw 'Neuplny balik.'}
    $dest=Join-Path $root "$id"
    if(Test-Path -LiteralPath $dest){[IO.Directory]::Move($dest,(Join-Path $stage 'previous'))}
    [IO.Directory]::Move($folder,$dest)
    Start-DayDrive $dest
    [IO.File]::WriteAllText((Join-Path $dest 'ready.txt'),$hash)
} catch {
    if(!$old){throw}
    Write-Warning $_.Exception.Message
    Start-DayDrive $old.FullName
} finally {
    Remove-Item -LiteralPath $stage -Recurse -Force -ErrorAction SilentlyContinue
}
exit 0
