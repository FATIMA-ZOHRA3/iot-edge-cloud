param(
    [int[]]$Capteurs = @(1, 5, 10, 20),
    [int]$Essais = 3,
    [int]$Duree = 120,
    [int]$CloudWorkers = 1
)

$ErrorActionPreference = "Stop"

function Invoke-CheckedCommand {
    param(
        [string]$Command,
        [string[]]$Arguments
    )

    & $Command @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "Échec de la commande '$Command' (code $LASTEXITCODE)."
    }
}

if ($Essais -lt 1 -or $Duree -lt 1 -or $CloudWorkers -lt 1 -or
    $Capteurs.Count -eq 0 -or ($Capteurs | Where-Object { $_ -lt 1 })) {
    throw "Les capteurs, essais, durée et travailleurs Cloud doivent être supérieurs à zéro."
}

$dureeEstimee = [TimeSpan]::FromSeconds($Capteurs.Count * $Essais * ($Duree + 20))
Write-Host "Durée totale estimée : $($dureeEstimee.ToString('hh\:mm\:ss'))"

try {
    foreach ($n in $Capteurs) {
        for ($i = 1; $i -le $Essais; $i++) {
            Write-Host "Capteurs $n, essai $i/$Essais"
            $env:N_SENSORS = "$n"
            $env:CLOUD_WORKERS = "$CloudWorkers"

            Invoke-CheckedCommand "docker" @("compose", "up", "-d", "--force-recreate", "simulator")
            Invoke-CheckedCommand "docker" @("compose", "up", "-d", "--force-recreate", "cloud")
            Invoke-CheckedCommand "docker" @("compose", "restart", "edge")
            Start-Sleep -Seconds 20

            $fichier = "results/bench_${n}capteurs_essai${i}.csv"
            Invoke-CheckedCommand "python" @(
                "benchmark.py",
                "--duration", "$Duree",
                "--nb-capteurs", "$n",
                "--essai", "$i",
                "--output", $fichier
            )
        }
    }
}
finally {
    $env:N_SENSORS = "1"
    Write-Host "Retour du simulateur à un capteur."
    Invoke-CheckedCommand "docker" @("compose", "up", "-d", "--force-recreate", "simulator")
}
