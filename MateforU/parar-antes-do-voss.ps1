while (-not (Select-String -Path C:\EmberEngineB\MateforU\saidas\fase1-v5\log.txt -Pattern 'lobo-garam-a-garras: fim|FALHOU' -Quiet)) { Start-Sleep 5 }
Get-CimInstance Win32_Process | ? { $_.CommandLine -match 'fase1-v5-retomada|saidas\\fase1-v5"' -and $_.Name -match 'python|cmd' } | % { Stop-Process -Id $_.ProcessId -Force }
Add-Content C:\EmberEngineB\MateforU\saidas\fase1-v5\log.txt "$(Get-Date -Format HH:mm:ss) Voss tirado: parado depois do lobo, a pedido"
