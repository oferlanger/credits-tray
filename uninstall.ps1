# Removes Credits Tray from Startup and stops it. Add -RemoveData to also delete your tool list and saved keys.
param([switch]$RemoveData)
$lnk = Join-Path ([Environment]::GetFolderPath('Startup')) 'Credits Tray.lnk'
if (Test-Path $lnk) { Remove-Item $lnk }
Get-CimInstance Win32_Process -Filter "Name='pythonw.exe'" |
    Where-Object { $_.CommandLine -like '*run.pyw*' -or $_.CommandLine -like '*credits_tray*' } |
    ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
if ($RemoveData) {
    $dir = Join-Path $env:APPDATA 'CreditsTray'
    if (Test-Path $dir) { Remove-Item $dir -Recurse -Force }
    cmdkey /list | Select-String 'CreditsTray/' | ForEach-Object {
        $target = ($_ -split 'target=')[1].Trim()
        cmdkey /delete:$target | Out-Null
    }
    Write-Host 'Removed the tool list and the saved keys.'
}
Write-Host 'Credits Tray removed from Startup.'
