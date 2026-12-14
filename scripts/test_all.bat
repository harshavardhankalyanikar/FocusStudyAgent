@echo off
setlocal enabledelayedexpansion

echo ======================================================================
echo FocusStudyAgent - Complete Multi-Layer Test Suite Runner
echo ======================================================================

set REPO_ROOT=%~dp0..
set PYTHON_VENV=%REPO_ROOT%\python_backend\.venv\Scripts\python.exe
set PYTEST_EXE=%REPO_ROOT%\python_backend\.venv\Scripts\pytest.exe
set NPM_CMD=C:\Users\ADMIN\AppData\Local\Microsoft\WinGet\Packages\OpenJS.NodeJS.LTS_Microsoft.Winget.Source_8wekyb3d8bbwe\node-v24.20.0-win-x64\npm.cmd

rem Check Python virtual environment
if not exist "%PYTHON_VENV%" (
    echo [ERROR] Python venv not found at %PYTHON_VENV%
    exit /b 1
)

rem Check npm
if not exist "%NPM_CMD%" (
    where npm.cmd >nul 2>&1
    if errorlevel 1 (
        set NPM_CMD=npm
    ) else (
        set NPM_CMD=npm.cmd
    )
)

set TOTAL_FAILED=0

echo.
echo [Suite 1/8] Running Phase 1 Monorepo Structure and Prerequisite Checks...
"%PYTHON_VENV%" "%REPO_ROOT%\scripts\verify_phase1.py"
if errorlevel 1 (
    echo [FAIL] Phase 1 checks failed!
    set /a TOTAL_FAILED+=1
) else (
    echo [PASS] Phase 1 checks passed.
)

echo.
echo [Suite 2/8] Running Phase 2 Frontend Syntax and Structure Checks...
"%PYTHON_VENV%" "%REPO_ROOT%\scripts\test_phase2_frontend.py"
if errorlevel 1 (
    echo [FAIL] Phase 2 frontend checks failed!
    set /a TOTAL_FAILED+=1
) else (
    echo [PASS] Phase 2 frontend checks passed.
)

echo.
echo [Suite 3/8] Running Phase 3 Node.js Express Gateway Automated Tests...
call "%NPM_CMD%" --prefix "%REPO_ROOT%\node_server" test
if errorlevel 1 (
    echo [FAIL] Phase 3 Node.js gateway tests failed!
    set /a TOTAL_FAILED+=1
) else (
    echo [PASS] Phase 3 Node.js gateway tests passed.
)

echo.
echo [Suite 4/8] Running Phase 8 Android Skeleton and Permissions Checks...
"%PYTHON_VENV%" "%REPO_ROOT%\scripts\test_phase8_android.py"
if errorlevel 1 (
    echo [FAIL] Phase 8 Android checks failed!
    set /a TOTAL_FAILED+=1
) else (
    echo [PASS] Phase 8 Android checks passed.
)

echo.
echo [Suite 5/8] Running Phase 9 Android Interruption and Redirection Checks...
"%PYTHON_VENV%" "%REPO_ROOT%\scripts\test_phase9_interruption.py"
if errorlevel 1 (
    echo [FAIL] Phase 9 Interruption checks failed!
    set /a TOTAL_FAILED+=1
) else (
    echo [PASS] Phase 9 Interruption checks passed.
)

echo.
echo [Suite 6/8] Running Phases 4, 5, 6, 7, 10, 12, 14 Python Backend Pytest Suite...
pushd "%REPO_ROOT%\python_backend"
"%PYTEST_EXE%"
if errorlevel 1 (
    echo [FAIL] Python backend pytest suite failed!
    set /a TOTAL_FAILED+=1
) else (
    echo [PASS] Python backend pytest suite passed.
)
popd

echo.
echo [Suite 7/8] Running Phase 11 Full End-to-End System Integration Suite...
"%PYTHON_VENV%" "%REPO_ROOT%\scripts\test_phase11_e2e_integration.py"
if errorlevel 1 (
    echo [FAIL] Phase 11 E2E Integration failed!
    set /a TOTAL_FAILED+=1
) else (
    echo [PASS] Phase 11 E2E Integration passed.
)

echo.
echo [Suite 8/8] Running Playwright Full-Stack Browser E2E and Looker BI Suite...
if exist "%REPO_ROOT%\e2e_playwright\node_modules\.bin\playwright.cmd" (
    call "%NPM_CMD%" --prefix "%REPO_ROOT%\e2e_playwright" test
    if errorlevel 1 (
        echo [FAIL] Playwright E2E Browser Suite failed!
        set /a TOTAL_FAILED+=1
    ) else (
        echo [PASS] Playwright E2E Browser Suite passed.
    )
) else (
    echo [FAIL] Playwright dependencies missing in e2e_playwright!
    set /a TOTAL_FAILED+=1
)

echo.
echo ======================================================================
if %TOTAL_FAILED% equ 0 (
    echo [ALL PASS] All 8 test suites completed successfully with zero failures!
    exit /b 0
) else (
    echo [FAILURE] %TOTAL_FAILED% test suites failed!
    exit /b 1
)
