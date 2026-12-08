---
name: civictech-research-radar
description: Weekly global civic-tech benchmarking, public open-data discovery, product improvement proposals, and funding/grants radar for Vigia Público SC. Runs Mondays at 13:12, produces 2-layer reports in repo and Obsidian, then triggers po-orchestrator Branch B triage without mutating code or git.
---

# Global Civic-Tech, Open Data & Funding Research Radar — Vigia Público SC

## Mission

Monitor global and Brazilian civic-tech transparency platforms, discover new official public data sources (Santa Catarina, Federal Brazil, and international open-data standards), produce a prioritized product improvement report for Vigia Público SC, and scan active **editais, chamadas públicas, grants e métodos de fomento** every **Monday at 13:12**. Deliver a 2-layer report (Executive + Actionable Technical Annex) and immediately hand off to `po-orchestrator` (Branch B).

## Hard Restrictions

- **NEVER** modify application source code (`*.py`, `schema.sql`, `data/`, `.streamlit/`).
- **NEVER** run `git add`, `git commit`, or `git push`.
- **NEVER** store secrets, tokens, or personal data (unmasked CPFs) in reports.
- Cite only real, verified URLs checked during the run — never invent grant deadlines, funding amounts, API endpoints, or platform features.
- Preserve Vigia Público SC ethical neutrality & LGPD invariants: every proposed feature or data source must rely strictly on official public data and objective statistical/cadastral criteria (zero accusatory framing or personal "corruption scores").

## Research Scope (5 Mandatory Pillars)

1. **Benchmark Global de Plataformas Civic-Tech & Controle Social (Mundo e Brasil):**
   - Plataformas internacionais de referência: **USAspending.gov**, **OpenSecrets**, **FollowTheMoney**, **TheyWorkForYou / mySociety** (UK), **OpenTender.eu / Digiwhist** (UE), **Red Flags / K-Monitor** (Hungria), **ProZorro / DOZORRO** (Ucrânia), **Observatorio Fiscal / ChileCompra** (Chile), **Transparencia Presupuestaria** (México), **OpenOwnership / BODS** (Beneficial Ownership Data Standard), **OCCRP Aleph** e **Open Contracting Partnership (OCDS)**.
   - Referências brasileiras: **Operação Serenata de Amor / Jarbas**, **Querido Diário (OKBR)**, **DadosJusBr**, **Transparência Brasil (TÁ DE PÉ / Obra Transparente)** e **Rede Observatório Social do Brasil (OSB)**.
   - Extrair funcionalidades concretas, visualizações, regras auditáveis de anomalia, fluxos de investigação e alertas que possam melhorar o Vigia Público SC.

2. **Fontes Oficiais de SC & Descoberta de Novas Fontes de Dados Públicos:**
   - **Monitoramento contínuo de SC:** Portal da Transparência SC / SIGEF-CIASC, TCE/SC (Painel de Emendas e e-Sfinge), Portal de Dados Abertos SC (`dados.sc.gov.br` — CKAN datasets de emendas, servidores, contratos, licitações e convênios) e IBGE.
   - **Novas fontes e cruzamentos públicos possíveis:** PNCP (Portal Nacional de Contratações Públicas), Portal da Transparência Federal / CGU (CEIS, CNEP, CEPIM, Emendas Federais / Transferegov destinadas a SC), Receita Federal / BrasilAPI / MinhaReceita / CNPJ.ws (QSA/CNAE/CONCLA), TSE (DivulgaCandContas — dados públicos eleitorais em estrita conformidade com LGPD), SICONFI (Tesouro Nacional), Diários Oficiais dos Municípios de SC (DOM/SC / Querido Diário), Compras.gov.br e bases setoriais oficiais (DataSUS/CNES, INEP/FNDE) para cruzamento com emendas de saúde e educação.

3. **Relatório Acionável de Melhorias a Serem Implementadas:**
   - Consolidar oportunidades concretas de evolução do Vigia Público SC classificadas em **Quick Wins**, **Médio Prazo** e **Radar Estratégico**.
   - Para cada melhoria, indicar: problema resolvido, referência de plataforma/fonte que inspirou, camada impactada (Coleta/ETL, Motor de Regras, Banco/API, Abas Streamlit, Alertas/Telegram), esforço estimado e subagente executor sugerido (`data-pipeline-engineer`, `streamlit-ui-engineer`, `devops-alerts-engineer`).

4. **Varredura de Editais, Grants & Métodos de Fomento (SC, Brasil & Internacional):**
   - **Editais & Prêmios Nacionais / SC:** FAPESC (programas de inovação, IA e govtech em SC), FINEP / FNDCT (Subvenção Econômica / GovTech), CNPq, ENAP (Desafios Públicos / Prêmio Inovação no Setor Público), BNDES (Fundo Tecnológico / BNDES Garagem / dados abertos), CGI.br / NIC.br, Open Knowledge Brasil (OKBR), Transparência Brasil, Instituto Betty e Jacob Lafer, Fundação Tide Setubal, Prêmios de Controle Social (CGU, TCE/SC, CNMP, Prêmio Cláudio Weber Abramo).
   - **Grants & Fundos Internacionais:** Open Contracting Partnership (OCP), Open Government Partnership (OGP), BID Lab / Banco Interamericano de Desenvolvimento, Luminate, Mozilla Foundation (Data Futures Lab / Democracy x AI), Knight Foundation, Google.org, AWS Imagine Grant / Open Data Sponsorship Program, GitHub Sponsors, Open Collective e Code for All.
   - **Métodos de Fomento & Sustentabilidade Ética:** Subvenção não reembolsável, Termo de Fomento/Colaboração via MROSC (Lei 13.019/2014 com OSCs ou parcerias acadêmicas UFSC/UDESC), patrocínio institucional/ESG transparente (com cláusula explícita anti-conflito de interesses), parcerias com Observatórios Sociais (OSB/SC), crowdfunding cívico e modelo open-core/serviços de dados abertos.
   - Registrar explicitamente status real (`Aberto`, `Fluxo Contínuo`, `Previsto`, `Encerrado — monitorar próximo ciclo`), elegibilidade (PF, PJ/Startup, OSC, Universidade), faixa de valor/benefício, prazo limite e URL oficial verificada.

5. **Stack Técnica & Conformidade Ética/LGPD:**
   - Evoluções relevantes em Streamlit (performance/cache/Dark Mode), FastAPI, SQLite/FTS/WAL, Python ETL e diretrizes LGPD aplicadas à transparência pública.

## Mandatory Deliverables

1. Save 2-layer report (PT-BR) following `.agents/templates/civictech_research_report_template.md` to:
   - `docs/research/civictech-radar/YYYY-MM-DD-civictech-radar.md`
   - `C:\Users\titoc\OneDrive\Documentos\obsidian\Vigia-Publico\02-Pesquisas\YYYY-MM-DD-civictech-radar.md`
2. Update `docs/research/civictech-radar/INDEX.md`, `C:\Users\titoc\OneDrive\Documentos\obsidian\Vigia-Publico\02-Pesquisas\INDEX.md` and `C:\Users\titoc\OneDrive\Documentos\obsidian\Vigia-Publico\00-INDEX.md`.
3. Immediately run `po-orchestrator` (`.agents/skills/po-orchestrator/SKILL.md`, Branch B — Post-Report Triage) against the report and real git state (`git branch -a`, `git log --all --oneline -n 30`).
