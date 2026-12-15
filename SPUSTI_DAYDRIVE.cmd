@echo off
setlocal
cd /d "%~dp0"
if exist "DayDrive.exe" (
 start "" "DayDrive.exe"
 exit /b
)
if not exist "app.py" (
 echo Rozbal cely ZIP vratane app.py do jedneho priecinka.
 pause
 exit /b 1
)
set "VENV=%LOCALAPPDATA%\B3D\DayDrive\py312"
if not exist "%VENV%\Scripts\python.exe" (
 py -3.12 -m venv "%VENV%" || goto :missing
)
"%VENV%\Scripts\python.exe" -c "import imageio_ffmpeg" >nul 2>nul
if errorlevel 1 (
 "%VENV%\Scripts\python.exe" -m pip install --only-binary=:all: imageio-ffmpeg==0.6.0 || goto :error
)
"%VENV%\Scripts\python.exe" app.py
if errorlevel 1 goto :error
exit /b 0
:missing
echo Nainstaluj Python 3.12 pre Windows s py launcherom a Tcl/Tk.
echo winget install -e --id Python.Python.3.12
:error
pause
exit /b 1
