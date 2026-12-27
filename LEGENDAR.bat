@echo off
setlocal EnableExtensions
title Legendador PT - Gemini
color 0B

rem =====================================================================
rem  LEGENDAR.bat - legendas PT-PT / PT-BR com GEMINI (sem Whisper)
rem  Uso normal: arrasta um video para cima deste .bat
rem  Uso avancado: LEGENDAR.bat "video.mp4" [ja|pt-br|pt-pt] [pt-pt|pt-br] [s|n]
rem =====================================================================

set "SKILL=%~dp0"
if not exist "%SKILL%scripts\legendador.py" set "SKILL=C:\Users\Escola\.dsh\skills\legendador-pt\"
if not exist "%SKILL%scripts\legendador.py" (
  echo.
  echo ERRO: nao encontrei a skill legendador-pt.
  echo Copia este .bat para a pasta da skill ou confirma: %SKILL%
  echo.
  pause
  exit /b 1
)
set "PY=C:\Python314\python.exe"
if not exist "%PY%" set "PY=python"

set "VIDEO=%~1"
if not defined VIDEO (
  echo.
  echo =====================================================
  echo   LEGENDADOR PT - Gemini - so Gemini, sem Whisper
  echo =====================================================
  echo.
  echo Arrasta o video para cima deste .bat OU cola aqui o caminho.
  echo.
  set /p "VIDEO=Caminho do video: "
)
set "VIDEO=%VIDEO:"=%"
if not exist "%VIDEO%" (
  echo.
  echo ERRO: video nao encontrado: "%VIDEO%"
  echo.
  pause
  exit /b 1
)

rem ---- chave Gemini ----
set "KEY=%USERPROFILE%\.config\legendador\gemini_api_key.txt"
if exist "%KEY%" goto key_ok
if defined GEMINI_API_KEY goto key_ok
echo.
echo ERRO: nao encontrei a chave Gemini em:
echo   %KEY%
echo Cria uma em https://aistudio.google.com/app/apikey e guarda-a nesse ficheiro
echo ^(ou define a variavel de ambiente GEMINI_API_KEY^).
echo.
pause
exit /b 1
:key_ok

rem ---- argumentos opcionais (para testes/automacao) ----
set "SRC="
set "TGT="
if /I "%~2"=="ja" set "SRC=ja"
if /I "%~2"=="pt-br" set "SRC=pt-BR"
if /I "%~2"=="pt-pt" set "SRC=pt-PT"
if /I "%~3"=="pt-pt" set "TGT=pt-PT"
if /I "%~3"=="pt-br" set "TGT=pt-BR"
if defined SRC if defined TGT goto have_langs

echo.
echo Video: "%VIDEO%"
echo.
echo 1^) Audio em JAPONES
echo 2^) Audio em PORTUGUES ^(Brasil^)
echo 3^) Audio em PORTUGUES ^(Portugal^)
set "AUDIO="
set /p "AUDIO=Idioma do audio [1-3]: "
if "%AUDIO%"=="1" set "SRC=ja"
if "%AUDIO%"=="2" set "SRC=pt-BR"
if "%AUDIO%"=="3" set "SRC=pt-PT"
if not defined SRC (
  echo Opcao invalida.
  pause
  exit /b 1
)

echo.
echo 1^) Legendas em PT-PT
echo 2^) Legendas em PT-BR
set "LG="
set /p "LG=Idioma da legenda [1-2]: "
if "%LG%"=="1" set "TGT=pt-PT"
if "%LG%"=="2" set "TGT=pt-BR"
if not defined TGT (
  echo Opcao invalida.
  pause
  exit /b 1
)

:have_langs
set "OUTDIR=%~dp1"
if "%OUTDIR:~-1%"=="\" set "OUTDIR=%OUTDIR:~0,-1%"
set "SRT=%OUTDIR%\%~n1.%TGT%.srt"
set "TXT=%OUTDIR%\%~n1.%TGT%.LEIA-ME_DaVinci.txt"
set "DOBURN=%~4"
if defined DOBURN goto run

echo.
echo =====================================================
echo   Video: "%VIDEO%"
echo   Audio: %SRC%   -^>   Legendas: %TGT%
echo   Metodo: GEMINI (so Gemini; sem Whisper)
echo =====================================================
echo.
set /p "DOBURN=Gerar tambem MP4 com legendas queimadas? [s/N]: "

:run
echo.
echo [1/2] A transcrever com Gemini e a gerar o SRT...
echo       Isto pode levar alguns segundos ^(30 s de video ~ 7-20 s^).
echo.
"%PY%" "%SKILL%scripts\legendador.py" legendar "%VIDEO%" --mode auto --asr gemini --source-lang "%SRC%" --target "%TGT%" --out-dir "%OUTDIR%"
if errorlevel 1 (
  echo.
  echo FALHOU. Ve a mensagem acima.
  echo Nao foi usado Whisper ^(modo so Gemini^).
  echo.
  pause
  exit /b 1
)
if not exist "%SRT%" (
  echo.
  echo ERRO: o SRT esperado nao foi criado: "%SRT%"
  echo.
  pause
  exit /b 1
)
echo.
echo SRT criado: "%SRT%"
if exist "%TXT%" echo LEIA-ME DaVinci: "%TXT%"

if /I "%DOBURN%"=="s" goto burn
if /I "%DOBURN%"=="sim" goto burn
if /I "%DOBURN%"=="y" goto burn
if /I "%DOBURN%"=="yes" goto burn

echo.
echo Pronto. Abre o SRT no DaVinci Resolve ^(Importar legendas^) ou noutro editor.
echo.
pause
exit /b 0

:burn
echo.
echo [2/2] A gerar MP4 com legendas queimadas...
echo.
"%PY%" "%SKILL%scripts\queimar.py" "%VIDEO%" "%SRT%"
if errorlevel 1 (
  echo.
  echo Falhou ao queimar as legendas. O SRT ficou criado em: "%SRT%"
  echo.
  pause
  exit /b 1
)
echo.
echo Pronto. Ficou tambem o MP4 legendado ao lado do video.
echo.
pause
exit /b 0
