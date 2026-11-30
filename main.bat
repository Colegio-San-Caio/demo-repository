@echo off
TITLE CLIenv — 64-bit Boot Box & QxD Math Engine [0x5f3759df]
echo ========================================================
echo CLIenv 64-bit Boot Box & Fast Inverse Square Root Engine
echo Magic Constant: 0x5f3759df (i = 0x5f3759df - (i >> 1))
echo Store ID: 9NBNTWPZQF7R ^| Publisher: Kai Olaf Ketelhut
echo ========================================================
echo.
if exist clienv_bootbox.bat (
    call clienv_bootbox.bat
) else (
    echo [INFO] Launching default CLI environment...
    cmd.exe /k
)
