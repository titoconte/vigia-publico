# Plano de Implementação PO — Evolução do Subagente de Research Global, Novas Fontes, Melhorias e Radar de Editais/Fomento (Segunda 13h12)

- **Data:** `2026-12-08`
- **Status:** `EM EXECUÇÃO (SOLICITAÇÃO DIRETA DO USUÁRIO)`
- **Autor:** `po-orchestrator` (Vigia Público SC — Branch A)
- **Origem:** `demanda-direta` (Mensagem Telegram de Tito em 08/12/2026)
- **Escopo Alvo:** `Governança de Subagentes, Automação Windows Task Scheduler, Templates de Pesquisa, Testes e Documentação`
- **Branch Publicada:** `feature/US-023-radar-global-melhorias-fomento`
- **Espelho Obsidian:** `C:\Users\titoc\OneDrive\Documentos\obsidian\Vigia-Publico\04-Planos-PO\2026-12-08-plano-po-radar-global-melhorias-fomento.md` *(+ referência em `00-INDEX.md`)*

---

## 1. Origem & Histórico Consultado

- **Demanda:** Criar/evoluir subagente de research para:
  1. Pesquisar plataformas civic-tech e de transparência pública ao redor do mundo e novas fontes de dados públicos possíveis para evoluir o Vigia Público SC;
  2. Gerar relatório estruturado de melhorias acionáveis a serem implementadas (com handoff automático ao `po-orchestrator`);
  3. Fazer varredura recorrente de **editais, chamadas públicas, grants e métodos de fomento** (nacionais e internacionais) aderentes ao projeto;
  4. Agendar a execução toda **segunda-feira às 13h12** no Windows Task Scheduler.
- **Estado prévio verificado:**
  - `docs/research/civictech-radar/INDEX.md` — aguardando primeira rodada (havia sido criado em 04/12/2026 na US-021 para quintas às 10h00, ainda sem execução concluída).
  - `docs/research/ux-ui-audit/INDEX.md` — auditoria UX/UI às sextas 10h00 (mantida intacta).

---

## 2. Checagem de Branches & Commits Reais (Anti-Duplicação)

Inspeção obrigatória executada (`git branch -a` e `git log --all --oneline -n 20`):

- **Branches relevantes verificadas:**
  - `main` (`a0d1d6d` — merge da `US-022`), `feat/po-orchestrator-telegram-clickup-obsidian` (`b40668e` — integração Telegram Dual Mode + Obsidian + ClickUp), `feature/US-021-governanca-subagentes-docs-obsidian`, `feature/US-022-coleta-real-servidores-contratos-sc`.
- **Veredito de unicidade & decisão YAGNI:**
  - Já existe a estrutura base do subagente `civictech-research-radar` e a tarefa Windows `VigiaPublico-CivicTech-Research-Radar`, mas com escopo limitado a portais de SC/stack básica, sem benchmark global sistemático, sem varredura de editais/grants/fomento e agendada para quinta-feira às 10h00.
  - Em vez de duplicar um segundo subagente de pesquisa concorrente, **evoluímos e consolidamos** `civictech-research-radar` com os 5 pilares completos (SC + Novas Fontes + Plataformas Globais + Melhorias Priorizadas + Editais/Fomento) e **reagendamos** sua tarefa Windows para **segundas-feiras às 13h12**.

---

## 3. Decisão do PO (Triagem Crítica & YAGNI)

- **Decisão:** `EXECUTAR (DEMANDA DIRETA APROVADA)`
- **Compatibilidade com Invariantes do Vigia Público SC:**
  - **Dados 100% Públicos e Oficiais:** Pesquisas de novas fontes continuam restritas a bases públicas oficiais (PNCP, CGU/CEIS/CNEP/CEPIM, TSE/DivulgaCandContas, SICONFI, DOM/SC, DataSUS/INEP, Compras.gov.br, etc.) com URL verificada.
  - **Neutralidade Ética & LGPD:** Nenhum código de aplicação ou dado pessoal é alterado; políticas de fomento exigem transparência e cláusula anti-conflito de interesses.
  - **Autonomia Segura nas Rodadas Agendadas:** O subagente de pesquisa **nunca** altera código-fonte nem faz `git commit`/`git push`; sempre encerra no handoff `po-orchestrator` Branch B gerando plano `AGUARDANDO APROVAÇÃO`.

---

## 4. Contrato Técnico (Contract-First)

### 4.1 Arquivos Previstos
- **Governança, Skill, Prompt e Template (`po-orchestrator`):**
  - `.agents/skills/civictech-research-radar/SKILL.md`
  - `.agents/skills/civictech-research-radar/weekly_prompt.md`
  - `.agents/templates/civictech_research_report_template.md`
  - `.agents/rules/subagent_orchestration.md`
  - `docs/research/civictech-radar/INDEX.md`
  - `docs/plans/2026-12-08-plano-po-radar-global-melhorias-fomento.md`
- **Agendamento Windows & Runner (`devops-alerts-engineer`):**
  - `scripts/install_civictech_research_schedule.ps1` (padrão `Monday` `13:12`, limite 30 min)
  - `scripts/run_civictech_research_agent.ps1` (timeout padrão `20m`, validação de Camada 1, Camada 2 e seção de Editais/Fomento)
  - Registro ativo no Windows Task Scheduler (`VigiaPublico-CivicTech-Research-Radar`)
- **QA, Testes, Documentação & Obsidian (`qa-auditor`):**
  - `tests/test_subagents_and_governance.py`
  - `README.md`, `CHANGELOG.md`
  - `C:\Users\titoc\OneDrive\Documentos\obsidian\Vigia-Publico\` (`00-INDEX.md`, `02-Pesquisas\INDEX.md`, `04-Planos-PO\...`, `05-Catalogo-Skills-e-Agentes.md`, `06-Changelog-e-Decisoes.md`) e `00-MASTER-INDEX.md`

### 4.2 Contrato do Relatório em 2 Camadas (`civictech-research-radar`)
- **Camada 1 — Resumo Executivo:** Síntese executiva + Top 3 destaques (incluindo destaque de melhoria de produto e destaque de edital/fomento com prazo próximo).
- **Camada 2 — Anexo Técnico Acionável (6 seções obrigatórias):**
  1. Benchmark Global de Plataformas Civic-Tech & Controle Social (Mundo e Brasil)
  2. Novas Fontes de Dados Públicos & Portais Oficiais (SC, Brasil e Cruzamentos Possíveis)
  3. Varredura de Editais, Grants & Métodos de Fomento (SC, Brasil e Internacional — tabela com status, elegibilidade, valor, prazo e URL verificada)
  4. Evoluções da Stack Técnica & Conformidade LGPD/Ética
  5. Relatório Priorizado de Melhorias a Serem Implementadas (Quick Wins / Médio Prazo / Radar Estratégico, mapeando módulo/aba e subagente executor)
  6. Encaminhamento Obrigatório ao `po-orchestrator` (Branch B — geração de plano `AGUARDANDO APROVAÇÃO`)

---

## 5. Mapa de Subagentes Executores & Tasks Atômicas

| Task | Subagente Executor | Skill Obrigatória | Escopo Atômico | Dependência | Commit Previsto |
| :---: | :--- | :--- | :--- | :---: | :--- |
| **Task 1** | `po-orchestrator` | `.agents/skills/po-orchestrator/SKILL.md` | Plano PO US-023 + evolução de `SKILL.md`, `weekly_prompt.md`, template 2 camadas, `subagent_orchestration.md` e `INDEX.md` | — | `feat(agents): expande civictech-research-radar com benchmark global, novas fontes e radar de editais/fomento` |
| **Task 2** | `devops-alerts-engineer` | `.agents/skills/devops-alerts-engineer/SKILL.md` | Atualização de `scripts/install_civictech_research_schedule.ps1` e `scripts/run_civictech_research_agent.ps1` para segunda-feira `13:12`, registro no Windows Task Scheduler e validação `-DryRun` | Task 1 | `chore(schedule): reagenda VigiaPublico-CivicTech-Research-Radar para segundas as 13h12` |
| **Task 3** | `qa-auditor` | `.agents/skills/qa-auditor/SKILL.md` | Atualização de `tests/test_subagents_and_governance.py`, `README.md`, `CHANGELOG.md`, espelho Obsidian, `python -m pytest -v` e auditoria ética/segredos | Task 2 | `test(qa): valida governanca do radar global/fomento segunda 13h12 e atualiza docs/Obsidian` |

---

## 6. Critérios de Aceite (BDD / Gherkin) & Gate `qa-auditor`

### Cenário 1 — Escopo Global + Novas Fontes + Editais/Fomento
- **Dado** que o subagente `civictech-research-radar` é disparado na rodada semanal
- **Quando** lê sua `SKILL.md`, `weekly_prompt.md` e `civictech_research_report_template.md`
- **Então** o contrato exige explicitamente benchmark global de plataformas, descoberta de novas fontes de dados públicos, relatório priorizado de melhorias acionáveis e varredura estruturada de editais/grants/métodos de fomento, com handoff ao `po-orchestrator` Branch B.

### Cenário 2 — Agendamento Ativo Segunda-Feira 13h12
- **Dado** o Windows Task Scheduler no ambiente local
- **Quando** consultamos `Get-ScheduledTask -TaskName "VigiaPublico-CivicTech-Research-Radar"`
- **Então** a tarefa está em estado `Ready`, configurada para toda segunda-feira (`Monday`) às `13:12`, executando `scripts/run_civictech_research_agent.ps1` via `agy.exe --print` e validada em modo `-DryRun`.

### Checklist Obrigatório do Gate `qa-auditor`
- [ ] `python -m pytest -v` com 100% de aprovação offline.
- [ ] `tests/test_neutrality_and_terms.py` verde e zero CPFs completos/segredos expostos.
- [ ] `README.md`, `CHANGELOG.md` e espelho no Obsidian (`Vigia-Publico\00-INDEX.md` + `00-MASTER-INDEX.md`) atualizados.
- [ ] Commits atômicos por task na branch `feature/US-023-radar-global-melhorias-fomento` publicada no GitHub.
