@echo off
rem One-time setup. The virtual environment lives outside this folder because
rem the project path is long and Windows has a 260-character limit.
cd /d "%~dp0"
set VENV=%USERPROFILE%\faceskin-venv

if not exist "%VENV%\Scripts\python.exe" py -3.11 -m venv "%VENV%" || goto :error
"%VENV%\Scripts\python.exe" -m pip install --upgrade pip || goto :error
"%VENV%\Scripts\python.exe" -m pip install -r requirements.txt || goto :error
"%VENV%\Scripts\python.exe" scripts\download_models.py || goto :error
if not exist data\food_data.csv "%VENV%\Scripts\python.exe" scripts\build_food_data.py || goto :error
echo.
echo Setup finished. Start the app with run.bat
pause
exit /b 0

:error
echo.
echo Setup failed. Read the message above.
pause
exit /b 1
