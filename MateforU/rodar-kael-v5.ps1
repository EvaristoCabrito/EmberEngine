while (-not (Select-String -Path C:\EmberEngineB\MateforU\saidas-fase1-v4-console.log -Pattern 'voss-magia-v3: fim|Traceback' -Quiet)) { Start-Sleep 30 }
Set-Location C:\EmberEngineB\MateforU
cmd /c """C:\EmberEngineB\MateforU\.venv-gpu\Scripts\python.exe"" -I -u C:\EmberEngineB\MateforU\rodar_fase1.py --sem-fila --so kael-idle --saida C:\EmberEngineB\MateforU\saidas\fase1-v5 > C:\EmberEngineB\MateforU\saidas-fase1-v5-console.log 2>&1"
