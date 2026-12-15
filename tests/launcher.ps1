$ErrorActionPreference='Stop'
$dist=(Resolve-Path 'dist/DayDrive').Path
$zip=Join-Path $PWD 'DayDrive-Windows-x64.zip'
$work=Join-Path $env:RUNNER_TEMP 'DayDrive test space'
$env:LOCALAPPDATA=Join-Path $work 'Local'
New-Item $work -ItemType Directory -Force | Out-Null
$launcher=Join-Path $work 'SPUSTI_DAYDRIVE.cmd'
function Check-Window($script,$arg='') {
    Push-Location (Split-Path $script)
    try {
        $line=(Split-Path $script -Leaf)+" $arg <nul"
        cmd.exe /d /c $line
        if($LASTEXITCODE -ne 0){throw "Failed $line"}
        for($i=0;$i -lt 50;$i++){
            $app=Get-Process DayDrive -ErrorAction SilentlyContinue | Where-Object MainWindowTitle -like 'B3D DayDrive*'
            if($app){break}
            Start-Sleep -Milliseconds 300
        }
        if(@($app).Count -ne 1){throw "Expected one window for $line"}
        $app.Path
        $app.Kill()
        $app.WaitForExit()
    } finally {Pop-Location}
}
$portable=Join-Path $dist 'DAYDRIVE_PORTABLE.cmd'
@'
@echo off
if not exist "%~dp0_internal\" goto missing
if not exist "%~dp0DayDrive.exe" goto missing
start "" /D "%~dp0." "%~dp0DayDrive.exe"
exit /b 0
:missing
echo Rozbal cely DayDrive-Windows-x64.zip spolu s priecinkom _internal.
pause
exit /b 1
'@ | Set-Content $portable -Encoding ascii
Check-Window $portable
[IO.Compression.ZipFile]::CreateFromDirectory($dist,$zip)
$hash=(Get-FileHash $zip -Algorithm SHA256).Hash
$original=[IO.File]::ReadAllText((Resolve-Path 'SPUSTI_DAYDRIVE.cmd'))
# Substitute only GitHub HTTP calls in a temporary launcher copy.
function Fixture($expected) {
    $source=$original -replace '(?m)^    \$meta=Invoke-RestMethod[^\r\n]*',('    $$meta=@{assets=@(@{name="DayDrive-Windows-x64.zip";state="uploaded";digest="sha256:'+$expected+'"})}')
    $source=$source -replace '(?m)^            Invoke-WebRequest [^\r\n]*','            Copy-Item -LiteralPath $$env:FIXTURE_ZIP -Destination $$zip'
    if($source -eq $original -or $source.Contains('Invoke-WebRequest') -or $source.Contains('Invoke-RestMethod')){throw 'Missing mock'}
    [IO.File]::WriteAllText($launcher,$source)
}
$env:FIXTURE_ZIP=$zip
Fixture $hash
Check-Window $launcher
$root=Join-Path $env:LOCALAPPDATA 'B3D\DayDrive\portable'
$installed=Get-ChildItem $root -Directory | Select-Object -First 1
if(!(Test-Path "$installed\ready.txt")){throw 'Missing verified cache'}
Copy-Item SPUSTI_DAYDRIVE.cmd $launcher -Force
Check-Window $launcher '--offline'
Fixture ('0'*64)
Check-Window $launcher
if(@(Get-ChildItem $root -Directory).Count -ne 1){throw 'Corrupt update was installed'}
$broken=Join-Path $root '99999999999'
Copy-Item $installed.FullName $broken -Recurse
Remove-Item "$broken\_internal" -Recurse -Force
Check-Window $launcher '--offline'
Remove-Item "$installed\DayDrive.exe"
Fixture $hash
Check-Window $launcher
Write-Host 'PASS portable, install, offline, bad SHA rollback, damaged cache, repair'
