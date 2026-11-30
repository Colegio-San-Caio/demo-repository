@echo off
TITLE CLIenv — 64-bit Boot Box Runner for 32/64 Apps [Store ID: 9NBNTWPZQF7R]
echo ================================================================
echo          CLIenv 64-BIT BOOT BOX RUNNER (32/64 APP HOST)
echo Store ID: 9NBNTWPZQF7R ^| Publisher: Kai Olaf Ketelhut
echo ================================================================
echo.
echo [1] Launch 64-bit CLI Environment (x64 Native)
echo [2] Launch 32-bit CLI Environment (x86 Compatibility Box)
echo [3] Exit Boot Box
echo.
CHOICE /C 123 /M "Select environment to boot:"
if errorlevel 3 exit /b
if errorlevel 2 goto run_x86
if errorlevel 1 goto run_x64

:run_x64
echo.
echo Starting 64-bit CLIenv Boot Box...
call cli_env_layout_x64\cli.bat
goto end

:run_x86
echo.
echo Starting 32-bit CLIenv Compatibility Box...
call cli_env_layout_x86\cli.bat
goto end

:end
