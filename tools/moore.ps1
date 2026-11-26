# Sync this repository to a Moore Threads node and run one command there.
#
#   powershell -NoProfile -ExecutionPolicy Bypass -File tools/moore.ps1 "python -m pytest -q"
#   powershell -NoProfile -ExecutionPolicy Bypass -File tools/moore.ps1 -Node mt-node "python -m rrl ..."
#
# The repo is copied to /data/rrl/roboreallife/repo (replaced on every call) and the
# command runs there with the project environment sourced (env.sh: venv + caches, render-env.sh:
# graphics libs in our own sysroot). Nothing is installed system-wide.
# Needs: cluster VPN connected; ~/.ssh/askpass/{pssh.ps1,askpass.cmd,default.pw}.
param(
    [Parameter(Mandatory, Position = 0)][string]$Command,
    [string]$Node = 'mt-node',
    # Python environment under $RRL_ROOT: env312 = Python 3.12 + MuJoCo 4 (Filament renderer);
    # env = Python 3.10 + MuJoCo 3.17 (kept for comparison).
    [ValidateSet('env312', 'env')][string]$Venv = 'env312',
    # Separate review/build jobs can keep their own checkout and generated files.
    [ValidatePattern('^repo(?:-[a-zA-Z0-9_-]+)?$')][string]$Workspace = 'repo',
    # Repo-relative paths generated on the node (assets, scenes, manifests, review images) to copy
    # back into the local checkout after the command succeeds; the next sync would otherwise drop them.
    [string[]]$Pull = @()
)
$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
$remoteRoot = '/data/rrl/roboreallife'
New-Item -ItemType Directory -Force (Join-Path $repo 'out') | Out-Null  # inside the workspace, so sandboxed agents can write it
$archive = Join-Path $repo ("out\rrl-sync-{0}.tgz" -f [guid]::NewGuid())

Push-Location $repo
try {
    # The synced copy has no .git; stamp the code revision so run manifests can name it.
    $head = (& git rev-parse --short HEAD 2>$null)
    $dirty = (& git status --porcelain 2>$null)
    $stamp = if ($head) { $head + $(if ($dirty) { '+dirty' } else { '' }) } else { 'unknown' }
    # Windows' own bsdtar: Git's msys tar crashes inside sandboxed agents (no shared-memory mapping).
    # Only source paths are shipped (caches and venvs may be unreadable inside a sandbox).
    $include = @('rrl', 'tests', 'tasks', 'docs', 'tools', 'assets', 'scenes', 'candidate_kit', 'README.md', 'SPEC.md',
                 'pyproject.toml', 'requirements.txt') | Where-Object { Test-Path $_ }
    # Several agents share this checkout and keep writing into it: a directory created and removed
    # while tar walks the tree fails the pack ("Couldn't visit directory"), retried or not. Snapshot the
    # source paths with robocopy first (it skips files that vanish mid-copy), then pack the snapshot.
    $snap = Join-Path $env:TEMP ("rrl-sync-{0}" -f [guid]::NewGuid())
    New-Item -ItemType Directory -Force $snap | Out-Null
    # The revision stamp goes into this call's own snapshot only: a shared REVISION file in the checkout
    # was deleted by one concurrent call while another was copying it.
    [IO.File]::WriteAllText((Join-Path $snap 'REVISION'), "$stamp`n")
    $include += 'REVISION'
    $saved = $ErrorActionPreference; $ErrorActionPreference = 'Continue'
    try {
        foreach ($p in $include) {
            if ($p -eq 'REVISION') { continue }
            if (Test-Path $p -PathType Container) {
                & robocopy.exe $p (Join-Path $snap $p) /E /XD __pycache__ .pytest_cache /R:1 /W:1 /NFL /NDL /NJH /NJS /NP | Out-Null
                if ($LASTEXITCODE -ge 8) { throw "robocopy $p failed ($LASTEXITCODE)" }
            } else {
                Copy-Item $p (Join-Path $snap $p)
            }
        }
        & "$env:SystemRoot\System32\tar.exe" -czf $archive -C $snap @include 2>&1 | Out-Null
        if ($LASTEXITCODE) { throw "tar failed ($LASTEXITCODE)" }
    } finally {
        $ErrorActionPreference = $saved
        Remove-Item $snap -Recurse -Force -ErrorAction SilentlyContinue
    }
} finally {
    Pop-Location
}

$env:MT_PW_NAME = 'default'
$env:SSH_ASKPASS = Join-Path $env:USERPROFILE '.ssh\askpass\askpass.cmd'
$env:SSH_ASKPASS_REQUIRE = 'force'
# Windows OpenSSH, not Git's msys ssh/scp (those crash inside sandboxed agents).
$scp = "$env:SystemRoot\System32\OpenSSH\scp.exe"; $ssh = "$env:SystemRoot\System32\OpenSSH\ssh.exe"
$sshOpts = @('-o', 'PubkeyAuthentication=no', '-o', 'PreferredAuthentications=password,keyboard-interactive',
             '-o', 'NumberOfPasswordPrompts=1')
try {
    & $scp @sshOpts -q $archive "${Node}:$remoteRoot/$Workspace-sync.tgz"
    if ($LASTEXITCODE) { throw "scp failed ($LASTEXITCODE): is the cluster VPN connected?" }
} finally { Remove-Item $archive -ErrorAction SilentlyContinue }

$script = @"
set -e
R=$remoteRoot
# -m / no-timestamp: files pulled back earlier can carry mtimes ahead of this node's clock; GNU tar's
# warning on stderr made this script abort mid-extract (2026-11-25).
rm -rf `$R/$Workspace && mkdir -p `$R/$Workspace && tar -xzmf `$R/$Workspace-sync.tgz --warning=no-timestamp -C `$R/$Workspace && rm -f `$R/$Workspace-sync.tgz
source `$R/env.sh
source `$R/render-env.sh
export PATH=`$R/$Venv/bin:`$PATH VIRTUAL_ENV=`$R/$Venv
export MUJOCO_GL=`${MUJOCO_GL:-osmesa} PYOPENGL_PLATFORM=`${PYOPENGL_PLATFORM:-osmesa}
# Filament renders through lavapipe (CPU Vulkan); the Moore Vulkan driver cannot compile its shaders.
export VK_ICD_FILENAMES=`${VK_ICD_FILENAMES:-`$R/sysroot/lvp_icd_rrl.json}
cd `$R/$Workspace
$Command
"@
$b64 = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($script.Replace("`r`n", "`n")))
& $ssh @sshOpts $Node "echo $b64 | base64 -d | bash"
$status = $LASTEXITCODE
if ($status -eq 0 -and $Pull.Count) {
    foreach ($p in $Pull) { if ($p -notmatch '^[A-Za-z0-9_./-]+$' -or $p -match '\.\.') { throw "bad pull path: $p" } }
    $remoteTar = "$remoteRoot/$Workspace-pull.tgz"
    & $ssh @sshOpts $Node "cd $remoteRoot/$Workspace && tar -czf $remoteTar $($Pull -join ' ')"
    if ($LASTEXITCODE) { throw "remote tar of pull paths failed ($LASTEXITCODE)" }
    $local = Join-Path $repo ("out\rrl-pull-{0}.tgz" -f [guid]::NewGuid())
    try {
        & $scp @sshOpts -q "${Node}:$remoteTar" $local
        if ($LASTEXITCODE) { throw "scp back failed ($LASTEXITCODE)" }
        # -m: give pulled files this machine's time, not the node's (its clock runs ahead of ours).
        & "$env:SystemRoot\System32\tar.exe" -xzmf $local -C $repo
        if ($LASTEXITCODE) { throw "local extract failed ($LASTEXITCODE)" }
        Write-Host "pulled: $($Pull -join ', ')"
    } finally { Remove-Item $local -ErrorAction SilentlyContinue }
}
exit $status
