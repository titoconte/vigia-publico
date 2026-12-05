# Plano de Implementação PO — {{TITLE}}

- **Data:** `{{DATE}}`
- **Status:** `AGUARDANDO APROVAÇÃO` *(Nenhum código-fonte alterado nem commit/push realizado)*
- **Autor:** `po-orchestrator` ({{AUTHOR_CONTEXT}})
- **Origem:** `{{ORIGIN_AGENT}}` (`civictech-research-radar` | `ux-ui-auditor` | `demanda-direta`)
- **Escopo Alvo:** `[Backend / Pipeline de Dados | Frontend Streamlit | Ambos]`
- **Branch Sugerida (pós-aprovação):** `feature/US-XXX-{{SLUG}}`
- **Espelho Obsidian:** `C:\Users\titoc\OneDrive\Documentos\obsidian\Vigia-Publico\04-Planos-PO\{{DATE}}-plano-po-{{SLUG}}.md` *(+ referência em `00-INDEX.md`)*

---

## 1. Origem & Histórico Consultado

- **Relatório / gatilho:** `{{TRIGGER_REPORT_PATH}}`
- **Relatórios anteriores consultados:**
  - `docs/research/civictech-radar/INDEX.md` — {{PREVIOUS_RADAR_REPORTS}}
  - `docs/research/ux-ui-audit/INDEX.md` — {{PREVIOUS_UX_REPORTS}}
- **Síntese do achado priorizado:**
  - {{FINDING_SUMMARY}}

---

## 2. Checagem de Branches & Commits Reais (Anti-Duplicação)

Inspeção obrigatória executada antes da decisão (`git branch -a` e `git log --all --oneline -n 30`):

- **Branches locais/remotas verificadas:**
  - {{BRANCHES_CHECKED}}
- **Commits recentes relevantes verificados:**
  - {{RECENT_COMMITS_CHECKED}}
- **Veredito de unicidade:**
  - {{DUPLICATION_CHECK_RESULT}}

---

## 3. Decisão do PO (Triagem Crítica & YAGNI)

- **Decisão:** `[PROPOR PLANO DE IMPLEMENTAÇÃO | SEM IMPLEMENTAÇÃO NESTA RODADA]`
- **Justificativa de Valor (Transparência SC, Auditabilidade & Controle Social):**
  - {{VALUE_JUSTIFICATION}}
- **Compatibilidade com Invariantes do Vigia Público SC:**
  - **Dados 100% Públicos e Oficiais:** {{OFFICIAL_DATA_IMPACT}}
  - **Neutralidade Ética & LGPD:** {{ETHICS_LGPD_IMPACT}}
  - **Testabilidade Offline (`PYTEST_CURRENT_TEST`) & Performance:** {{PERFORMANCE_IMPACT}}
- **Itens Descartados / Adiados (YAGNI):**
  | Item | Decisão | Motivo Objetivo |
  | :--- | :---: | :--- |
  | {{DISCARDED_ITEM_1}} | `Adiado` / `Descartado` | {{DISCARDED_REASON_1}} |

---

## 4. Contrato Técnico (Contract-First)

### 4.1 Módulos & Arquivos Previstos
- **Coleta / Pipeline / API:** {{BACKEND_FILES}}
- **Frontend Streamlit:** {{FRONTEND_FILES}}
- **Testes & Documentação:** {{TEST_AND_DOC_FILES}}

### 4.2 Contrato de Dados / API / UI
```json
{
  "contract_version": "1.0",
  "source_or_endpoint": "...",
  "schema_or_payload": {},
  "offline_fallback": "Determinístico sob PYTEST_CURRENT_TEST / VIGIA_USAR_REDE=0",
  "ethics_and_lgpd": "Linguagem neutra, CPFs mascarados, fonte_url e hash_auditoria SHA-256"
}
```

### 4.3 Invariantes Inegociáveis
- Apenas fontes públicas oficiais com rastreabilidade (`fonte_url`).
- Zero acusações ou juízo de valor; zero CPFs completos ou segredos em código, logs ou Obsidian.
- Cobertura TDD (`pytest -v` 100% verde offline) e docstrings explicativas em todas as funções.

---

## 5. Mapa de Subagentes Executores & Tasks Atômicas

Definição explícita dos subagentes que atuarão após aprovação humana (`.agents/rules/subagent_orchestration.md`):

| Task | Subagente Executor | Skill Obrigatória | Escopo Atômico | Dependência | Commit Previsto |
| :---: | :--- | :--- | :--- | :---: | :--- |
| **Task 1** | `data-pipeline-engineer` | `.agents/skills/data-pipeline-engineer/SKILL.md` | {{TASK_1_SCOPE}} | — | `feat(data): ...` |
| **Task 2** | `streamlit-ui-engineer` *(se aplicável)* | `.agents/skills/streamlit-ui-engineer/SKILL.md` | {{TASK_2_SCOPE}} | Task 1 / — | `feat(ui): ...` |
| **Task Final** | `qa-auditor` *(obrigatório)* | `.agents/skills/qa-auditor/SKILL.md` | `pytest -v`, neutralidade ética/LGPD, segredos, `README.md`, `CHANGELOG.md` e Obsidian | Tasks anteriores | `test(qa): ...` |

---

## 6. Critérios de Aceite (BDD / Gherkin) & Gate `qa-auditor`

### Cenário 1 — Fluxo Principal
- **Dado** {{GIVEN_1}}
- **Quando** {{WHEN_1}}
- **Então** {{THEN_1}}

### Cenário 2 — Fallback Offline / Ética / Edge Case
- **Dado** {{GIVEN_2}}
- **Quando** {{WHEN_2}}
- **Então** {{THEN_2}}

### Checklist Obrigatório do Gate `qa-auditor`
- [ ] `python -m pytest -v` com 100% de aprovação offline.
- [ ] `tests/test_neutrality_and_terms.py` verde e zero CPFs completos/segredos expostos.
- [ ] `README.md`, `CHANGELOG.md` e espelho no Obsidian (`Vigia-Publico\00-INDEX.md`) atualizados.
- [ ] Commits atômicos por task na branch de feature publicada no GitHub.

---

## 7. Limites de Autonomia & Próxima Ação

- **Restrição cumprida:** Nenhum código-fonte foi alterado para esta demanda ainda.
- **Próximo passo:** Aguardar aprovação humana para abrir a branch sugerida e despachar os subagentes definidos na Seção 5.
