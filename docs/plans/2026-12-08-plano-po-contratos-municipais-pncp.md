# Plano de Implementação PO — Integração de Contratos Municipais e Estaduais de SC via API Pública do PNCP (US-025)

- **Data:** `2026-12-08`
- **Status:** `EM EXECUÇÃO (08/12/2026 — Aprovado por Tito)`
- **Autor:** `po-orchestrator` (Vigia Público SC — Branch A/B)
- **Origem:** `civictech-research-radar` (`docs/research/civictech-radar/2026-12-08-civictech-radar.md`, solicitado por Tito após conclusão da US-024)
- **Escopo Alvo:** `Ambos (Backend / Pipeline de Dados + Auditor de Contratos + API FastAPI + Frontend Streamlit Aba 7)`
- **Branch Sugerida (pós-aprovação):** `feature/US-025-contratos-municipais-pncp`
- **Espelho Obsidian:** `C:\Users\titoc\OneDrive\Documentos\obsidian\Vigia-Publico\04-Planos-PO\2026-12-08-plano-po-contratos-municipais-pncp.md` *(+ referência em `00-INDEX.md`)*

---

## 1. Origem & Histórico Consultado

- **Relatório / gatilho:** `docs/research/civictech-radar/2026-12-08-civictech-radar.md` (item #1 de Médio Prazo — Nova Fonte Pública Prioritária).
- **Relatórios anteriores consultados:**
  - `docs/research/civictech-radar/INDEX.md` — rodada inaugural `2026-12-08` (US-024 concluída e mergeada em `main`).
  - `docs/research/ux-ui-audit/INDEX.md` — aguardando primeira rodada semanal (sexta às 10h00).
- **Síntese do achado priorizado:**
  - Hoje a **Aba 7 (`Conformidade de Contratos`)** cruza fornecedores de emendas apenas contra contratos estaduais do Poder Executivo de SC (`contratos_estaduais` — SIGEF/CKAN `dados.sc.gov.br`).
  - Grande parte das emendas parlamentares estaduais de SC é executada **no nível municipal** (prefeituras, fundos municipais e entidades conveniadas nos **295 municípios catarinenses**), cujas contratações sob a Nova Lei de Licitações (Lei 14.133/2021) são publicadas na **API de Consulta Pública do PNCP** (`https://pncp.gov.br/api/consulta/v1/contratos`), **100% aberta e sem necessidade de token/credencial**.

---

## 2. Checagem de Branches & Commits Reais (Anti-Duplicação)

Inspeção obrigatória executada (`git branch -a` e `git log --all --oneline -n 10`):

- **Branch principal atualizada:** `main` (`d9d8481` — merge da `feature/US-024-sancoes-cgu-ceis-cnep-cepim`, release `v1.5.0`).
- **Veredito de unicidade:**
  - Confirmado que o repositório ainda **não possui** tabela `contratos_pncp`, loader `pncp_contratos_loader.py` nem consulta à API `pncp.gov.br/api/consulta/v1/contratos`.
  - A tabela `contratos_estaduais` (SIGEF) será preservada intacta e o motor `contract_auditor.py` passará a consolidar ambos os universos (`SIGEF/SC` + `PNCP`), reutilizando a coluna `sistema_origem` já prevista na Aba 7.

---

## 3. Decisão do PO (Triagem Crítica & YAGNI)

- **Decisão:** `PROPOR PLANO DE IMPLEMENTAÇÃO`
- **Justificativa de Valor (Transparência SC, Auditabilidade & Controle Social):**
  - Fecha a principal lacuna de cobertura contratual do Vigia Público SC: permite auditar semanticamente (Objeto × Área da Emenda) e cruzar com sanções CGU (US-024) contratos **municipais e estaduais** publicados no PNCP pelos 295 municípios de SC e fornecedores monitorados — sem exigir cadastro de chave de API.
- **Compatibilidade com Invariantes do Vigia Público SC:**
  - **Dados 100% Públicos e Oficiais:** Exclusivamente API oficial do Portal Nacional de Contratações Públicas (`https://pncp.gov.br/api/consulta/swagger-ui/index.html`).
  - **Neutralidade Ética & LGPD:** Consulta e persistência estritamente focadas em **CNPJs de Pessoas Jurídicas (14 dígitos)** — qualquer `niFornecedor` de 11 dígitos (CPF) retornado pelo PNCP é rejeitado/descartado antes de persistir; classificação estritamente objetiva (`aderente`, `revisar`, `inconsistente`) com `fonte_url` oficial do PNCP.
  - **Testabilidade Offline (`PYTEST_CURRENT_TEST`) & Performance:** Respeita `resolver_usar_rede()` (`PYTEST_CURRENT_TEST` e `VIGIA_USAR_REDE=0` nunca disparam rede); trata `204 No Content` como lista vazia e `429 Too Many Requests` com backoff gentil; limita janelas de data (`VIGIA_PNCP_DIAS_JANELA`, padrão 365 dias fatiado em blocos mensais/trimestrais compatíveis com a API) e teto configurável de páginas/CNPJs (`VIGIA_PNCP_MAX_CNPJS`).
- **Itens Descartados / Adiados (YAGNI):**
  | Item | Decisão | Motivo Objetivo |
  | :--- | :---: | :--- |
  | **Ingestão de Atas de Registro de Preço (`/v1/atas`) e Editais (`/v1/contratacoes/publicacao`)** | `Adiado` | Foco inicial em contratos firmados (`/v1/contratos`), que têm aderência 1:1 ao auditor semântico da Aba 7; licitações/atas ficam para iteração futura. |
  | **Aditivos contratuais em sub-endpoints detalhados** | `Adiado` | Aumenta muito o número de requisições HTTP por contrato; priorizamos primeiro o extrato principal de contratos do PNCP. |
  | **Nova aba exclusiva para PNCP no Streamlit** | `Descartado` | Mantemos a arquitetura limpa de **7 abas**: o PNCP entra naturalmente na **Aba 7** com filtro por `Sistema / Origem` (`Todos`, `SIGEF/SC`, `PNCP`). |

---

## 4. Contrato Técnico (Contract-First)

### 4.1 Módulos & Arquivos Previstos
- **Coleta / Banco / Motor / API (`data-pipeline-engineer`):**
  - `schema.sql` e `database.py`:
    - Nova tabela `contratos_pncp` + índices (`idx_contratos_pncp_cnpj`, `idx_contratos_pncp_ibge`, `idx_contratos_pncp_ano`) + migração retrocompatível `garantir_tabela_contratos_pncp(...)`.
    - Helpers `carregar_contratos_pncp(...)` (PJ-only, com filtros opcionais por `cnpj`, `codigo_ibge`, `ano`).
  - `pncp_contratos_loader.py` *(novo módulo)*:
    - Endpoint oficial: `GET https://pncp.gov.br/api/consulta/v1/contratos`
    - Parâmetros verificados: `dataInicial` (`yyyyMMdd`), `dataFinal` (`yyyyMMdd`), `pagina` (`>= 1`), `niFornecedor` (CNPJ 14 dígitos dos fornecedores de `emendas_clean` — apenas PJ), e opcionalmente `codigoMunicipioIbge` (7 dígitos de SC iniciados em `42`).
    - Tratamento explícito de HTTP `200`, `204` (vazio), `400/422` (log/skip seguro), `429/5xx` (retry/backoff gentil).
    - Normalização pura (`normalizar_contrato_pncp(...)`) descartando CPFs (11 dígitos), montando `fonte_url` oficial (`https://pncp.gov.br/app/contratos/...` ou consulta Swagger) e gravando procedência em `metadata_coleta` (`dataset="contratos_pncp"`).
    - Fallback offline determinístico sob `PYTEST_CURRENT_TEST` / `VIGIA_USAR_REDE=0`.
  - `contract_auditor.py`:
    - Unifica `contratos_estaduais` (`sistema_origem="SIGEF"`) e `contratos_pncp` (`sistema_origem="PNCP"`) no cruzamento com `emendas_clean` (mantendo todas as chaves de retorno atuais + `"metadata_pncp"` e contagem separada por origem).
  - `scheduler.py` e `main.py`:
    - Integração opcional não-bloqueante no ciclo semanal (`scheduler.py`).
    - Novo endpoint FastAPI `GET /api/contratos-pncp` (filtros `cnpj`, `codigo_ibge`, `ano`, retornando `{ "total", "metadata", "contratos", "aviso_etico" }`).
  - `.env.example`: placeholders opcionais `VIGIA_PNCP_DIAS_JANELA=365` e `VIGIA_PNCP_MAX_CNPJS=50`.
- **Frontend Streamlit (`streamlit-ui-engineer`):**
  - `app.py` (Aba 7 — Conformidade de Contratos):
    - Selo transparente adicional de procedência `metadata_pncp` (`formatar_selo_procedencia_pncp(...)`).
    - Filtro `Sistema / Origem` (`Todos`, `SIGEF/SC`, `PNCP`) ao lado dos filtros já existentes, sem alterar o número de abas (7 abas) e preservando a coluna `Registro CGU (CEIS/CNEP/CEPIM)` entregue na US-024.
- **Testes & Documentação (`qa-auditor`):**
  - `tests/test_pncp_contratos.py` *(novo)* — 100% offline com `httpx.MockTransport` cobrindo `200`, `204`, `429`, descarte estrito de CPFs, formato `yyyyMMdd`, fallback offline, unificação no `contract_auditor.py` e `GET /api/contratos-pncp`.
  - `tests/test_frontend_helpers.py` — testes do selo PNCP e do filtro `Sistema / Origem` na Aba 7.
  - `README.md`, `CHANGELOG.md` (`v1.6.0`), `tests/test_subagents_and_governance.py` e espelho Obsidian `Vigia-Publico\`.

### 4.2 Contrato de Dados / API / UI
```json
{
  "contract_version": "1.0",
  "source_or_endpoint": "GET https://pncp.gov.br/api/consulta/v1/contratos?dataInicial=yyyyMMdd&dataFinal=yyyyMMdd&pagina=1&niFornecedor={cnpj14} -> SQLite table contratos_pncp -> FastAPI /api/contratos-pncp",
  "schema_or_payload": {
    "table": "contratos_pncp",
    "columns": [
      "numero_controle_pncp TEXT PRIMARY KEY",
      "numero_contrato TEXT NOT NULL",
      "ano INTEGER NOT NULL",
      "orgao_contratante TEXT NOT NULL",
      "cnpj_orgao TEXT",
      "esfera TEXT",
      "uf TEXT",
      "municipio TEXT",
      "codigo_ibge TEXT",
      "fornecedor_nome TEXT NOT NULL",
      "fornecedor_cnpj TEXT NOT NULL",
      "objeto_contrato TEXT NOT NULL",
      "valor_contrato REAL NOT NULL",
      "data_assinatura TEXT",
      "data_vigencia_inicio TEXT",
      "data_vigencia_fim TEXT",
      "fonte_url TEXT NOT NULL",
      "atualizado_em TEXT NOT NULL"
    ],
    "metadata_dataset": "contratos_pncp",
    "sistema_origem": "PNCP"
  },
  "offline_fallback": "Determinístico sob PYTEST_CURRENT_TEST / VIGIA_USAR_REDE=0 (zero requisições externas; preserva tabela local e registra origem offline em metadata_coleta)",
  "ethics_and_lgpd": "Somente CNPJs de 14 dígitos (rejeita CPFs de 11 dígitos), linguagem objetiva/neutra e link oficial rastreável do PNCP"
}
```

### 4.3 Invariantes Inegociáveis
- Apenas fonte pública oficial do PNCP (`pncp.gov.br`), sem exigir chave/token.
- Zero CPFs crus, zero termos acusatórios, zero segredos no Git/Obsidian.
- Cobertura TDD (`pytest -v` 100% verde offline) e docstrings breves em todas as funções novas ou alteradas.

---

## 5. Mapa de Subagentes Executores & Tasks Atômicas

| Task | Subagente Executor | Skill Obrigatória | Escopo Atômico | Dependência | Commit Previsto |
| :---: | :--- | :--- | :--- | :---: | :--- |
| **Task 1** | `data-pipeline-engineer` | `.agents/skills/data-pipeline-engineer/SKILL.md` | Tabela `contratos_pncp` em `schema.sql`/`database.py`, novo `pncp_contratos_loader.py` (PJ-only, `yyyyMMdd`, `204`/`429`, offline fallback), unificação `SIGEF + PNCP` em `contract_auditor.py`, integração em `scheduler.py`, endpoint `GET /api/contratos-pncp` em `main.py` e `tests/test_pncp_contratos.py` | — | `feat(data): integra contratos publicos do PNCP e unifica auditoria com SIGEF` |
| **Task 2** | `streamlit-ui-engineer` | `.agents/skills/streamlit-ui-engineer/SKILL.md` | Selo de procedência PNCP (`formatar_selo_procedencia_pncp`) e filtro `Sistema / Origem` (`Todos`, `SIGEF/SC`, `PNCP`) na Aba 7 de `app.py` + testes em `tests/test_frontend_helpers.py` | Task 1 | `feat(ui): adiciona filtro SIGEF vs PNCP e selo de procedencia na aba 7` |
| **Task Final** | `qa-auditor` *(obrigatório)* | `.agents/skills/qa-auditor/SKILL.md` | `python -m pytest -v` completo offline, auditoria ética/LGPD, higiene de segredos, atualização de `README.md`, `CHANGELOG.md` (`v1.6.0`), `tests/test_subagents_and_governance.py` e espelho Obsidian | Task 2 | `test(qa): homologa integracao PNCP offline e atualiza docs/Obsidian` |

---

## 6. Critérios de Aceite (BDD / Gherkin) & Gate `qa-auditor`

### Cenário 1 — Ingestão Mockada PNCP e Cruzamento Unificado na Aba 7
- **Dado** um banco com `emendas_clean` contendo um `fornecedor_cnpj` de 14 dígitos e uma resposta mockada `200 OK` de `/api/consulta/v1/contratos`
- **Quando** executamos `carregar_contratos_pncp_no_banco(...)` e `auditar_contratos_emendas(...)`
- **Então** o contrato é persistido em `contratos_pncp` (descartando qualquer CPF), `metadata_coleta` registra `origem="oficial_pncp"`, `contract_auditor.py` inclui o registro com `sistema_origem="PNCP"` ao lado dos contratos `SIGEF`, e `GET /api/contratos-pncp` retorna o payload filtrado.

### Cenário 2 — Respostas `204 No Content`, Modo Offline & LGPD
- **Dado** ambiente sob `PYTEST_CURRENT_TEST` ou `VIGIA_USAR_REDE=0`, ou endpoint retornando `204 No Content` / registro de Pessoa Física (CPF)
- **Quando** o loader e a Aba 7 são executados
- **Então** nenhuma chamada de rede real ocorre offline, `204` é tratado sem erro, nenhum CPF é consultado ou salvo, e a Aba 7 filtra corretamente `Todos`, `SIGEF/SC` e `PNCP`.

### Checklist Obrigatório do Gate `qa-auditor`
- [ ] `python -m pytest -v` com 100% de aprovação offline.
- [ ] `tests/test_neutrality_and_terms.py` verde e zero CPFs completos/segredos expostos.
- [ ] `README.md`, `CHANGELOG.md` e espelho no Obsidian (`Vigia-Publico\00-INDEX.md`) atualizados.
- [ ] Commits atômicos por task na branch `feature/US-025-contratos-municipais-pncp` publicada no GitHub.

---

## 7. Limites de Autonomia & Próxima Ação

- **Restrição cumprida:** Nenhum código-fonte foi alterado para a US-025 ainda; `main` encontra-se sincronizada com a US-024 (`d9d8481`).
- **Próximo passo:** Aguardar aprovação do Tito para criar a branch `feature/US-025-contratos-municipais-pncp`, abrir a tarefa no ClickUp e executar as Tasks 1 → 2 → QA.
