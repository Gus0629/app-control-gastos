# Crea las dos tareas programadas de Windows que dejan los avisos para el iPhone (ver ATAJO.md, Notificaciones):
#   - "Control de Gastos - alertas": desde las 8:30, cada 30 min (alertas.txt y estado.json)
#   - "Control de Gastos - resumen diario": 20:30 (resumen.txt con comentario de Sonnet)
# Si la laptop estaba apagada a esa hora, corren en cuanto se prende.
#
# Uso (PowerShell, desde esta carpeta):  powershell -ExecutionPolicy Bypass -File instalar_tareas.ps1
# Para quitarlas: Unregister-ScheduledTask -TaskName "Control de Gastos - *" -Confirm:$false

$ErrorActionPreference = "Stop"
$raiz = $PSScriptRoot

$python = (Get-Command python -ErrorAction Stop).Source
$pythonw = Join-Path (Split-Path $python) "pythonw.exe"
if (-not (Test-Path $pythonw)) { $pythonw = $python }

function New-TareaGastos($nombre, $script, $hora, $limite, [switch]$cada30) {
    $accion = New-ScheduledTaskAction -Execute $pythonw -Argument "`"$raiz\app\$script`"" -WorkingDirectory $raiz
    $disparador = New-ScheduledTaskTrigger -Daily -At $hora
    if ($cada30) {
        $rep = New-ScheduledTaskTrigger -Once -At $hora -RepetitionInterval (New-TimeSpan -Minutes 30) -RepetitionDuration (New-TimeSpan -Hours 23 -Minutes 59)
        $disparador.Repetition = $rep.Repetition
    }
    $ajustes = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit $limite
    Register-ScheduledTask -TaskName $nombre -Action $accion -Trigger $disparador -Settings $ajustes -Force | Out-Null
    Write-Host "Lista: $nombre"
}

New-TareaGastos "Control de Gastos - alertas" "alertas.py" "8:30" (New-TimeSpan -Minutes 5) -cada30
New-TareaGastos "Control de Gastos - resumen diario" "resumen_diario.py" "20:30" (New-TimeSpan -Minutes 10)
