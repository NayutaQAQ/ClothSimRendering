@echo off
setlocal
cd /d "%~dp0.."
if not exist _work\interaction mkdir _work\interaction
for /f "usebackq tokens=*" %%i in (`"%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe" -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath`) do set "VSROOT=%%i"
if not defined VSROOT exit /b 1
call "%VSROOT%\VC\Auxiliary\Build\vcvars64.bat" || exit /b 1
pushd _work\interaction
cl /nologo /std:c++17 /O2 /EHsc /LD /MT ..\..\scripts\ribbon.cpp /Fe:ribbon.dll
exit /b %errorlevel%
