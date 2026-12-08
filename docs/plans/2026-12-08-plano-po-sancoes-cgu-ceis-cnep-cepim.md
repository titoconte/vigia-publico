# Plano de Implementação PO — Integração Oficial de Sanções CGU (CEIS, CNEP e CEPIM) + SQLite WAL (US-024)

- **Data:** `2026-12-08`
- **Status:** `EM EXECUÇÃO (08/12/2026 — Aprovado por Tito)`
- **Autor:** `po-orchestrator` (Vigia Público SC — Branch B, Triagem Pós-Relatório)
- **Origem:** `civictech-research-radar` (`docs/research/civictech-radar/2026-12-08-civictech-radar.md`)
- **Escopo Alvo:** `Ambos (Backend / Pipeline de Dados + Frontend Streamlit + Gate QA)`
- **Branch Sugerida (pós-aprovação):** `feature/US-024-sancoes-cgu-ceis-cnep-cepim`
- **Espelho Obsidian:** `C:\Users\titoc\OneDrive\Documentos\obsidian\Vigia-Publico\04-Planos-PO\2026-12-08-plano-po-sancoes-cgu-ceis-cnep-cepim.md` *(+ referência em `00-INDEX.md`)*

---

## 1. Origem & Histórico Consultado

- **Relatório / gatilho:** `docs/research/civictech-radar/2026-12-08-civictech-radar.md`
- **Relatórios anteriores consultados:**
  - `docs/research/civictech-radar/INDEX.md` — primeira rodada registrada em `2026-12-08`.
  - `docs/research/ux-ui-audit/INDEX.md` — aguardando primeira rodada semanal (sexta às 10h00).
- **Síntese do achado priorizado:**
  - O benchmark global (OpenTender.eu, Red Flags/K-Monitor e Open Contracting/OCDS) destaca como sinal de maior valor auditável o cruzamento automático de fornecedores/beneficiários de recursos públicos contra cadastros oficiais de sanções e impedimentos.
  - O Portal da Transparência do Governo Federal (CGU) expõe API REST oficial com Swagger (`https://api.portaldatransparencia.gov.br/swagger-ui/index.html`) para **CEIS** (Empresas Inidôneas e Suspensas), **CNEP** (Empresas Punidas pela Lei Anticorrupção) e **CEPIM** (Entidades Privadas sem Fins Lucrativos Impedidas de receber convênios/parcerias) — cobrindo exatamente o perfil de fornecedores e OSCs monitorados pelo Vigia Público SC.
  - Em paralelo, a adoção de **`PRAGMA journal_mode=WAL;`** no SQLite (`database.py`) previne bloqueios concorrentes entre o painel Streamlit e o `scheduler.py`.

---

## 2. Checagem de Branches & Commits Reais (Anti-Duplicação)

Inspeção obrigatória executada antes da decisão (`git branch -a` e `git log --all --oneline -n 30`):

- **Branches locais/remotas verificadas:**
  - `main` (`11a9ff0` — com `US-023` já mergeada), `feature/US-012-validacao-cnpj-situacao-cadastral-natureza-juridica`, `feature/US-019-separacao-cnpjs-municipio-e-cnaes`, `feature/US-022-coleta-real-servidores-contratos-sc`, `feature/US-023-radar-global-melhorias-fomento`.
- **Commits recentes relevantes verificados:**
  - `11a9ff0` (`Merge branch 'feature/US-023-radar-global-melhorias-fomento' into main`)
  - `a0d1d6d` (`Merge branch 'feature/US-022-coleta-real-servidores-contratos-sc' into main`)
  - `64bee5c` (`feat(data): implementa coleta real CKAN de servidores SC e contratos SIGEF`)
  - `fbc05a2` (`feat(data): saneia base de 1.227 CNPJs com CNAEs principal e secundarios oficiais`)
- **Veredito de unicidade:**
  - Confirmado que o repositório **não possui** hoje nenhuma tabela `sancoes_cgu`, nenhum loader para `api.portaldatransparencia.gov.br` (`CEIS`/`CNEP`/`CEPIM`), nenhuma regra de anomalia baseada em sanções federais nem `PRAGMA journal_mode=WAL` em `database.py`. Não há duplicidade com features existentes ou em andamento.

---

## 3. Decisão do PO (Triagem Crítica & YAGNI)

- **Decisão:** `PROPOR PLANO DE IMPLEMENTAÇÃO`
- **Justificativa de Valor (Transparência SC, Auditabilidade & Controle Social):**
  - Eleva imediatamente a profundidade auditável do Vigia Público SC com baixo esforço: permite verificar, em segundos e com fonte oficial da CGU, se algum CNPJ favorecido por emendas parlamentares ou contratado no SIGEF/SC figura no CEIS, CNEP ou CEPIM, sem criar abas extras nem poluir a navegação das 7 abas já consolidadas.
- **Compatibilidade com Invariantes do Vigia Público SC:**
  - **Dados 100% Públicos e Oficiais:** Exclusivamente Portal da Transparência do Governo Federal / CGU (`api.portaldatransparencia.gov.br`).
  - **Neutralidade Ética & LGPD:** Foco exclusivo em **CNPJ (Pessoas Jurídicas)**; nenhum CPF cru de pessoa física sancionada será armazenado ou exibido; redação estritamente factual ("Consta registro em cadastro oficial da CGU — verificar vigência, órgão sancionador e abrangência legal"), sempre com `fonte_url` e `hash_auditoria` SHA-256.
  - **Testabilidade Offline (`PYTEST_CURRENT_TEST`) & Performance:** Quando `PYTEST_CURRENT_TEST` estiver ativo, `VIGIA_USAR_REDE=0` ou `CGU_API_KEY` não estiver configurada, o loader opera em fallback offline determinístico sem falhar e sem chamadas de rede; `PRAGMA journal_mode=WAL;` melhora concorrência de leitura/escrita no SQLite.
- **Itens Descartados / Adiados (YAGNI):**
  | Item | Decisão | Motivo Objetivo |
  | :--- | :---: | :--- |
  | **Ingestão de Contratos Municipais via PNCP (`/api/consulta/v1/contratos`)** | `Adiado` | Excelente próximo passo (`US-025`), mas exige paginação por janelas de data e mapeamento dos 295 municípios de SC; priorizamos primeiro o Quick Win de alto impacto da CGU. |
  | **Integração com Querido Diário (`api.queridodiario.ok.org.br`) / DOM-SC** | `Adiado` | Requer curadoria de cobertura municipal em SC e parser de texto livre de diários oficiais (Médio Prazo). |
  | **Contexto Fiscal Municipal via API SICONFI (Tesouro Nacional)** | `Adiado` | Enriquecimento secundário da Aba 4 (Médio Prazo); não resolve dor urgente de auditoria de fornecedores. |
  | **Cruzamento com Financiamento de Campanhas (TSE `DivulgaCandContas`)** | `Adiado` | Alta sensibilidade LGPD e risco interpretativo; exige parecer prévio de governança ética antes de qualquer prototipação. |
  | **Exportação Parquet / Submissão AWS Open Data Sponsorship** | `Adiado` | Trilha institucional/captação; pode ser tratada em sprint dedicada após estabilizar as novas bases oficiais. |

---

## 4. Contrato Técnico (Contract-First)

### 4.1 Módulos & Arquivos Previstos
- **Coleta / Pipeline / Banco / API (`data-pipeline-engineer`):**
  - `schema.sql` — nova tabela `sancoes_cgu` + índice `idx_sancoes_cgu_cnpj`
  - `database.py` — ativação de `PRAGMA journal_mode=WAL;` + migração retrocompatível da tabela `sancoes_cgu` + consulta auxiliar por CNPJ
  - `cgu_sancoes_loader.py` *(novo módulo)* — consulta `GET /api-de-dados/ceis`, `/cnep` e `/cepim` por lote de CNPJs distintos presentes em `emendas_clean` e `contratos_estaduais`, usando `os.getenv("CGU_API_KEY")` no header `chave-api-dados`, registrando procedência em `metadata_coleta` e com fallback offline determinístico
  - `anomalies.py` — nova regra auditável `sancao_cgu_ativa` gerando alertas neutros com `justificativa`, `dados_contexto`, `fonte_url` e `hash_auditoria` SHA-256
  - `etl.py` e `scheduler.py` — integração opcional (non-blocking) da etapa de atualização de sanções CGU
  - `main.py` — exposição do resumo/detalhe de sanções CGU em endpoint FastAPI (`/api/sancoes-cgu`)
  - `.env.example` e `.streamlit/secrets.toml.example` — documentação do placeholder `CGU_API_KEY` (sem valor real)
- **Frontend Streamlit (`streamlit-ui-engineer`):**
  - `app.py` — selo discreto de procedência `metadata_coleta` (CGU) e coluna/badge neutro `"Registro CGU (CEIS/CNEP/CEPIM)"` nas Abas 2 (Explorador), 5 (Alertas Auditáveis) e 7 (Contratos SIGEF), mantendo as 7 abas sem sobrecarga visual e ativando congelamento das colunas-chave (`pinned=True` quando suportado pela versão instalada do Streamlit).
- **Testes & Documentação (`qa-auditor`):**
  - `tests/test_cgu_sancoes.py` *(novo)* — testes unitários e de integração 100% offline (mock de payloads CEIS/CNEP/CEPIM, fallback sem `CGU_API_KEY`, ausência de CPFs crus, verificação de `hash_auditoria` e `WAL`)
  - `tests/test_neutrality_and_terms.py`, `README.md`, `CHANGELOG.md` e espelho Obsidian `Vigia-Publico\`.

### 4.2 Contrato de Dados / API / UI
```json
{
  "contract_version": "1.0",
  "source_or_endpoint": "https://api.portaldatransparencia.gov.br/api-de-dados/{ceis|cnep|cepim} -> SQLite table sancoes_cgu -> FastAPI /api/sancoes-cgu",
  "schema_or_payload": {
    "table": "sancoes_cgu",
    "columns": [
      "id INTEGER PRIMARY KEY AUTOINCREMENT",
      "cnpj TEXT NOT NULL",
      "cadastro TEXT NOT NULL",
      "nome_sancionado TEXT",
      "tipo_sancao TEXT",
      "orgao_sancionador TEXT",
      "data_inicio_sancao TEXT",
      "data_fim_sancao TEXT",
      "vigente INTEGER NOT NULL DEFAULT 1",
      "fonte_url TEXT NOT NULL",
      "atualizado_em TEXT NOT NULL"
    ],
    "metadata_dataset": "sancoes_cgu",
    "anomaly_rule": "sancao_cgu_ativa"
  },
  "offline_fallback": "Determinístico sob PYTEST_CURRENT_TEST / VIGIA_USAR_REDE=0 ou ausência de CGU_API_KEY (não quebra ETL nem UI; marca procedência clara em metadata_coleta)",
  "ethics_and_lgpd": "Apenas CNPJs (PJ), zero CPFs crus, linguagem neutra ('consta em cadastro oficial CGU — verificar vigência e abrangência'), fonte_url oficial e hash_auditoria SHA-256"
}
```

### 4.3 Invariantes Inegociáveis
- Apenas fontes públicas oficiais com rastreabilidade (`fonte_url`).
- Zero acusações ou juízo de valor; zero CPFs completos ou segredos (`CGU_API_KEY` nunca no Git ou Obsidian).
- Cobertura TDD (`pytest -v` 100% verde offline) e docstrings explicativas em todas as funções.

---

## 5. Mapa de Subagentes Executores & Tasks Atômicas

Definição explícita dos subagentes que atuarão após aprovação humana (`.agents/rules/subagent_orchestration.md`):

| Task | Subagente Executor | Skill Obrigatória | Escopo Atômico | Dependência | Commit Previsto |
| :---: | :--- | :--- | :--- | :---: | :--- |
| **Task 1** | `data-pipeline-engineer` | `.agents/skills/data-pipeline-engineer/SKILL.md` | Schema `sancoes_cgu`, `PRAGMA journal_mode=WAL` em `database.py`, novo `cgu_sancoes_loader.py` (CEIS/CNEP/CEPIM com fallback offline), regra `sancao_cgu_ativa` em `anomalies.py`, integração em `etl.py`/`scheduler.py`/`main.py` e placeholders em `.env.example` | — | `feat(data): integra sancoes oficiais CGU (CEIS/CNEP/CEPIM) e ativa SQLite WAL` |
| **Task 2** | `streamlit-ui-engineer` | `.agents/skills/streamlit-ui-engineer/SKILL.md` | Exibição neutra de ocorrências CGU e selo `metadata_coleta` nas Abas 2, 5 e 7 em `app.py` (sem criar aba nova e preservando Dark Mode + cache) | Task 1 | `feat(ui): exibe selo neutro de sancoes CGU nas abas 2, 5 e 7` |
| **Task Final** | `qa-auditor` *(obrigatório)* | `.agents/skills/qa-auditor/SKILL.md` | Criação/execução de `tests/test_cgu_sancoes.py`, `python -m pytest -v` completo offline, auditoria ética/LGPD, varredura de segredos, atualização de `README.md`, `CHANGELOG.md` e espelho no Obsidian | Task 2 | `test(qa): homologa integracao CGU (CEIS/CNEP/CEPIM) offline e atualiza docs/Obsidian` |

---

## 6. Critérios de Aceite (BDD / Gherkin) & Gate `qa-auditor`

### Cenário 1 — Detecção Auditável de CNPJ Constante em CEIS/CNEP/CEPIM
- **Dado** um banco SQLite contendo emendas/contratos com um `fornecedor_cnpj` que retorna registro oficial em `CEIS`, `CNEP` ou `CEPIM`
- **Quando** o pipeline executa `cgu_sancoes_loader.py` e o motor `anomalies.py`
- **Então** o registro é persistido em `sancoes_cgu` (com `fonte_url` oficial e `metadata_coleta` atualizada), gera alerta com regra `sancao_cgu_ativa`, linguagem estritamente neutra e `hash_auditoria` SHA-256, e aparece na Aba 5 e nos filtros/selos das Abas 2 e 7.

### Cenário 2 — Fallback Offline, Ausência de Chave & Conformidade LGPD
- **Dado** um ambiente sob `PYTEST_CURRENT_TEST`, `VIGIA_USAR_REDE=0` ou sem `CGU_API_KEY` configurada
- **Quando** o ETL, a API FastAPI e o painel Streamlit são executados
- **Então** nenhuma chamada de rede externa é disparada, a aplicação funciona integralmente sem erro, nenhum CPF completo é armazenado ou renderizado e nenhum token real existe no código ou em arquivos versionados.

### Checklist Obrigatório do Gate `qa-auditor`
- [ ] `python -m pytest -v` com 100% de aprovação offline.
- [ ] `tests/test_neutrality_and_terms.py` verde e zero CPFs completos/segredos expostos.
- [ ] `README.md`, `CHANGELOG.md` e espelho no Obsidian (`Vigia-Publico\00-INDEX.md`) atualizados.
- [ ] Commits atômicos por task na branch `feature/US-024-sancoes-cgu-ceis-cnep-cepim` publicada no GitHub.

---

## 7. Limites de Autonomia & Próxima Ação

- **Restrição cumprida:** Nenhum código-fonte foi alterado nem qualquer `git commit`/`git push` foi executado durante a rodada de pesquisa e triagem Branch B.
- **Próximo passo:** Aguardar aprovação do Tito (e, se desejar coleta online real imediata, o cadastro gratuito da `chave-api-dados` em `portaldatransparencia.gov.br` para configurar `CGU_API_KEY` no `.env`/`.streamlit/secrets.toml` local) para abrir `feature/US-024-sancoes-cgu-ceis-cnep-cepim` e despachar os subagentes definidos na Seção 5.
