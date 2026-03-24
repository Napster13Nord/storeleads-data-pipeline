@echo off
title StoreLeads Pipeline

REM Ask for country code
set /p COUNTRY_CODE="Enter country code (e.g. AE, PT, BR): "

REM Go to the script folder
cd /d "%~dp0"

REM Run the pipeline with the country code
python "%~dp0pipeline_country_clean2.py" %COUNTRY_CODE%

REM Keep window open
echo.
echo ==========================
echo Done. Press any key to close.
echo ==========================
pause >nul