<#
.SYNOPSIS
    Executa a rodada semanal do agente Civic-Tech Research Radar (Vigia Público SC) via agy.exe CLI,
    cobrindo benchmark global, novas fontes de dados públicos, melhorias de produto e radar de editais/fomento.
.DESCRIPTION
    Runner versionado acionado pelo Agendador de Tarefas do Windows toda segunda-feira às 13h12
    (ou manualmente sob demanda). Lê `.agents/skills/civictech-research-radar/weekly_prompt.md`,
    executa `agy.exe --print` com acesso ao repositório Vigia Público SC e ao vault Obsidian Vigia-Publico,
    grava logs em `logs/civictech-radar/` (fora do Git, sem exposição de segredos) e valida a entrega
    dos relatórios em 2 camadas (incluindo seção de editais/fomento) no repositório e no Obsidian.
#>
[CmdletBinding()]
param(
    [string]$AgyPath = "C:\Users\titoc\AppData\Local\agy\bin\agy.exe",
    [string]$ObsidianVault = "C:\Users\titoc\OneDrive\Documentos\obsidian\Vigia-Publico",
    [string]$Timeout = "20m",
    [ValidateSet("low", "medium", "high", "xhigh", "max")]
    [string]$Effort = "medium",
    [switch]$DryRun
)

$ErrorActionPreference = "Stop"

# Resolve caminhos absolutos a partir da raiz do repositório Vigia Público SC
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$PromptFile = Join-Path $RepoRoot ".agents\skills\civictech-research-radar\weekly_prompt.md"
$LogDir = Join-Path $RepoRoot "logs\civictech-radar"

$Today = Get-Date -Format "yyyy-MM-dd"
$Timestamp = Get-Date -Format "yyyy-MM-dd_HH-mm-ss"

if (-not (Test-Path $LogDir)) {
    New-Item -ItemType Directory -Path $LogDir -Force | Out-Null
}

$RunLogFile = Join-Path $LogDir "$Timestamp-runner.log"
$AgyLogFile = Join-Path $LogDir "$Timestamp-agy.log"

function Write-RunnerLog {
    <#
    .SYNOPSIS
        Registra uma mensagem com timestamp no console e no arquivo de log local da execução.
    #>
    param([string]$Message)
    $Line = "[{0}] {1}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $Message
    Write-Output $Line
    Add-Content -Path $RunLogFile -Value $Line -Encoding UTF8
}

function Test-TwoLayerReport {
    <#
    .SYNOPSIS
        Valida que o relatório de 2 camadas foi gravado e contém Camada 1, Camada 2 e seção de editais/fomento.
    #>
    param([string]$ReportPath)
    if (-not (Test-Path $ReportPath)) {
        Write-RunnerLog "ERRO: Relatório esperado não encontrado em $ReportPath"
        return $false
    }
    $Content = Get-Content -Path $ReportPath -Raw -Encoding UTF8
    if (($Content -notmatch "Camada 1") -or ($Content -notmatch "Camada 2")) {
        Write-RunnerLog "ERRO: Relatório $ReportPath não contém as seções obrigatórias Camada 1 e Camada 2."
        return $false
    }
    if ($Content -notmatch "Fomento|Editais|Grants") {
        Write-RunnerLog "ERRO: Relatório $ReportPath não contém a seção obrigatória de Editais/Fomento/Grants."
        return $false
    }
    return $true
}

Write-RunnerLog "Iniciando rodada Civic-Tech Research Radar (data=$Today, timeout=$Timeout, effort=$Effort)."

if (-not (Test-Path $AgyPath)) {
    Write-RunnerLog "ERRO: Executável agy.exe não encontrado em $AgyPath"
    exit 2
}

if (-not (Test-Path $PromptFile)) {
    Write-RunnerLog "ERRO: Prompt semanal não encontrado em $PromptFile"
    exit 3
}

$PromptBody = Get-Content -Path $PromptFile -Raw -Encoding UTF8
$FullPrompt = "Data de referência desta execução: $Today.`n`n$PromptBody"

if ($DryRun) {
    Write-RunnerLog "DRY-RUN habilitado. Comando que seria executado:"
    Write-RunnerLog "$AgyPath --print <weekly_prompt.md> --add-dir `"$ObsidianVault`" --mode auto --effort $Effort --print-timeout $Timeout --log-file `"$AgyLogFile`""
    exit 0
}

Set-Location $RepoRoot
Write-RunnerLog "Executando agy.exe em modo --print no workspace $RepoRoot..."

& $AgyPath `
    --print $FullPrompt `
    --add-dir $ObsidianVault `
    --mode auto `
    --effort $Effort `
    --print-timeout $Timeout `
    --log-file $AgyLogFile 2>&1 | Tee-Object -FilePath $RunLogFile -Append

$AgyExitCode = $LASTEXITCODE
Write-RunnerLog "agy.exe finalizado com código de saída: $AgyExitCode"

if ($AgyExitCode -ne 0) {
    Write-RunnerLog "ERRO: Execução do agy.exe falhou (exit=$AgyExitCode). Verifique $AgyLogFile e $RunLogFile."
    exit $AgyExitCode
}

$RepoReport = Join-Path $RepoRoot "docs\research\civictech-radar\$Today-civictech-radar.md"
$ObsidianReport = Join-Path $ObsidianVault "02-Pesquisas\$Today-civictech-radar.md"

Write-RunnerLog "Validando entrega dos relatórios de 2 camadas para $Today (repo + Obsidian)..."
$RepoOk = Test-TwoLayerReport -ReportPath $RepoReport
$ObsidianOk = Test-TwoLayerReport -ReportPath $ObsidianReport

if (-not ($RepoOk -and $ObsidianOk)) {
    Write-RunnerLog "ERRO: Validação pós-execução falhou."
    exit 4
}

Write-RunnerLog "Rodada Civic-Tech Research Radar concluída e validada com sucesso."
exit 0
