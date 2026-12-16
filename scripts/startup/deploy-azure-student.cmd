@echo off
REM Quick-start deployment script for ActionLoop AI on Azure for Students
REM Usage: scripts\startup\deploy-azure-student.cmd

setlocal enabledelayedexpansion
cd /d "%~dp0..\.."

echo.
echo ================================================================
echo   ActionLoop AI - Azure for Students Quick-Start Deploy
echo ================================================================
echo.

REM Check prerequisites
echo [1/5] Checking prerequisites...
for %%X in (az.cmd docker.exe python.exe npm.cmd git.exe) do (
    where %%X >nul 2>nul
    if errorlevel 1 (
        echo Error: %%X not found. Please install it and try again.
        exit /b 1
    )
)
echo OK: All prerequisites installed
echo.

REM Azure login
echo [2/5] Azure login...
az account show >nul 2>nul
if errorlevel 1 (
    echo Opening browser for Azure sign-in...
    call az login --allow-no-subscriptions
)
for /f "tokens=*" %%A in ('az account show --query id -o tsv') do set "SUBSCRIPTION_ID=%%A"
for /f "tokens=*" %%A in ('az account show --query name -o tsv') do set "SUBSCRIPTION_NAME=%%A"
echo OK: Signed in to %SUBSCRIPTION_NAME% (%SUBSCRIPTION_ID%)
echo.

REM Configuration
echo [3/5] Deployment configuration...
set "RG_NAME=rg-actionloop-staging"
set "REGION=canadacentral"
set /p RG_NAME="Resource group name (default: !RG_NAME!): "
set /p REGION="Azure region (default: !REGION!): "
echo OK: Deploying to !RG_NAME! in !REGION!
echo.

REM Run deployment
echo [4/5] Running deployment (this takes 10-15 minutes)...
python scripts/deploy_azure.py deploy ^
    --subscription "%SUBSCRIPTION_ID%" ^
    --resource-group "!RG_NAME!" ^
    --location "!REGION!"
if errorlevel 1 (
    echo Error: Deployment failed.
    exit /b 1
)
echo OK: Deployment complete
echo.

REM Show credentials
echo [5/5] Retrieving demo credentials...
echo Demo account passwords:
python scripts/deploy_azure.py credentials --resource-group "!RG_NAME!"
echo.

echo ================================================================
echo                  Deployment Successful! 
echo ================================================================
echo.
echo Next steps:
echo 1. Get your app URL:
echo    python scripts/deploy_azure.py status --resource-group !RG_NAME!
echo.
echo 2. Open in browser and sign in with admin@actionloop.local
echo.
echo 3. View logs:
echo    python scripts/deploy_azure.py logs --resource-group !RG_NAME! --app actionloop-api
echo.
echo 4. Clean up when done:
echo    az group delete --name !RG_NAME! --yes
echo.
pause
