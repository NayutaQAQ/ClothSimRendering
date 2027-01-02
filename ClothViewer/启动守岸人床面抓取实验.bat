@echo off
setlocal
cd /d "%~dp0"
if not exist viewer_bed.blend (
    copy /b viewer.blend viewer_bed.blend >nul || exit /b 1
)
start "" /belownormal "BlenderPortable\blender.exe" -t 8 viewer_bed.blend --python validation/nedo_live_pin_drag_probe.py
