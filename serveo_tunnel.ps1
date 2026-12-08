# language: PowerShell, file: serveo_tunnel.ps1 - keeps a public HTTPS tunnel to the local Streamlit app alive.
# Usage: powershell -ExecutionPolicy Bypass -File serveo_tunnel.ps1
# Writes the current public URL to tunnel_url.txt after every (re)connect.
# With the SSH key registered at console.serveo.net the requested subdomain
# (smartinv-ai) becomes stable; unregistered, serveo issues a random
# anonymous URL that expires every 10 minutes - the loop reconnects either way.
# ASCII only on purpose: Windows PowerShell 5.1 parses BOM-less files as ANSI,
# and a UTF-8 em-dash's trailing byte becomes a smart quote that kills strings.
param(
    [string]$RemoteForward = "smartinv-ai:80:localhost:8501",
    [string]$UrlLog = "",
    [int]$ReconnectDelaySeconds = 3
)

$base = if ($PSScriptRoot) { $PSScriptRoot } else { (Get-Location).Path }
if (-not $UrlLog) { $UrlLog = Join-Path $base "tunnel_url.txt" }

$sshKey = Join-Path $env:USERPROFILE ".ssh\id_ed25519"
$sshOptions = @(
    "-o", "StrictHostKeyChecking=no",
    "-o", "UserKnownHostsFile=NUL",
    "-o", "ServerAliveInterval=15",
    "-o", "ServerAliveCountMax=3",
    "-o", "ExitOnForwardFailure=yes"
)
if (Test-Path $sshKey) { $sshOptions = @("-i", $sshKey) + $sshOptions }

# Matches the forwarding URL only - excludes console./admin./docs links serveo prints.
$urlPattern = 'https://(?!console\.|admin\.|docs)[a-z0-9-]+(?:\.serveousercontent\.com|\.serveo\.net)'

Write-Host "[$(Get-Date -Format 'HH:mm:ss')] tunnel supervisor up - forward: $RemoteForward"
while ($true) {
    Write-Host "[$(Get-Date -Format 'HH:mm:ss')] connecting..."
    & ssh @sshOptions -R $RemoteForward serveo.net 2>&1 | ForEach-Object {
        $line = "$_"
        if ($line -match $urlPattern) {
            Set-Content -Path $UrlLog -Value $Matches[0] -Encoding ascii
            Write-Host "PUBLIC URL: $($Matches[0])"
        }
        Write-Host $line
    }
    Write-Host "[$(Get-Date -Format 'HH:mm:ss')] tunnel dropped - reconnecting in ${ReconnectDelaySeconds}s..."
    Start-Sleep -Seconds $ReconnectDelaySeconds
}
