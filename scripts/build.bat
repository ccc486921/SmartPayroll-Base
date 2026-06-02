@echo off
cd /d "%~dp0.."
echo Building SmartPayroll...
pyinstaller --onefile --windowed --name="SmartPayroll" --add-data="src/resources;src/resources" --hidden-import=openpyxl --hidden-import=openpyxl.cell._writer --hidden-import=PySide6.QtCore --hidden-import=PySide6.QtGui --hidden-import=PySide6.QtWidgets --hidden-import=sqlite3 --exclude-module=tkinter --exclude-module=unittest --exclude-module=email --clean main.py
echo Build complete. Check dist\SmartPayroll.exe
pause
