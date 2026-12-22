@echo off
setlocal EnableExtensions
cd /d "%~dp0" || goto :fail
py -3.7-32 -m PyInstaller --version >nul 2>&1 || (echo Python 3.7 32-bit or PyInstaller missing. & goto :fail)
py -3.7-32 -m PyInstaller --noconfirm --onefile --windowed --name dbfcleaner_gui --distpath dist_latest --workpath build_latest --specpath build_latest main_gui.py || goto :fail
py -3.7-32 -m PyInstaller --noconfirm --onefile --console --name dbfcleaner_cli --distpath dist_latest --workpath build_latest --specpath build_latest main_cli.py || goto :fail
set "SOURCE="
for /f "usebackq delims=" %%F in (`powershell.exe -NoProfile -Command "$x=Get-ChildItem -File -Filter 'dbfcleaner_v*.py' | Where-Object { $_.Name -match '^dbfcleaner_v[0-9]+(\.[0-9]+){0,3}\.py$' }; $f=$x | Sort-Object { $v=$_.BaseName -replace '^.*_v',''; if($v -notmatch '\.'){$v+='.0'}; [version]$v } -Descending | Select-Object -First 1; if($f){$f.Name}"`) do set "SOURCE=%%F"
if not defined SOURCE (echo Standalone DBF cleaner source missing. & goto :fail)
echo Building standalone from %SOURCE%
py -3.7-32 -m PyInstaller --noconfirm --onefile --windowed --name dbfcleaner_standalone --distpath dist_latest --workpath build_latest --specpath build_latest "%SOURCE%" || goto :fail
echo Three EXEs built in dist_latest.
pause
exit /b 0
:fail
echo Build failed.
pause
exit /b 1
