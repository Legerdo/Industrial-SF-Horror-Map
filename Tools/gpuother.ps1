# Prints once per second the GPU use (percent, 3D and compute) of all programs except the one with the given id; ends with that program. usage: gpuother.ps1 <pid|0> [seconds]
param([int]$Own = 0, [int]$Sec = 3600)
for ($i = 0; $i -lt $Sec; $i++) {
  if ($Own -gt 0 -and -not (Get-Process -Id $Own -ErrorAction SilentlyContinue)) { break }
  $s = 0.0; (Get-Counter '\GPU Engine(*)\Utilization Percentage' -ErrorAction SilentlyContinue).CounterSamples | % { if ($_.CookedValue -gt 0 -and $_.InstanceName -notmatch "pid_${Own}_" -and $_.InstanceName -match 'engtype_(3d|compute|cuda|graphics)') { $s += $_.CookedValue } }
  [Console]::Out.WriteLine([math]::Round($s, 1).ToString([Globalization.CultureInfo]::InvariantCulture)); [Console]::Out.Flush()
}
