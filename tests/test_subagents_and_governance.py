"""Testes automatizados de governança, arquitetura de subagentes e integridade documental do Vigia Público SC."""

from __future__ import annotations

from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent


def test_regra_e_subagentes_obrigatorios_existem() -> None:
    """Valida a presença da regra de orquestração e das 6 skills obrigatórias em .agents/."""
    arquivos_obrigatorios = [
        ROOT_DIR / ".agents" / "rules" / "subagent_orchestration.md",
        ROOT_DIR / ".agents" / "skills" / "po-orchestrator" / "SKILL.md",
        ROOT_DIR / ".agents" / "skills" / "civictech-research-radar" / "SKILL.md",
        ROOT_DIR / ".agents" / "skills" / "civictech-research-radar" / "weekly_prompt.md",
        ROOT_DIR / ".agents" / "skills" / "ux-ui-auditor" / "SKILL.md",
        ROOT_DIR / ".agents" / "skills" / "ux-ui-auditor" / "weekly_prompt.md",
        ROOT_DIR / ".agents" / "skills" / "data-pipeline-engineer" / "SKILL.md",
        ROOT_DIR / ".agents" / "skills" / "streamlit-ui-engineer" / "SKILL.md",
        ROOT_DIR / ".agents" / "skills" / "devops-alerts-engineer" / "SKILL.md",
        ROOT_DIR / ".agents" / "skills" / "qa-auditor" / "SKILL.md",
    ]
    for arquivo in arquivos_obrigatorios:
        assert arquivo.exists(), f"Arquivo obrigatório de subagente ausente: {arquivo}"
        assert arquivo.read_text(encoding="utf-8").strip(), f"Arquivo vazio: {arquivo}"


def test_templates_e_indices_de_pesquisa_existem() -> None:
    """Valida os templates de 2 camadas/plano PO e os índices de pesquisa em docs/research/."""
    templates = [
        ROOT_DIR / ".agents" / "templates" / "po_implementation_plan_template.md",
        ROOT_DIR / ".agents" / "templates" / "civictech_research_report_template.md",
        ROOT_DIR / ".agents" / "templates" / "ux_ui_audit_report_template.md",
    ]
    for tpl in templates:
        conteudo = tpl.read_text(encoding="utf-8")
        assert tpl.exists()
        assert len(conteudo) > 200

    assert "Camada 1" in (ROOT_DIR / ".agents" / "templates" / "civictech_research_report_template.md").read_text(encoding="utf-8")
    assert "Camada 2" in (ROOT_DIR / ".agents" / "templates" / "civictech_research_report_template.md").read_text(encoding="utf-8")
    assert "Camada 1" in (ROOT_DIR / ".agents" / "templates" / "ux_ui_audit_report_template.md").read_text(encoding="utf-8")
    assert "Camada 2" in (ROOT_DIR / ".agents" / "templates" / "ux_ui_audit_report_template.md").read_text(encoding="utf-8")

    assert (ROOT_DIR / "docs" / "research" / "civictech-radar" / "INDEX.md").exists()
    assert (ROOT_DIR / "docs" / "research" / "ux-ui-audit" / "INDEX.md").exists()


def test_scripts_agendamento_windows_presentes_e_seguros() -> None:
    """Valida a existência dos runners e instaladores do Windows Task Scheduler com agy.exe --print."""
    scripts = [
        ROOT_DIR / "scripts" / "run_civictech_research_agent.ps1",
        ROOT_DIR / "scripts" / "install_civictech_research_schedule.ps1",
        ROOT_DIR / "scripts" / "run_ux_ui_auditor.ps1",
        ROOT_DIR / "scripts" / "install_ux_ui_auditor_schedule.ps1",
    ]
    for script in scripts:
        assert script.exists(), f"Script de automação ausente: {script}"

    radar_runner = (ROOT_DIR / "scripts" / "run_civictech_research_agent.ps1").read_text(encoding="utf-8")
    ux_runner = (ROOT_DIR / "scripts" / "run_ux_ui_auditor.ps1").read_text(encoding="utf-8")
    assert "--print" in radar_runner
    assert "--print" in ux_runner
    assert "Vigia-Publico" in radar_runner
    assert "Vigia-Publico" in ux_runner


def test_readme_e_changelog_refletem_sete_abas_e_subagentes() -> None:
    """Garante que README.md e CHANGELOG.md documentem as 7 abas atuais e a governança de subagentes."""
    readme = (ROOT_DIR / "README.md").read_text(encoding="utf-8")
    changelog = (ROOT_DIR / "CHANGELOG.md").read_text(encoding="utf-8")

    assert "7 Abas" in readme
    assert "Conflito de Interesses" in readme
    assert "Conformidade de Contratos" in readme
    assert "subagent_orchestration.md" in readme

    assert "[1.6.0]" in changelog
    assert "[1.5.0]" in changelog
    assert "[1.4.1]" in changelog
    assert "[1.4.0]" in changelog
    assert "[1.3.1]" in changelog
    assert "[1.3.0]" in changelog
    assert "13h12" in readme
    assert "CEIS" in readme and "CNEP" in readme and "CEPIM" in readme
    assert "PNCP" in readme


def test_plano_po_coleta_real_sc_documentado() -> None:
    """Verifica que o plano PO US-022 existe e mantém o contrato CKAN e o mapa de subagentes."""
    plano = ROOT_DIR / "docs" / "plans" / "2026-12-04-plano-po-coleta-real-servidores-contratos-sc.md"
    assert plano.exists(), "Plano PO da coleta real SC não encontrado."
    conteudo = plano.read_text(encoding="utf-8")
    assert ("AGUARDANDO APROVAÇÃO" in conteudo) or ("CONCLUÍDO" in conteudo)
    assert "remuneracao-servidores" in conteudo
    assert "contratos" in conteudo
    assert "data-pipeline-engineer" in conteudo
    assert "qa-auditor" in conteudo


def test_civictech_research_radar_contrato_global_melhorias_fomento() -> None:
    """Valida o contrato expandido do civictech-research-radar (benchmark global, novas fontes, melhorias e fomento)."""
    skill = (ROOT_DIR / ".agents" / "skills" / "civictech-research-radar" / "SKILL.md").read_text(encoding="utf-8")
    prompt = (ROOT_DIR / ".agents" / "skills" / "civictech-research-radar" / "weekly_prompt.md").read_text(encoding="utf-8")
    template = (ROOT_DIR / ".agents" / "templates" / "civictech_research_report_template.md").read_text(encoding="utf-8")

    # Validações da SKILL.md
    assert "Benchmark Global" in skill
    assert "Novas Fontes de Dados Públicos" in skill
    assert "Melhorias a Serem Implementadas" in skill
    assert "Editais, Grants & Métodos de Fomento" in skill
    assert "Monday at 13:12" in skill
    assert "po-orchestrator" in skill

    # Validações do weekly_prompt.md
    assert "Benchmark Global de Plataformas Civic-Tech" in prompt
    assert "Novas Fontes de Dados Públicos" in prompt
    assert "Varredura de Editais, Grants & Métodos de Fomento" in prompt
    assert "Relatório Priorizado de Melhorias" in prompt
    assert "Quick Wins" in prompt
    assert "FAPESC" in prompt and "FINEP" in prompt
    assert "PNCP" in prompt
    assert "po-orchestrator" in prompt

    # Validações do template de relatório em 2 camadas
    assert "segunda-feira às 13h12" in template
    assert "Benchmark Global de Plataformas Civic-Tech" in template
    assert "Novas Fontes de Dados Públicos" in template
    assert "Varredura de Editais, Grants & Métodos de Fomento" in template
    assert "Relatório Priorizado de Melhorias" in template
    assert "Quick Wins" in template and "Médio Prazo" in template and "Radar Estratégico" in template
    assert "po-orchestrator" in template


def test_agendamento_civictech_radar_segunda_13h12_e_validacao_fomento() -> None:
    """Valida o agendamento segunda-feira às 13:12 no instalador e a checagem de editais/fomento no runner."""
    installer = (ROOT_DIR / "scripts" / "install_civictech_research_schedule.ps1").read_text(encoding="utf-8")
    runner = (ROOT_DIR / "scripts" / "run_civictech_research_agent.ps1").read_text(encoding="utf-8")

    assert '"Monday"' in installer
    assert '"13:12"' in installer
    assert "VigiaPublico-CivicTech-Research-Radar" in installer
    assert "run_civictech_research_agent.ps1" in installer

    assert "Test-TwoLayerReport" in runner
    assert "Fomento|Editais|Grants" in runner
    assert "Camada 1" in runner and "Camada 2" in runner
    assert '"20m"' in runner


def test_plano_po_us023_radar_global_melhorias_fomento_documentado() -> None:
    """Verifica existência e integridade do plano PO US-023 (radar global, novas fontes, melhorias e fomento)."""
    plano = ROOT_DIR / "docs" / "plans" / "2026-12-08-plano-po-radar-global-melhorias-fomento.md"
    assert plano.exists(), "Plano PO US-023 não encontrado."
    conteudo = plano.read_text(encoding="utf-8")
    assert ("EM EXECUÇÃO" in conteudo) or ("CONCLUÍDO" in conteudo) or ("AGUARDANDO APROVAÇÃO" in conteudo)
    assert "feature/US-023-radar-global-melhorias-fomento" in conteudo
    assert "13h12" in conteudo and "13:12" in conteudo
    assert "civictech-research-radar" in conteudo
    assert "devops-alerts-engineer" in conteudo
    assert "qa-auditor" in conteudo
    assert "Editais" in conteudo and "Fomento" in conteudo
