@echo off
chcp 65001 >nul
pushd "%~dp0.."
echo Launching WSN-Fog-SLM-JEV Graphical Control Center in WSL2 (Ubuntu)...
wsl -d Ubuntu -- bash ./scripts/run_wsl_gui.sh
if errorlevel 1 pause
popd
