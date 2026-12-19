@echo off
setlocal
cd /d "%~dp0.."
set "VS=C:\Program Files\Microsoft Visual Studio\18\Insiders"
if not exist "%VS%\VC\Auxiliary\Build\vcvars64.bat" for /f "usebackq tokens=*" %%i in ("%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe" -latest -prerelease -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath) do set "VS=%%i"
call "%VS%\VC\Auxiliary\Build\vcvars64.bat" || exit /b 1
if not exist data mkdir data
cl /nologo /std:c11 /W4 /O2 /MT tests\assignment.c /Fo:data\check.obj /Fe:data\assignment.exe /link /IMPLIB:data\check.lib || exit /b 1
data\assignment.exe || exit /b 1
python -X utf8 -m unittest discover -s tests -v || exit /b 1
