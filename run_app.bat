@echo off
SETLOCAL

REM Check if venv exists
IF NOT EXIST "venv" (
    echo Creating virtual environment...
    python -m venv venv
    echo Virtual environment created.
) ELSE (
    echo Virtual environment already exists.
)

REM Activate virtual environment
echo Activating virtual environment...
call venv\Scripts\activate.bat

REM Check if requirements are installed
python -c "import flask" 2>NUL
if %ERRORLEVEL% NEQ 0 (
    echo Installing requirements...
    pip install -r requirements.txt
) else (
    echo Requirements already installed.
)

REM Run the Flask application in the background
echo Starting Flask application...
start /B python app.py

REM Wait for the server to start
timeout /t 3 /nobreak > NUL

REM Open the browser
echo Opening browser...
start http://localhost:5000

echo Application is running. Press Ctrl+C to stop the server.
pause > NUL 