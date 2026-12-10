@echo off
setlocal EnableDelayedExpansion
title PhineasTools - Mirror Validation add-on to Blender

REM ==========================================================================
REM  Dong bo code Blender_ValidationTool vao Blender (moi version da cai).
REM
REM    Mirror_To_Blender.bat          -> robocopy /MIR (copy, chay lai sau moi lan sua)
REM    Mirror_To_Blender.bat link     -> tao junction: Blender doc thang code trong repo,
REM                                      sua xong chi can F3 > Reload Scripts trong Blender
REM
REM  Dich: %APPDATA%\Blender Foundation\Blender\<version>\extensions\user_default\phineastools_validation
REM  Lan dau: mo Blender > Preferences > Add-ons, bat "PhineasTools Validation".
REM  Ban .zip da cai (cung id) se bi ghi de, khong can go cai dat.
REM ==========================================================================

set "SRC=%~dp0Blender_ValidationTool"
set "ADDON_ID=phineastools_validation"
set "BLENDER_ROOT=%APPDATA%\Blender Foundation\Blender"
set "MODE=%~1"

if not exist "%SRC%\blender_manifest.toml" (
    echo [ERROR] Khong tim thay add-on tai: %SRC%
    goto :end
)
if not exist "%BLENDER_ROOT%" (
    echo [ERROR] Khong tim thay thu muc Blender: %BLENDER_ROOT%
    echo         Hay mo Blender 4.2+ it nhat 1 lan roi chay lai.
    goto :end
)

set FOUND=0
for /d %%V in ("%BLENDER_ROOT%\*") do (
    set "VER=%%~nxV"
    REM Thu muc con = version Blender (4.2, 5.0...). Can Blender 4.2+ (Extensions).
    set "DST=%%V\extensions\user_default\%ADDON_ID%"
    call :sync "%%V" "!DST!" "!VER!"
    set FOUND=1
)
if "%FOUND%"=="0" echo [WARN] Chua co version Blender nao duoc cau hinh trong %BLENDER_ROOT%
goto :end


:sync
set "VERDIR=%~1"
set "DST=%~2"
set "VER=%~3"
if not exist "%VERDIR%\extensions\user_default" mkdir "%VERDIR%\extensions\user_default"

REM Kiem tra DST hien tai co phai junction khong
set ISLINK=0
for /f "delims=" %%L in ('dir /AL /B "%VERDIR%\extensions\user_default" 2^>nul') do (
    if /i "%%L"=="%ADDON_ID%" set ISLINK=1
)

if /i "%MODE%"=="link" (
    if "!ISLINK!"=="1" (
        echo [OK]   Blender %VER%: junction da ton tai
        exit /b 0
    )
    if exist "%DST%" rmdir /s /q "%DST%"
    mklink /J "%DST%" "%SRC%" >nul && echo [OK]   Blender %VER%: junction -^> %SRC%
    exit /b 0
)

REM Mode mirror: neu dang la junction thi go link truoc (rmdir khong /s chi xoa link,
REM khong dung vao code trong repo), sau do copy that.
if "!ISLINK!"=="1" rmdir "%DST%"
robocopy "%SRC%" "%DST%" /MIR /XD __pycache__ .git /XF *.pyc *.blend1 /NFL /NDL /NJH /NJS /NP >nul
if !ERRORLEVEL! GEQ 8 (
    echo [ERROR] Blender %VER%: robocopy loi ^(code !ERRORLEVEL!^)
) else (
    echo [OK]   Blender %VER%: mirrored -^> %DST%
)
exit /b 0


:end
echo.
echo Trong Blender: F3 ^> "Reload Scripts" de nap code moi (hoac khoi dong lai Blender).
pause
