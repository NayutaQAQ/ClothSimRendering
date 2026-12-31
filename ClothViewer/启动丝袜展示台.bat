@echo off
cd /d "%~dp0"
start "" "%~dp0BlenderPortable\blender.exe" --window-geometry 160 80 1760 1080 "%~dp0viewer.blend"
