@echo off
cd /d "%~dp0"
if not exist _work\interaction\ribbon.dll call scripts\build_ribbon.bat
if not exist _work\interaction\ribbon.dll goto fail
if not exist viewer_lab.blend BlenderPortable\blender.exe -b viewer.blend --python-exit-code 1 --python scripts\build_lab.py
if not exist viewer_lab.blend goto fail
start "" /belownormal BlenderPortable\blender.exe --window-geometry 160 80 1760 1080 viewer_lab.blend
exit /b
:fail
echo Failed to prepare the interaction lab. See README.md.
pause
