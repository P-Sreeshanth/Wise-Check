@echo off
echo Checking setup...
echo.

echo [1/4] Checking Python...
python --version
if %ERRORLEVEL% NEQ 0 (
    echo ERROR: Python not found!
    exit /b 1
)

echo [2/4] Checking Node.js...
node --version
if %ERRORLEVEL% NEQ 0 (
    echo ERROR: Node.js not found!
    exit /b 1
)

echo [3/4] Checking .env file...
if not exist .env (
    echo WARNING: .env file not found. Please copy .env.example to .env
    echo          and add your GROQ_API_KEY
) else (
    echo .env file exists
)

echo [4/4] Checking dependencies...
if not exist frontend\node_modules (
    echo Frontend dependencies not installed. Run: cd frontend ^&^& npm install
) else (
    echo Frontend dependencies OK
)

echo.
echo Setup check complete!
echo.
echo To start:
echo   Option 1: Run start.bat
echo   Option 2: Manually run both services
echo.
pause
