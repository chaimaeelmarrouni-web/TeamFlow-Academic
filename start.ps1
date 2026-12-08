$ErrorActionPreference = 'Stop'
$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$PreviousEnvironment = @{}
$ChangedEnvironment = @()
$ChildProcesses = @()

Push-Location $ProjectRoot
try {
    if (-not (Test-Path -LiteralPath '.env' -PathType Leaf)) {
        if (-not (Test-Path -LiteralPath '.env.example' -PathType Leaf)) {
            throw 'Le modèle .env.example est introuvable.'
        }
        Copy-Item -LiteralPath '.env.example' -Destination '.env'
        Write-Host 'Fichier .env local créé depuis .env.example.'
    }

    $allowedNames = @('API_HOST', 'API_PORT', 'FRONTEND_PORT', 'REDIS_URL', 'COOKIE_SECURE', 'DATABASE_PATH')
    $configuration = @{}
    foreach ($line in Get-Content -LiteralPath '.env') {
        $line = $line.Trim().TrimStart([char]0xFEFF)
        if (-not $line -or $line.StartsWith('#')) { continue }
        $separator = $line.IndexOf('=')
        if ($separator -lt 1) { continue }
        $name = $line.Substring(0, $separator).Trim()
        if ($allowedNames -notcontains $name) { continue }
        $value = $line.Substring($separator + 1).Trim()
        if (($value.StartsWith('"') -and $value.EndsWith('"')) -or ($value.StartsWith("'") -and $value.EndsWith("'"))) {
            $value = $value.Substring(1, $value.Length - 2)
        }
        $configuration[$name] = $value
    }

    if (-not $configuration.ContainsKey('API_HOST')) { $configuration.API_HOST = '127.0.0.1' }
    if (-not $configuration.ContainsKey('API_PORT')) { $configuration.API_PORT = '8010' }
    if (-not $configuration.ContainsKey('FRONTEND_PORT')) { $configuration.FRONTEND_PORT = '3010' }
    if (-not $configuration.ContainsKey('REDIS_URL')) { $configuration.REDIS_URL = 'redis://127.0.0.1:6380/0' }

    if ($configuration.API_HOST -ne '127.0.0.1' -or $configuration.API_PORT -ne '8010' -or $configuration.FRONTEND_PORT -ne '3010') {
        throw 'Configuration refusée : FastAPI doit utiliser 127.0.0.1:8010 et le frontend le port 3010.'
    }

    if (-not (Get-Command 'Get-NetTCPConnection' -ErrorAction SilentlyContinue)) {
        throw 'Le cmdlet Get-NetTCPConnection est requis pour vérifier les ports.'
    }
    foreach ($port in @(8010, 3010)) {
        try {
            $listeners = @(Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction Stop)
        } catch {
            throw "Impossible de vérifier le port $port : $($_.Exception.Message)"
        }
        if ($listeners.Count -gt 0) {
            throw "Le port $port est déjà utilisé. Aucun processus existant n'a été arrêté."
        }
    }

    $pythonCommand = Get-Command 'py.exe' -ErrorAction SilentlyContinue
    if ($pythonCommand) {
        $pythonExecutable = $pythonCommand.Source
        $pythonArguments = @('-3')
    } else {
        $pythonCommand = Get-Command 'python.exe' -ErrorAction SilentlyContinue
        if (-not $pythonCommand) { throw 'Python 3 est requis. Installez Python 3.10+ et ajoutez-le au PATH.' }
        $pythonExecutable = $pythonCommand.Source
        $pythonArguments = @()
    }

    $pythonVersionOutput = & $pythonExecutable @pythonArguments --version 2>&1
    if ($LASTEXITCODE -ne 0) { throw 'Impossible de lancer Python.' }
    $versionMatch = [regex]::Match(($pythonVersionOutput -join ' '), 'Python\s+(\d+)\.(\d+)')
    if (-not $versionMatch.Success -or [version]::new([int]$versionMatch.Groups[1].Value, [int]$versionMatch.Groups[2].Value) -lt [version]'3.10') {
        throw 'Python 3.10 ou plus récent est requis.'
    }

    foreach ($name in $configuration.Keys) {
        $PreviousEnvironment[$name] = [Environment]::GetEnvironmentVariable($name, 'Process')
        $ChangedEnvironment += $name
        [Environment]::SetEnvironmentVariable($name, [string]$configuration[$name], 'Process')
    }

    $venvPython = Join-Path $ProjectRoot '.venv\Scripts\python.exe'
    if (-not (Test-Path -LiteralPath $venvPython -PathType Leaf)) {
        & $pythonExecutable @pythonArguments -m venv '.venv'
        if ($LASTEXITCODE -ne 0) { throw 'La création de l’environnement virtuel a échoué.' }
    }

    & $venvPython -m pip install -r 'requirements.txt'
    if ($LASTEXITCODE -ne 0) { throw 'L’installation des dépendances depuis requirements.txt a échoué.' }

    $frontendArguments = @('-m', 'http.server', '3010', '--bind', '127.0.0.1', '--directory', 'frontend')
    $frontendProcess = Start-Process -FilePath $venvPython -ArgumentList $frontendArguments -WorkingDirectory $ProjectRoot -NoNewWindow -PassThru
    $ChildProcesses += $frontendProcess
    Start-Sleep -Milliseconds 300
    $frontendProcess.Refresh()
    if ($frontendProcess.HasExited) { throw 'Le frontend n’a pas démarré sur le port 3010.' }

    $apiArguments = @('-m', 'uvicorn', 'backend.main:app', '--host', '127.0.0.1', '--port', '8010')
    $apiProcess = Start-Process -FilePath $venvPython -ArgumentList $apiArguments -WorkingDirectory $ProjectRoot -NoNewWindow -PassThru
    $ChildProcesses += $apiProcess

    Write-Host 'Frontend : http://127.0.0.1:3010'
    Write-Host 'FastAPI : http://127.0.0.1:8010'
    Write-Host 'Swagger : http://127.0.0.1:8010/docs'
    Write-Host "Redis : $($configuration.REDIS_URL) (facultatif)"
    Write-Host 'Arrêt avec Ctrl+C ; seuls les processus démarrés par ce script seront arrêtés.'

    while ($true) {
        foreach ($process in $ChildProcesses) {
            $process.Refresh()
            if ($process.HasExited) { throw "Un processus de l’application s’est arrêté (PID $($process.Id))." }
        }
        Start-Sleep -Seconds 1
    }
} finally {
    foreach ($process in $ChildProcesses) {
        try {
            $process.Refresh()
            if (-not $process.HasExited) { Stop-Process -Id $process.Id -ErrorAction SilentlyContinue }
        } catch { }
    }
    foreach ($name in $ChangedEnvironment) {
        [Environment]::SetEnvironmentVariable($name, $PreviousEnvironment[$name], 'Process')
    }
    Pop-Location
}
