@echo off
rem Starts Scholar Ledger: backend (port 8765) and website (port 5174), then opens the browser.
cd /d "%~dp0"

if not exist "frontend\node_modules" (
  echo First run: installing the website parts. This takes a minute.
  pushd frontend
  call npm install
  popd
)
python -c "import fastapi, sqlalchemy, jwt, bcrypt, reportlab" 2>nul || (
  echo First run: installing the server parts.
  python -m pip install -r backend\requirements.txt
)

if exist trust.local.bat call trust.local.bat
start "Scholar Ledger server" /d "%~dp0backend" cmd /k python -m uvicorn app.main:app --port 8765
start "Scholar Ledger website" /d "%~dp0frontend" cmd /k npm run dev

echo Waiting for the website to start...
timeout /t 6 /nobreak >nul
start "" http://localhost:5174
echo.
echo Scholar Ledger is open at http://localhost:5174
echo To stop it, close the two black windows named "Scholar Ledger server" and "Scholar Ledger website".
