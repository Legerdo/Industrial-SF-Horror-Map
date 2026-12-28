# Which programs use the GPU right now (read only). usage: gpuload.ps1 [samples]
param([int]$N = 4)
$t = @{}; for ($i = 0; $i -lt $N; $i++) { (Get-Counter '\GPU Engine(*)\Utilization Percentage' -ErrorAction SilentlyContinue).CounterSamples | where { $_.CookedValue -gt .5 } | % { if ($_.InstanceName -match 'pid_(\d+)_') { $t[$matches[1]] += $_.CookedValue / $N } } }
$m = @{}; (Get-Counter '\GPU Process Memory(*)\Dedicated Usage' -ErrorAction SilentlyContinue).CounterSamples | % { if ($_.InstanceName -match 'pid_(\d+)_') { $m[$matches[1]] += $_.CookedValue / 1MB } }
$ids = @($t.Keys) + @($m.Keys | where { $m[$_] -gt 250 }) | select -Unique
$ids | % { $p = Get-Process -Id $_ -ErrorAction SilentlyContinue; [pscustomobject]@{ Id = $_; Name = $p.Name; GPU = [math]::Round([double]$t[$_], 1); MB = [int]$m[$_]; Started = $p.StartTime } } | sort GPU -desc | ft -auto
