@echo off
rem Starts the FaceSkin AI reminder worker. Leave this window open.
cd /d "%~dp0"
"%USERPROFILE%\faceskin-venv\Scripts\python.exe" worker.py
pause
