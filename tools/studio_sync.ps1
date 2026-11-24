# Pull run data from Moore into out/studio/runs for the local studio.
#
#   powershell -File tools/studio_sync.ps1                       # small files of every run (index, manifests,
#                                                                # reports, verdicts, timelines, timing)
#   powershell -File tools/studio_sync.ps1 -Run store_v9 -Episode <episode_id>
#                                                                # one episode: replay.json + images
#
# Read-only on Moore except for writing replay.json next to the episode's trace.
# Needs: cluster VPN connected; ~/.ssh/askpass/{askpass.cmd,default.pw}.
param(
    [string]$Node = 'mt-node',
    [string]$Run,
    [string]$Episode
)
$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
$runs = '/data/rrl/roboreallife/runs'
$local = Join-Path $repo 'out\studio\runs'
New-Item -ItemType Directory -Force $local | Out-Null
foreach ($v in @($Run, $Episode)) { if ($v -and ($v -notmatch '^[A-Za-z0-9_.%-]+$' -or $v -match '\.\.')) { throw "bad name: $v" } }

$env:MT_PW_NAME = 'default'
$env:SSH_ASKPASS = Join-Path $env:USERPROFILE '.ssh\askpass\askpass.cmd'
$env:SSH_ASKPASS_REQUIRE = 'force'
$scp = "$env:SystemRoot\System32\OpenSSH\scp.exe"; $ssh = "$env:SystemRoot\System32\OpenSSH\ssh.exe"
$sshOpts = @('-o', 'PubkeyAuthentication=no', '-o', 'PreferredAuthentications=password,keyboard-interactive',
             '-o', 'NumberOfPasswordPrompts=1')
$tag = [guid]::NewGuid().ToString('N').Substring(0, 8)
$remoteTar = "/data/rrl/roboreallife/studio-$tag.tgz"

if ($Episode) {
    if (-not $Run) { throw '-Episode needs -Run' }
    $exporter = [Convert]::ToBase64String([IO.File]::ReadAllBytes((Join-Path $PSScriptRoot 'studio_export.py')))
    $script = @"
set -e
cd $runs/$Run/traces/$Episode
echo $exporter | base64 -d > /data/rrl/roboreallife/studio_export_$tag.py
/data/rrl/roboreallife/env312/bin/python /data/rrl/roboreallife/studio_export_$tag.py . >/dev/null
rm -f /data/rrl/roboreallife/studio_export_$tag.py
tar -czf $remoteTar replay.json images `$(ls online-verdict.json timeline.json timing.json 2>/dev/null)
"@
    $dest = Join-Path $local "$Run\traces\$Episode"
} else {
    $script = @"
set -e
cd $runs
find . -maxdepth 1 -name index.jsonl > /tmp/rrl-studio-$tag.list
find . -mindepth 2 -maxdepth 2 \( -name manifest.json -o -name report.json -o -name report.md \) >> /tmp/rrl-studio-$tag.list
find . -mindepth 4 -maxdepth 4 -path '*/traces/*' \( -name online-verdict.json -o -name timeline.json -o -name timing.json \) >> /tmp/rrl-studio-$tag.list
tar -czf $remoteTar -T /tmp/rrl-studio-$tag.list
wc -l < /tmp/rrl-studio-$tag.list
rm -f /tmp/rrl-studio-$tag.list
"@
    $dest = $local
}
New-Item -ItemType Directory -Force $dest | Out-Null
$b64 = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($script.Replace("`r`n", "`n")))
& $ssh @sshOpts $Node "echo $b64 | base64 -d | bash"
if ($LASTEXITCODE) { throw "remote step failed ($LASTEXITCODE): see the message above (missing run/episode, or VPN down)" }
$archive = Join-Path $repo "out\studio-$tag.tgz"
try {
    & $scp @sshOpts -q "${Node}:$remoteTar" $archive
    if ($LASTEXITCODE) { throw "scp failed ($LASTEXITCODE)" }
    & $ssh @sshOpts $Node "rm -f $remoteTar" | Out-Null
    & "$env:SystemRoot\System32\tar.exe" -xzf $archive -C $dest
    if ($LASTEXITCODE) { throw "extract failed ($LASTEXITCODE)" }
} finally { Remove-Item $archive -ErrorAction SilentlyContinue }
Write-Host "synced into $dest"
