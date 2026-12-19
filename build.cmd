@echo off
setlocal
cd /d "%~dp0native"
set "VS=C:\Program Files\Microsoft Visual Studio\18\Insiders"
if not exist "%VS%\VC\Auxiliary\Build\vcvars64.bat" for /f "usebackq tokens=*" %%i in ("%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe" -latest -prerelease -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath) do set "VS=%%i"
call "%VS%\VC\Auxiliary\Build\vcvars64.bat"
if errorlevel 1 exit /b 1
cl /nologo /std:c11 /W4 /O2 /MT /LD replay.c /Fe:dispatch.dll
