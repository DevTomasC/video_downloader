@echo off
setlocal
cd /d "%~dp0"
title Build do Video Downloader

echo.
echo ========================================
echo   GERANDO VIDEO DOWNLOADER.EXE
echo ========================================
echo.

where py >nul 2>&1
if errorlevel 1 (
    echo ERRO: Python nao encontrado.
    echo Instale o Python marcando Add Python to PATH.
    pause
    exit /b 1
)

if not exist "main.py" (
    echo ERRO: main.py nao encontrado.
    pause
    exit /b 1
)

echo Instalando dependencias...
py -m pip install -r requirements.txt -r requirements-dev.txt
if errorlevel 1 goto erro

if not exist "ffmpeg.exe" goto baixar_ffmpeg
if not exist "ffprobe.exe" goto baixar_ffmpeg
goto ffmpeg_pronto

:baixar_ffmpeg
echo.
echo Baixando FFmpeg...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12; $url='https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip'; $zip=Join-Path $PWD 'ffmpeg.zip'; $tmp=Join-Path $PWD 'ffmpeg_temp'; Invoke-WebRequest $url -OutFile $zip; if(Test-Path $tmp){Remove-Item $tmp -Recurse -Force}; Expand-Archive $zip $tmp -Force; $ffmpeg=Get-ChildItem $tmp -Filter ffmpeg.exe -Recurse | Select-Object -First 1; $ffprobe=Get-ChildItem $tmp -Filter ffprobe.exe -Recurse | Select-Object -First 1; if(!$ffmpeg -or !$ffprobe){throw 'Executaveis do FFmpeg nao encontrados'}; Copy-Item $ffmpeg.FullName (Join-Path $PWD 'ffmpeg.exe') -Force; Copy-Item $ffprobe.FullName (Join-Path $PWD 'ffprobe.exe') -Force; Remove-Item $zip -Force; Remove-Item $tmp -Recurse -Force"
if errorlevel 1 goto erro

:ffmpeg_pronto
echo.
echo Limpando build anterior...
if exist "build" rmdir /s /q "build"
if exist "dist" rmdir /s /q "dist"
if exist "Video Downloader.spec" del /q "Video Downloader.spec"

echo.
echo Compilando arquivo unico...
py -m PyInstaller ^
    --noconfirm ^
    --clean ^
    --windowed ^
    --onefile ^
    --name "Video Downloader" ^
    --add-binary "ffmpeg.exe;." ^
    --add-binary "ffprobe.exe;." ^
    --collect-all customtkinter ^
    main.py
if errorlevel 1 goto erro

echo.
echo ========================================
echo   BUILD CONCLUIDO COM SUCESSO
echo ========================================
echo.
echo Envie somente este arquivo:
echo dist\Video Downloader.exe
echo.
pause
exit /b 0

:erro
echo.
echo ERRO: o processo de build falhou.
pause
exit /b 1
