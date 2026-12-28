# Lists display driver resets of the last N minutes, so a run that was hit by one is never mistaken for a clean result. usage: tdr.ps1 [minutes]
param([int]$Min = 5)
$e = @(Get-WinEvent -FilterHashtable @{LogName='System';ProviderName='nvlddmkm';StartTime=(Get-Date).AddMinutes(-$Min)} -ErrorAction SilentlyContinue)
"driver resets in the last $Min min: $($e.Count)"
$e | select -first 6 | % { '  ' + $_.TimeCreated.ToString('HH:mm:ss') + ' ' + $_.Properties[1].Value }
