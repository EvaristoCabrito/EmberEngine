while (-not (Select-String -Path C:\EmberEngineB\MateforU\saidas-fase1-v5-console.log -Pattern 'kael-idle: fim|FALHOU' -Quiet -ErrorAction SilentlyContinue)) { Start-Sleep 30 }
Set-Location C:\EmberEngineB\MateforU
cmd /c """C:\EmberEngineB\MateforU\.venv-gpu\Scripts\python.exe"" -I -u C:\EmberEngineB\MateforU\rodar_fase1.py --sem-fila --so lobo-garam-a-garras --saida C:\EmberEngineB\MateforU\saidas\fase1-v5 > C:\EmberEngineB\MateforU\saidas-fase1-v5-lobo-console.log 2>&1"
