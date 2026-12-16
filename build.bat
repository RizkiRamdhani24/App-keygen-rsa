@echo off
REM Jalankan di WINDOWS (PyInstaller hanya membuat exe untuk OS tempat ia dijalankan)
python -m pip install -r requirements.txt pyinstaller
pyinstaller --noconfirm --clean --onefile --windowed --add-data "assets;assets" --name SistemGaji main_gui.py
echo.
echo Selesai. File: dist\SistemGaji.exe
pause
