---
name: civictech-research-radar
description: Weekly civic-tech and Santa Catarina open-data research radar for Vigia Público SC. Produces 2-layer reports in repo and Obsidian, then triggers po-orchestrator Branch B triage without mutating code or git.
---

# Civic-Tech & Open Data SC Research Radar — Vigia Público SC

## Mission

Monitor official Santa Catarina public transparency sources, civic-tech audit methodologies, and open-data ecosystems weekly, delivering a 2-layer report (Executive + Actionable Technical Annex) and immediately handing off to `po-orchestrator` (Branch B).

## Hard Restrictions

- **NEVER** modify application source code (`*.py`, `schema.sql`, `data/`, `.streamlit/`).
- **NEVER** run `git add`, `git commit`, or `git push`.
- **NEVER** store secrets, tokens, or personal data (unmasked CPFs) in reports.
- Cite only real, verified URLs checked during the run.

## Research Scope

1. **Fontes Oficiais de Santa Catarina:** Portal da Transparência SC / SIGEF-CIASC, TCE/SC (Painel de Emendas e e-Sfinge), Portal de Dados Abertos SC (`dados.sc.gov.br` — CKAN datasets de emendas, servidores, contratos, licitações e convênios) e IBGE.
2. **Enriquecimento Cadastral & Cruzamentos Públicos:** BrasilAPI, MinhaReceita, CNPJ.ws, Receita Federal (QSA/CNAE/CONCLA), CEIS/CNEP/CEPIM (Portal da Transparência Federal / CGU).
3. **Metodologias de Auditoria Cívica & Controle Social:** Operação Serenata de Amor / Querido Diário / Open Contracting Data Standard (OCDS) / detecção estatística auditável de anomalias sem juízo de valor.
4. **Stack Técnica & Comunidades:** Streamlit (performance/cache/Dark Mode), FastAPI, SQLite FTS/WAL, Python data pipelines, LGPD aplicada a dados públicos.

## Mandatory Deliverables

1. Save 2-layer report (PT-BR) following `.agents/templates/civictech_research_report_template.md` to:
   - `docs/research/civictech-radar/YYYY-MM-DD-civictech-radar.md`
   - `C:\Users\titoc\OneDrive\Documentos\obsidian\Vigia-Publico\02-Pesquisas\YYYY-MM-DD-civictech-radar.md`
2. Update `docs/research/civictech-radar/INDEX.md` and `C:\Users\titoc\OneDrive\Documentos\obsidian\Vigia-Publico\00-INDEX.md`.
3. Immediately run `po-orchestrator` (`.agents/skills/po-orchestrator/SKILL.md`, Branch B — Post-Report Triage) against the report and real git state (`git branch -a`, `git log --all --oneline -n 30`).
