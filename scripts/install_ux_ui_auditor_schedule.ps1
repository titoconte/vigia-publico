<#
.SYNOPSIS
    Registra (ou remove) no Agendador de Tarefas do Windows a auditoria semanal
    de UX/UI do painel Vigia Público SC toda sexta-feira às 10h00.
.DESCRIPTION
    Script idempotente que cria/atualiza a tarefa agendada `VigiaPublico-UX-UI-Auditor`
    disparando `scripts/run_ux_ui_auditor.ps1` contra `http://localhost:8501` por padrão,
    com `StartWhenAvailable` habilitado.
#>
[CmdletBinding()]
param(
    [string]$TaskName = "VigiaPublico-UX-UI-Auditor",
    [string]$DayOfWeek = "Friday",
    [string]$Time = "10:00",
    [string]$TargetUrl = "http://localhost:8501",
    [switch]$Uninstall
)

$ErrorActionPreference = "Stop"

$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$RunnerScript = Join-Path $RepoRoot "scripts\run_ux_ui_auditor.ps1"

function Unregister-UxUiAuditorTask {
    <#
    .SYNOPSIS
        Remove a tarefa agendada de auditoria UX/UI do Windows Task Scheduler, caso exista.
    #>
    param([string]$Name)
    $Existing = Get-ScheduledTask -TaskName $Name -ErrorAction SilentlyContinue
    if ($null -ne $Existing) {
        Unregister-ScheduledTask -TaskName $Name -Confirm:$false
        Write-Output "Tarefa '$Name' removida do Agendador de Tarefas do Windows."
    }
    else {
        Write-Output "Tarefa '$Name' não estava registrada."
    }
}

if ($Uninstall) {
    Unregister-UxUiAuditorTask -Name $TaskName
    exit 0
}

if (-not (Test-Path $RunnerScript)) {
    throw "Runner script UX/UI não encontrado: $RunnerScript"
}

$Arguments = "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$RunnerScript`" -TargetUrl `"$TargetUrl`""
$Action = New-ScheduledTaskAction -Execute "powershell.exe" -Argument $Arguments -WorkingDirectory $RepoRoot
$Trigger = New-ScheduledTaskTrigger -Weekly -DaysOfWeek $DayOfWeek -At $Time
$Settings = New-ScheduledTaskSettingsSet `
    -StartWhenAvailable `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -ExecutionTimeLimit (New-TimeSpan -Minutes 25) `
    -MultipleInstances IgnoreNew

$CurrentUser = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
$Principal = New-ScheduledTaskPrincipal -UserId $CurrentUser -LogonType Interactive -RunLevel Limited

$Description = "Subagente semanal de auditoria UX/UI ao vivo (Vigia Publico SC) via agy.exe CLI - roda toda sexta-feira as 10h00 (foco exclusivo em UX/UI, sem alterar codigo ou git)."

Register-ScheduledTask `
    -TaskName $TaskName `
    -Action $Action `
    -Trigger $Trigger `
    -Settings $Settings `
    -Principal $Principal `
    -Description $Description `
    -Force | Out-Null

$Registered = Get-ScheduledTask -TaskName $TaskName
$Info = Get-ScheduledTaskInfo -TaskName $TaskName

Write-Output "Tarefa '$TaskName' registrada com sucesso no Agendador de Tarefas do Windows!"
Write-Output "URL alvo: $TargetUrl | Estado: $($Registered.State) | Próxima execução prevista: $($Info.NextRunTime)"
