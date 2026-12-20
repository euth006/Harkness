@echo off
setlocal
cd /d "%~dp0" || exit /b 1
set "repo=https://github.com/euth006/OpenPeriferic.git"
if not exist .git git init -b main
if not exist .git goto falha
set "etapa=verificar branch"
for /f "delims=" %%B in ('git branch --show-current') do set "branch=%%B"
if not "%branch%"=="main" goto falha
set "etapa=vincular repositorio"
git remote get-url origin >nul 2>&1
if errorlevel 1 (
  git remote add origin "%repo%" || goto falha
)
set "destino="
for /f "delims=" %%U in ('git remote get-url --push origin') do set "destino=%%U"
if /I not "%destino%"=="%repo%" goto falha
set "etapa=preparar arquivos"
git add -- PublicarAuto.cmd publicar_auto.py DiagnosticarDongle.cmd DiagnosticarTeclado.cmd .gitignore .github/workflows/publicar.yml publicar.ps1 Publicar.cmd instalador.iss main.py requirements.txt README.md LICENSE interface || goto falha
set "etapa=criar commit"
git diff --cached --quiet
if errorlevel 2 goto falha
if errorlevel 1 (
  git -c user.name=euth006 -c user.email=euth006@users.noreply.github.com commit -m "Atualizar OpenPeriferic" || goto falha
)
set "etapa=enviar ao GitHub"
git push -u origin main || goto falha
echo Enviado. Acompanhe em https://github.com/euth006/OpenPeriferic/actions
pause
exit /b 0
:falha
echo Falha na etapa: %etapa%. Confira a mensagem acima.
pause
exit /b 1
