@echo off
where python >nul 2>nul || (echo python not found & exit /b 3)
python -I "%~dp0verify.py" "%CD%"
exit /b %ERRORLEVEL%
