param([string]$At = '09:00', [switch]$Remove)
$ErrorActionPreference = 'Stop'
$name = 'JobPilot AI - Daily Import'
if ($Remove) {
    Unregister-ScheduledTask -TaskName $name -Confirm
    return
}
$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python)) {
    throw 'Run Start-JobPilot.cmd first.'
}
if (Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue) {
    throw 'A task already exists. To change the time, remove it with -Remove and then register again.'
}
$time = [DateTime]::ParseExact($At,'HH:mm',[System.Globalization.CultureInfo]::InvariantCulture)
$action = New-ScheduledTaskAction -Execute $python -WorkingDirectory $PSScriptRoot -Argument '-m jobpilot daily'
$trigger = New-ScheduledTaskTrigger -Daily -At $time
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 20)
$identity = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
$principal = New-ScheduledTaskPrincipal -UserId $identity -LogonType Interactive -RunLevel Limited
Register-ScheduledTask -TaskName $name -Action $action -Trigger $trigger -Principal $principal -Settings $settings -Description 'Run configured sources, reminders, ranking and preparation. No automatic submission or email sending.'
