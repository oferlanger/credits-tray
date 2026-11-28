# Credits Tray installer (Windows 10/11). Run from this folder:
#   powershell -ExecutionPolicy Bypass -File .\install.ps1
# It installs two small Python packages for your user, adds Credits Tray to Startup, and starts it.
# No account, key or password is asked here: you add your tools in the window that opens.
$ErrorActionPreference = 'Stop'
$here = Split-Path -Parent $MyInvocation.MyCommand.Path

function Find-Python {
    foreach ($cmd in @('py -3', 'python')) {
        try {
            $exe = & ([scriptblock]::Create("$cmd -c `"import sys; print(sys.executable) if sys.version_info >= (3, 10) else exit(1)`"")) 2>$null
            if ($LASTEXITCODE -eq 0 -and $exe) { return $exe.Trim() }
        } catch {}
    }
    return $null
}

$python = Find-Python
if (-not $python) {
    Write-Host 'Python 3.10 or newer is needed. Install it from https://www.python.org/downloads/ (tick "Add to PATH"), then run this again.' -ForegroundColor Yellow
    exit 1
}
$pythonw = Join-Path (Split-Path $python) 'pythonw.exe'
Write-Host "Python: $python"

& $python -m pip install --user --quiet --disable-pip-version-check -r (Join-Path $here 'requirements.txt')
if ($LASTEXITCODE -ne 0) { throw 'Installing the Python packages failed.' }

$startup = [Environment]::GetFolderPath('Startup')
$lnk = Join-Path $startup 'Credits Tray.lnk'
$shell = New-Object -ComObject WScript.Shell
$s = $shell.CreateShortcut($lnk)
$s.TargetPath = $pythonw
$s.Arguments = '"' + (Join-Path $here 'run.pyw') + '"'
$s.WorkingDirectory = $here
$s.Description = 'Credits Tray: paid-service balances on the taskbar'
$s.Save()
Write-Host "Added to Startup: $lnk"

Start-Process -FilePath $pythonw -ArgumentList ('"' + (Join-Path $here 'run.pyw') + '"') -WorkingDirectory $here
Write-Host ''
Write-Host 'Credits Tray is running. The "Your tools" window opens on the first start: type the tools you pay for.' -ForegroundColor Green
Write-Host 'Services read in the browser (like HeyGen) also need the Chrome extension, once:'
Write-Host "  chrome://extensions > Developer mode > Load unpacked > $(Join-Path $here 'chrome-extension')"
