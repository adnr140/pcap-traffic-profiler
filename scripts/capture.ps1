<#
Captures automatiques pour le projet Network (5 scenarios x 3 repetitions, 60 s chacune).

Utilisation (PowerShell) :
    powershell -ExecutionPolicy Bypass -File .\capture.ps1 -Initials AR

Ce que fait le script, pour chaque capture :
  1. ferme les applis qui parasitent la mesure (WhatsApp, Discord, Steam, OneDrive...) ;
  2. lance tshark (fourni avec Wireshark) sur l'interface Wi-Fi pendant 60 s ;
  3. pendant ce temps, lance l'activite du scenario (sites web, video, telechargement) ;
  4. enregistre le fichier sous <scenario>_<n>_<initiales>.pcapng dans le dossier de sortie.
Une capture deja presente est sautee : on peut relancer le script apres une interruption.
  Seuls les 128 premiers octets de chaque paquet sont gardes (en-tetes uniquement) : les fichiers
  restent petits et ne contiennent pas le contenu du trafic. La taille reelle est conservee.
#>
param(
    [string]$Initials = "AR",
    [string]$OutDir = "C:\captures",
    [string[]]$Scenarios = @("repos", "web", "streaming", "download", "visio"),
    [int]$Repetitions = 3,
    [int]$Duration = 60,
    [string]$VideoUrl = "",
    [string]$Interface = "Wi-Fi"
)

$ErrorActionPreference = "Continue"

# Applis a fermer avant chaque capture (rien de vital pour Windows).
$NoisyApps = "chrome", "msedge", "WhatsApp", "WhatsApp.Root", "Fathom", "NVIDIA Overlay",
             "iCloudHome", "iCloudServices", "iCloudDrive", "PhoneExperienceHost",
             "MicrosoftStartFeedProvider", "Discord", "Spotify", "Steam", "steamwebhelper",
             "OneDrive", "ms-teams", "Teams"
$WebSites = "https://www.wikipedia.org", "https://www.lemonde.fr", "https://github.com",
            "https://www.amazon.fr", "https://www.reddit.com"

function Find-Tshark {
    $cmd = Get-Command tshark -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    $path = "C:\Program Files\Wireshark\tshark.exe"
    if (Test-Path $path) { return $path }
    throw "tshark introuvable : installe Wireshark (avec Npcap)."
}

function Find-InterfaceNumber($tshark, $name) {
    $list = & $tshark -D 2>$null
    $line = $list | Where-Object { $_ -match "\($([regex]::Escape($name))\)" } | Select-Object -First 1
    if ($line) { return ($line -split "\.")[0].Trim() }
    Write-Host "Interface '$name' introuvable. Interfaces disponibles :" -ForegroundColor Yellow
    $list | ForEach-Object { Write-Host "  $_" }
    return (Read-Host "Numero de l'interface a utiliser")
}

function Stop-NoisyApps($keep) {
    Get-Process -Name $NoisyApps -ErrorAction SilentlyContinue |
        Where-Object { $keep -notcontains $_.Name } |
        Stop-Process -Force -ErrorAction SilentlyContinue
    Start-Sleep -Seconds 3
}

function Get-UbuntuIsoUrl {
    $base = "https://releases.ubuntu.com/noble/"
    $page = (Invoke-WebRequest -Uri $base -UseBasicParsing).Content
    $iso = [regex]::Matches($page, "ubuntu-[0-9.]+-desktop-amd64\.iso") |
        ForEach-Object { $_.Value } | Sort-Object -Unique | Select-Object -Last 1
    if (-not $iso) { throw "ISO Ubuntu introuvable sur $base" }
    return $base + $iso
}

function Start-Activity($scenario) {
    switch ($scenario) {
        "web" {
            # Un site toutes les 10 s, dans une fenetre privee (cache vide a chaque repetition).
            return Start-Job -ArgumentList (, $WebSites) -ScriptBlock {
                param($sites)
                foreach ($site in $sites) {
                    Start-Process "chrome" -ArgumentList "--incognito", $site
                    Start-Sleep -Seconds 10
                }
            }
        }
        "streaming" {
            Start-Process "chrome" -ArgumentList "--incognito", "--new-window", $script:VideoUrl
            Write-Host "  -> Mets la video en plein ecran et regle la qualite sur 1080p tout de suite." -ForegroundColor Cyan
        }
        "download" {
            # Telechargement de l'ISO Ubuntu, coupe automatiquement a la fin de la capture.
            $url = $script:IsoUrl
            return Start-Job -ArgumentList $url, $script:Duration -ScriptBlock {
                param($u, $d)
                & curl.exe -s -L -o NUL --max-time $d $u
            }
        }
    }
    return $null
}

# ---------------------------------------------------------------- preparation
$tshark = Find-Tshark
$ifaceNumber = Find-InterfaceNumber $tshark $Interface
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null

if ($Scenarios -contains "streaming" -and -not $VideoUrl) {
    $VideoUrl = Read-Host "Lien de la video YouTube (la meme pour tout le groupe)"
}
if ($Scenarios -contains "download") {
    $IsoUrl = Get-UbuntuIsoUrl
    Write-Host "ISO utilisee pour 'download' : $IsoUrl"
}

Write-Host ""
Write-Host "Dossier des captures : $OutDir   |   Interface : $Interface (n. $ifaceNumber)"
Write-Host "Pense a mettre Windows Update en pause et a ne pas toucher au PC pendant les captures 'repos'."
Write-Host ""

# ---------------------------------------------------------------- captures
foreach ($scenario in $Scenarios) {
    for ($n = 1; $n -le $Repetitions; $n++) {
        $file = Join-Path $OutDir ("{0}_{1}_{2}.pcapng" -f $scenario, $n, $Initials)
        if (Test-Path $file) { Write-Host "Deja fait : $file" -ForegroundColor DarkGray; continue }

        $keep = @()
        if ($scenario -eq "visio") { $keep = "Discord", "ms-teams", "Teams", "chrome", "msedge" }   # the call may run in a browser
        Stop-NoisyApps $keep

        Write-Host "=== $scenario $n/$Repetitions ===" -ForegroundColor Green
        switch ($scenario) {
            "repos"  { Write-Host "  Ne touche a rien pendant $Duration s." }
            "visio"  { Write-Host "  Lance l'appel (Discord, Teams ou meet.jit.si) camera allumee AVANT d'appuyer sur Entree, et garde-le pendant $Duration s." }
            default  { Write-Host "  Le script lance l'activite tout seul." }
        }
        Read-Host "  Appuie sur Entree pour demarrer la capture" | Out-Null

        $capture = Start-Process -FilePath $tshark -NoNewWindow -PassThru `
            -ArgumentList "-i", $ifaceNumber, "-s", "128", "-a", "duration:$Duration", "-q", "-w", "`"$file`""
        Start-Sleep -Seconds 1
        $job = Start-Activity $scenario

        for ($s = $Duration; $s -gt 0; $s--) {
            Write-Progress -Activity "Capture $scenario $n" -Status "$s s restantes" -PercentComplete (100 * ($Duration - $s) / $Duration)
            Start-Sleep -Seconds 1
        }
        Write-Progress -Activity "Capture $scenario $n" -Completed
        $capture.WaitForExit()
        if ($job) { Stop-Job $job -ErrorAction SilentlyContinue; Remove-Job $job -Force -ErrorAction SilentlyContinue }
        Get-Process curl -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
        if ($scenario -ne "visio") { Stop-NoisyApps @() }

        if (Test-Path $file) {
            $size = [math]::Round((Get-Item $file).Length / 1MB, 1)
            Write-Host "  OK : $file ($size Mo)" -ForegroundColor Green
        } else {
            Write-Host "  ERREUR : la capture n'a pas ete creee." -ForegroundColor Red
        }
    }
}

Write-Host ""
Write-Host "Termine. Les captures sont dans $OutDir" -ForegroundColor Green
Invoke-Item $OutDir
