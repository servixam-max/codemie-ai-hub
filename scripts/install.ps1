# CodeMie AI Hub - Instalador 1-linea para Windows (con verificacion SHA-256)
$ErrorActionPreference = 'Stop'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

$Repo = 'servixam-max/codemie-ai-hub'
$ApiUrl = "https://api.github.com/repos/$Repo/releases/latest"
$Headers = @{ 'User-Agent' = 'CodeMie-AI-Hub-Installer' }

Write-Host "Consultando ultima version oficial en GitHub ($Repo)..." -ForegroundColor Cyan
$Release = Invoke-RestMethod -Uri $ApiUrl -Headers $Headers -UseBasicParsing
$Tag = $Release.tag_name
Write-Host "Version encontrada: $Tag" -ForegroundColor Green

$ExeAsset = $Release.assets | Where-Object { $_.name -like 'Instalador-CodeMie-AI-Hub*.exe' } | Select-Object -First 1
if (-not $ExeAsset) {
    throw "No se encontro el instalador .exe en la release $Tag."
}
$SumAsset = $Release.assets | Where-Object { $_.name -eq 'SHA256SUMS.txt' } | Select-Object -First 1

$TmpDir = Join-Path $env:TEMP 'CodeMieHubInstall'
New-Item -ItemType Directory -Path $TmpDir -Force | Out-Null

$ExePath = Join-Path $TmpDir $ExeAsset.name
Write-Host "Descargando $($ExeAsset.name)..." -ForegroundColor Cyan
Invoke-WebRequest -Uri $ExeAsset.browser_download_url -OutFile $ExePath -Headers $Headers -UseBasicParsing

if ($SumAsset) {
    $SumPath = Join-Path $TmpDir 'SHA256SUMS.txt'
    Invoke-WebRequest -Uri $SumAsset.browser_download_url -OutFile $SumPath -Headers $Headers -UseBasicParsing
    $Expected = $null
    foreach ($Line in (Get-Content -Path $SumPath -Encoding UTF8)) {
        if ($Line -match '^\s*([0-9a-fA-F]{64})\s+\*?(.+?)\s*$') {
            if ($Matches[2].Trim() -eq $ExeAsset.name) {
                $Expected = $Matches[1].ToLower()
                break
            }
        }
    }
    if ($Expected) {
        $Actual = (Get-FileHash -Path $ExePath -Algorithm SHA256).Hash.ToLower()
        if ($Actual -ne $Expected) {
            Remove-Item -Path $ExePath -Force -ErrorAction SilentlyContinue
            throw "Fallo la verificacion SHA-256 para $($ExeAsset.name)! Esperado: $Expected | Obtenido: $Actual"
        }
        Write-Host "[OK] SHA-256 verificado ($Actual)." -ForegroundColor Green
    } else {
        Write-Warning "No se encontro entrada para $($ExeAsset.name) en SHA256SUMS.txt."
    }
} else {
    Write-Warning "La release $Tag no incluye SHA256SUMS.txt; continuando..."
}

Write-Host "Iniciando instalador de CodeMie AI Hub $Tag..." -ForegroundColor Cyan
Start-Process -FilePath $ExePath
