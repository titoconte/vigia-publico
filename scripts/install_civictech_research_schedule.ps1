<#
.SYNOPSIS
    Registra (ou remove) no Agendador de Tarefas do Windows a execução semanal
    do agente Civic-Tech & Dados SC Research Radar toda quinta-feira às 10h00.
.DESCRIPTION
    Script idempotente que cria/atualiza a tarefa agendada `VigiaPublico-CivicTech-Research-Radar`
    disparando `scripts/run_civictech_research_agent.ps1` via PowerShell com `StartWhenAvailable`
    habilitado.
#>
[CmdletBinding()]
param(
    [string]$TaskName = "VigiaPublico-CivicTech-Research-Radar",
    [string]$DayOfWeek = "Thursday",
    [string]$Time = "10:00",
    [switch]$Uninstall
)

$ErrorActionPreference = "Stop"

$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$RunnerScript = Join-Path $RepoRoot "scripts\run_civictech_research_agent.ps1"

function Unregister-CivicTechResearchTask {
    <#
    .SYNOPSIS
        Remove a tarefa agendada existente no Windows Task Scheduler, caso esteja registrada.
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
    Unregister-CivicTechResearchTask -Name $TaskName
    exit 0
}

if (-not (Test-Path $RunnerScript)) {
    throw "Runner script não encontrado: $RunnerScript"
}

$Arguments = "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$RunnerScript`""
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

$Description = "Agente semanal de pesquisa Civic-Tech e Dados Abertos SC (Vigia Publico SC) via agy.exe CLI - roda toda quinta-feira as 10h00 (sem alteracoes de codigo ou git automatico)."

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
Write-Output "Estado: $($Registered.State) | Próxima execução prevista: $($Info.NextRunTime)"
