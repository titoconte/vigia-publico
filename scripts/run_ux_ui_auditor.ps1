<#
.SYNOPSIS
    Executa a auditoria semanal (ou sob demanda) de UX/UI ao vivo no painel Vigia Público SC via agy.exe CLI.
.DESCRIPTION
    Runner versionado acionado pelo Agendador de Tarefas do Windows toda sexta-feira às 10h00
    (ou manualmente sob demanda com -TargetUrl configurável, padrão http://localhost:8501).
    Lê `.agents/skills/ux-ui-auditor/weekly_prompt.md`, invoca `agy.exe --print` com acesso ao
    repositório Vigia Público SC e ao vault Obsidian Vigia-Publico, grava logs em `logs/ux-ui-audit/`
    (fora do Git) e valida a entrega dos relatórios de 2 camadas ao final.
#>
[CmdletBinding()]
param(
    [string]$TargetUrl = "http://localhost:8501",
    [string]$AgyPath = "C:\Users\titoc\AppData\Local\agy\bin\agy.exe",
    [string]$ObsidianVault = "C:\Users\titoc\OneDrive\Documentos\obsidian\Vigia-Publico",
    [string]$Timeout = "15m",
    [ValidateSet("low", "medium", "high", "xhigh", "max")]
    [string]$Effort = "medium",
    [switch]$DryRun
)

$ErrorActionPreference = "Stop"

# Resolve caminhos absolutos a partir da raiz do repositório Vigia Público SC
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$PromptFile = Join-Path $RepoRoot ".agents\skills\ux-ui-auditor\weekly_prompt.md"
$LogDir = Join-Path $RepoRoot "logs\ux-ui-audit"

$Today = Get-Date -Format "yyyy-MM-dd"
$Timestamp = Get-Date -Format "yyyy-MM-dd_HH-mm-ss"

if (-not (Test-Path $LogDir)) {
    New-Item -ItemType Directory -Path $LogDir -Force | Out-Null
}

$RunLogFile = Join-Path $LogDir "$Timestamp-runner.log"
$AgyLogFile = Join-Path $LogDir "$Timestamp-agy.log"

function Write-UxRunnerLog {
    <#
    .SYNOPSIS
        Registra uma mensagem com timestamp no console e no log local sem gravar segredos.
    #>
    param([string]$Message)
    $Line = "[{0}] {1}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $Message
    Write-Output $Line
    Add-Content -Path $RunLogFile -Value $Line -Encoding UTF8
}

function Test-TwoLayerUxReport {
    <#
    .SYNOPSIS
        Valida que a auditoria UX/UI foi gravada e contém Camada 1 e Camada 2.
    #>
    param([string]$ReportPath)
    if (-not (Test-Path $ReportPath)) {
        Write-UxRunnerLog "ERRO: Relatório UX/UI esperado não encontrado em $ReportPath"
        return $false
    }
    $Content = Get-Content -Path $ReportPath -Raw -Encoding UTF8
    if (($Content -notmatch "Camada 1") -or ($Content -notmatch "Camada 2")) {
        Write-UxRunnerLog "ERRO: Relatório $ReportPath não contém as seções obrigatórias Camada 1 e Camada 2."
        return $false
    }
    return $true
}

Write-UxRunnerLog "Iniciando auditoria UX/UI Vigia Público SC (data=$Today, url=$TargetUrl, timeout=$Timeout, effort=$Effort)."

if (-not (Test-Path $AgyPath)) {
    Write-UxRunnerLog "ERRO: Executável agy.exe não encontrado em $AgyPath"
    exit 2
}

if (-not (Test-Path $PromptFile)) {
    Write-UxRunnerLog "ERRO: Prompt semanal UX/UI não encontrado em $PromptFile"
    exit 3
}

$PromptBody = Get-Content -Path $PromptFile -Raw -Encoding UTF8
$FullPrompt = "Data de referência desta execução: $Today.`nURL alvo do painel Vigia Público SC para auditoria UX/UI: $TargetUrl.`n`n$PromptBody"

if ($DryRun) {
    Write-UxRunnerLog "DRY-RUN habilitado. Comando que seria executado:"
    Write-UxRunnerLog "$AgyPath --print <weekly_prompt.md> --add-dir `"$ObsidianVault`" --mode auto --effort $Effort --print-timeout $Timeout --log-file `"$AgyLogFile`""
    exit 0
}

Set-Location $RepoRoot
Write-UxRunnerLog "Executando agy.exe em modo --print para auditoria UX/UI em $TargetUrl..."

& $AgyPath `
    --print $FullPrompt `
    --add-dir $ObsidianVault `
    --mode auto `
    --effort $Effort `
    --print-timeout $Timeout `
    --log-file $AgyLogFile 2>&1 | Tee-Object -FilePath $RunLogFile -Append

$AgyExitCode = $LASTEXITCODE
Write-UxRunnerLog "agy.exe finalizado com código de saída: $AgyExitCode"

if ($AgyExitCode -ne 0) {
    Write-UxRunnerLog "ERRO: Execução do agy.exe falhou (exit=$AgyExitCode). Verifique $AgyLogFile e $RunLogFile."
    exit $AgyExitCode
}

$RepoReport = Join-Path $RepoRoot "docs\research\ux-ui-audit\$Today-ux-ui-audit.md"
$ObsidianReport = Join-Path $ObsidianVault "03-Auditorias-UX-UI\$Today-ux-ui-audit.md"

Write-UxRunnerLog "Validando entrega dos relatórios UX/UI para $Today (repo + Obsidian)..."
$RepoOk = Test-TwoLayerUxReport -ReportPath $RepoReport
$ObsidianOk = Test-TwoLayerUxReport -ReportPath $ObsidianReport

if (-not ($RepoOk -and $ObsidianOk)) {
    Write-UxRunnerLog "ERRO: Validação pós-execução UX/UI falhou."
    exit 4
}

Write-UxRunnerLog "Auditoria UX/UI concluída e validada com sucesso."
exit 0
