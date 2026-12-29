@echo off
setlocal enabledelayedexpansion
REM Nothing OS 5.0 Hybrid Port (Galaxian MTK + Phone 3 Metroid features)
REM for Xiaomi 14T (degas) on base OS3.0.306.0.WNEEUXM
REM Run with Xiaomi 14T in BOOTLOADER (Fastboot) mode (Power + Vol-) connected via USB.

cd /d "%~dp0"
set FB=fastboot
where %FB% >nul 2>&1 || (
    echo ERROR: fastboot not found in PATH. Install Android platform-tools.
    pause
    exit /b 1
)

for %%F in (system.img system_ext.img product.img vbmeta.img vbmeta_system.img vbmeta_vendor.img) do (
    if not exist "%%F" (
        echo ERROR: Missing %%F in %cd%
        pause
        exit /b 1
    )
)

echo ==^> Checking connected device...
set PROD=
for /f "tokens=2" %%A in ('%FB% getvar product 2^>^&1 ^| findstr /b "product:"') do set PROD=%%A
if /i not "%PROD%"=="degas" (
    echo ERROR: Expected Xiaomi 14T ^(degas^), got: '%PROD%'
    pause
    exit /b 1
)

set SLOT=a
for /f "tokens=2" %%A in ('%FB% getvar current-slot 2^>^&1 ^| findstr /b "current-slot:"') do set SLOT=%%A
if /i "%SLOT%"=="a" (set OTHER=b) else (set OTHER=a)
echo ==^> Detected Xiaomi 14T ^(degas^), active slot: %SLOT% ^(inactive: %OTHER%^)

echo ==^> Disabling AVB / dm-verity on stock OS3.0.306.0.WNEEUXM vbmeta...
%FB% --disable-verity --disable-verification flash vbmeta vbmeta.img || goto :err
%FB% --disable-verity --disable-verification flash vbmeta_system vbmeta_system.img || goto :err
%FB% --disable-verity --disable-verification flash vbmeta_vendor vbmeta_vendor.img || goto :err

echo ==^> Rebooting to fastbootd...
%FB% reboot fastboot || goto :err
timeout /t 6 /nobreak >nul
:wait_fbd
%FB% getvar is-userspace 2>&1 | findstr /i "is-userspace: yes" >nul
if errorlevel 1 (
    timeout /t 2 /nobreak >nul
    goto :wait_fbd
)
echo ==^> Device is in fastbootd.

echo ==^> Canceling any pending Virtual A/B snapshot merge...
%FB% snapshot-update cancel 2>nul

echo ==^> Freeing super space and removing HyperOS mi_ext overlay partition...
for %%P in (mi_ext_%SLOT% mi_ext_%OTHER% product_%OTHER% system_ext_%OTHER% system_%OTHER% mi_ext_%SLOT%-cow product_%SLOT%-cow system_ext_%SLOT%-cow system_%SLOT%-cow) do (
    %FB% delete-logical-partition %%P 2>nul
)

echo ==^> Flashing Nothing OS 5.0 Hybrid logical partitions ^(slot %SLOT%^)...
%FB% flash system system.img || goto :err
%FB% flash system_ext system_ext.img || goto :err
%FB% flash product product.img || goto :err

echo.
set /p WIPE="Wipe userdata? REQUIRED when switching from HyperOS or another ROM [Y/n]: "
if /i not "%WIPE%"=="n" (
    %FB% -w || goto :err
)

echo ==^> Rebooting into Nothing OS 5.0...
%FB% reboot
echo ==^> Done! First boot takes 3-5 minutes.
pause
exit /b 0

:err
echo.
echo ERROR: Flashing failed! Do NOT lock bootloader. Check USB cable / drivers / base firmware.
pause
exit /b 1
