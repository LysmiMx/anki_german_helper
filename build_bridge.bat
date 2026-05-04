@echo off
:: build_bridge.bat — Build the standalone Windows executable for German Anki Helper Bridge
:: Run from the project root directory.

echo ============================================================
echo  German Anki Helper Bridge — Windows Executable Builder
echo ============================================================
echo.

:: Check Python
where python >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python not found in PATH.
    echo Install Python 3.11+ from https://python.org
    pause
    exit /b 1
)

python --version

:: Check / install PyInstaller
python -c "import PyInstaller" >nul 2>&1
if errorlevel 1 (
    echo Installing PyInstaller...
    python -m pip install pyinstaller
)

:: Install bridge dependencies
echo.
echo Installing dependencies...
python -m pip install -r requirements.txt
python -m pip install pystray pillow

:: Clean previous build
echo.
echo Cleaning previous build artifacts...
if exist "dist\GermanAnkiHelperBridge" rmdir /s /q "dist\GermanAnkiHelperBridge"
if exist "build\GermanAnkiHelperBridge" rmdir /s /q "build\GermanAnkiHelperBridge"

:: Build
echo.
echo Running PyInstaller...
python -m PyInstaller bridge_dist.spec --noconfirm

if errorlevel 1 (
    echo.
    echo BUILD FAILED. See output above.
    pause
    exit /b 1
)

echo.
echo ============================================================
echo  Build complete!
echo  Output: dist\GermanAnkiHelperBridge\GermanAnkiHelperBridge.exe
echo ============================================================
echo.
echo Zip the dist\GermanAnkiHelperBridge\ folder and send to the recipient.
echo.
pause
