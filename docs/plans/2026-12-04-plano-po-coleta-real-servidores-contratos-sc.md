# Plano de Implementação PO — Coleta Real de Servidores Estaduais SC e Contratos SIGEF (`US-022`)

- **Data:** `2026-12-04`
- **Status:** `CONCLUÍDO` *(Implementado na branch `feature/US-022-coleta-real-servidores-contratos-sc` em `2026-12-04`)*
- **Autor:** `po-orchestrator` (Definição Contract-First pós-auditoria de pendências)
- **Origem:** `demanda-direta` (Auditoria de pendências `vigia-publico` — 04/12/2026)
- **Escopo Alvo:** `Ambos (Backend / Pipeline de Dados + Indicadores na UI Streamlit)`
- **Branch Sugerida (pós-aprovação):** `feature/US-022-coleta-real-servidores-contratos-sc`
- **Espelho Obsidian:** `C:\Users\titoc\OneDrive\Documentos\obsidian\Vigia-Publico\04-Planos-PO\2026-12-04-plano-po-coleta-real-servidores-contratos-sc.md` *(+ referência em `00-INDEX.md`)*

---

## 1. Origem & Diagnóstico do Estado Atual

- **Contexto:** O commit `199ae31` (`18/11/2026`, `US-019`) implementou os motores `conflict_detector.py`, `contract_auditor.py`, `dados_sc_loader.py` e as abas **6. Conflito de Interesses (Servidores vs. QSA)** e **7. Conformidade de Contratos (SIGEF)** no Streamlit.
- **Lacuna identificada na auditoria de `04/12/2026`:**
  - Enquanto `emendas_clean` (`4.176`), `agregados_municipio` (`295`), `cnpj_cache` (`1.232`) e `cnpj_socios` (`804`) já usam dados oficiais reais, `dados_sc_loader.py` ainda gera arquivos de referência estáticos:
    - `servidores_estaduais`: **12 registros** (`data/raw/servidores_sc.csv`)
    - `contratos_estaduais`: **5 registros** (`data/raw/contratos_sc.csv`)
- **Validação direta na API CKAN oficial (`https://dados.sc.gov.br/api/3/action/package_show`) em `04/12/2026`:**
  1. **Dataset `remuneracao-servidores`** (*Remuneração de Servidores*, 115 recursos, última atualização `2026-11-09`):
     - Recurso CSV mais recente verificado: `Servidores-Ativos-2026-10.csv` (e `Servidores-Inativos-2026-10.csv`)
     - Delimitador `;`, CPF já vem mascarado na fonte oficial (`***.XXX.XXX-**`), decimal brasileiro (`10324,74`).
     - Colunas reais: `Nome;CPF;Cargo;OrgaoExercicio;UnidadeExercicio;RegimeTrabalho;CargaHorariaCargo;CargaHorariaServidor;Situacao;ValorBruto`
  2. **Dataset `contratos`** (*Contratos SIGEF/SC*, 4 recursos, última atualização `2026-12-04`):
     - Recurso CSV oficial: `contratos.csv` (com `Dicionário de Dados - Contratos - V1.1.xlsx`).
     - Delimitador `;`, CNPJ de 14 dígitos em `IDCONTRATADO`.
     - Colunas reais: `CDUNIDADEGESTORA;NMUNIDADEGESTORA;CDGESTAO;NMGESTAO;NUCONTRATO;IDCONTRATADO;CONTRATADO;RESUMO;OBJETO;DTINICIO;DTFIM;DTFIMATUAL;DTASSINATURA;SITUACAO;NUPROCESSO;VLORIGINAL;VLATUAL;NUEDITAL;NMBEMPUBLICO;NMREGIMEEXECUCAO;DETIPOCONTRATO;DETIPODOCUMENTOLEGAL;NUDOCU`

---

## 2. Checagem de Branches & Commits Reais (Anti-Duplicação)

Inspeção obrigatória executada (`git branch -a` e `git log --all --oneline -n 30`):

- **Branches verificadas:** `main`, `develop` (35 commits atrás), `feature/US-019-cruzamento-servidores-contratos-dados-sc` (já mergeada na `main`), `feature/US-021-governanca-subagentes-docs-obsidian`.
- **Commits relevantes verificados:** `199ae31` (`feat: adiciona abas de Conflito de Interesses e Conformidade de Contratos SIGEF`), `fcd8770`, `c43e908`.
- **Veredito de unicidade:** Confirmado — não existe nenhuma branch ou commit implementando a coleta real via CKAN para `remuneracao-servidores` nem `contratos`.

---

## 3. Decisão do PO (Triagem Crítica & YAGNI)

- **Decisão:** `PROPOR PLANO DE IMPLEMENTAÇÃO`
- **Justificativa de Valor:** Tira as Abas 6 e 7 do modo demonstração/amostra, habilitando cruzamentos reais entre os 804 sócios QSA dos fornecedores de emendas e a folha oficial de servidores estaduais de SC + contratos reais do SIGEF.
- **Compatibilidade com Invariantes do Vigia Público SC:**
  - **Dados 100% Públicos e Oficiais:** Consumo exclusivo da API CKAN pública de `dados.sc.gov.br` com gravação de `fonte_url` exata do recurso baixado.
  - **Neutralidade Ética & LGPD:** O CSV oficial já traz CPF mascarado (`***.XXX.XXX-**`); jamais armazenar ou inferir CPF completo. Exibir selo de transparência indicando competência/data da coleta e aviso explícito sobre homônimos no cruzamento nominal (`nome_normalizado`).
  - **Testabilidade Offline & Performance:** Respeitar `resolver_usar_rede()` (`PYTEST_CURRENT_TEST` / `VIGIA_USAR_REDE=0` mantém fallback determinístico sem rede). Para manter o SQLite enxuto e o Streamlit rápido (`< 2 s`), implementar **ingestão streaming com filtro inteligente opcional** (indexando todos os servidores em streaming ou filtrando contratos por vigência/ano >= 2024 + CNPJs presentes em `emendas_clean`/`cnpj_cache`, além de permitir carga completa via env `VIGIA_CONTRATOS_APENAS_FORNECEDORES_EMENDAS=0`).
- **Itens Descartados / Adiados (YAGNI):**
  | Item | Decisão | Motivo Objetivo |
  | :--- | :---: | :--- |
  | Download de todos os 115 arquivos históricos mensais de servidores | `Descartado` | Baixar apenas a competência mais recente de `Servidores-Ativos-YYYY-MM.csv` (e opcionalmente inativos) via descoberta dinâmica na API CKAN. |
  | Scraping autenticado de portais sem API aberta | `Descartado` | A API CKAN oficial já disponibiliza CSV estruturado e atualizado diariamente. |

---

## 4. Contrato Técnico (Contract-First)

### 4.1 Módulos & Arquivos Previstos
- **Coleta / Pipeline / Banco:** `dados_sc_loader.py`, `collect_tce.py` (integração no pipeline CLI), `conflict_detector.py` (refino de alerta de homônimo e competência), `contract_auditor.py`, `schema.sql` (metadados de origem/competência em `metadata_coleta` ou colunas opcionais retrocompatíveis).
- **Frontend Streamlit:** `app.py` (exibir badge de origem real vs. referência + data/competência da base oficial nas Abas 6 e 7 + aviso de homônimos na Aba 6).
- **Testes & Documentação:** `tests/test_dados_sc_loader.py`, `tests/test_conflict_detector.py`, `tests/test_contract_auditor.py`, `tests/test_frontend_helpers.py`, `README.md`, `CHANGELOG.md`.

### 4.2 Contrato de Mapeamento de Dados (CKAN → SQLite)
```json
{
  "contract_version": "1.0",
  "ckan_api_base": "https://dados.sc.gov.br/api/3/action/package_show",
  "datasets": {
    "servidores": {
      "package_id": "remuneracao-servidores",
      "resource_selector": "Regex mais recente Servidores-Ativos-YYYY-MM.csv (formato CSV)",
      "delimiter": ";",
      "encoding_fallback": ["utf-8-sig", "latin-1"],
      "column_mapping": {
        "Nome": "nome (+ nome_normalizado)",
        "CPF": "cpf_mascarado (validado como mascarado)",
        "Cargo": "cargo",
        "OrgaoExercicio": "orgao_lotacao",
        "UnidadeExercicio": "municipio_lotacao (extracao do sufixo municipal ou unidade)",
        "Situacao": "situacao_funcional",
        "ValorBruto": "remuneracao_bruta (parse pt-BR 10324,74 -> 10324.74)"
      }
    },
    "contratos": {
      "package_id": "contratos",
      "resource_selector": "Recurso contratos.csv (formato CSV)",
      "delimiter": ";",
      "encoding_fallback": ["utf-8-sig", "latin-1"],
      "column_mapping": {
        "NUCONTRATO": "id_contrato e numero_contrato",
        "DTASSINATURA": "data_assinatura e ano (fallback DTINICIO)",
        "NMUNIDADEGESTORA": "orgao_contratante",
        "CONTRATADO": "fornecedor_nome",
        "IDCONTRATADO": "fornecedor_cnpj (limpar_cnpj -> 14 digitos)",
        "OBJETO": "objeto_contrato (fallback RESUMO)",
        "VLATUAL": "valor_contrato (fallback VLORIGINAL, parse decimal)",
        "SITUACAO": "situacao"
      }
    }
  },
  "offline_fallback": "Determinístico sob PYTEST_CURRENT_TEST ou VIGIA_USAR_REDE=0",
  "ethics_and_lgpd": "CPF estritamente mascarado, linguagem neutra, aviso explícito de homônimos em matching nominal, fonte_url oficial preservada"
}
```

### 4.3 Invariantes Inegociáveis
- Parser tolerante a UTF-8/Latin-1, separador `;` ou `,` e números em padrão brasileiro (`1.234,56`) ou internacional (`1234.56`).
- Coleta com streaming/chunking e timeout explícito (`httpx`), sem carregar dezenas de MB desnecessários em memória durante a UI.
- Execução de `python -m pytest -v` 100% offline e determinística.

---

## 5. Mapa de Subagentes Executores & Tasks Atômicas

Definição explícita dos subagentes que atuarão após aprovação humana (`.agents/rules/subagent_orchestration.md`):

| Task | Subagente Executor | Skill Obrigatória | Escopo Atômico | Dependência | Commit Previsto |
| :---: | :--- | :--- | :--- | :---: | :--- |
| **Task 1** | `data-pipeline-engineer` | `.agents/skills/data-pipeline-engineer/SKILL.md` | Implementar descoberta dinâmica CKAN + parsers streaming de `remuneracao-servidores` e `contratos` em `dados_sc_loader.py` com suporte a `resolver_usar_rede()` e testes unitários/mocks em `tests/test_dados_sc_loader.py`. | — | `feat(data): implementa coleta real CKAN de servidores SC e contratos SIGEF` |
| **Task 2** | `data-pipeline-engineer` | `.agents/skills/data-pipeline-engineer/SKILL.md` | Integrar a atualização no pipeline (`collect_tce.py` / `scheduler.py`), enriquecer metadados de fonte/competência e ajustar filtros de homônimos/performance em `conflict_detector.py` e `contract_auditor.py` com testes. | Task 1 | `feat(audit): integra base real de servidores e contratos nos motores de conflito e conformidade` |
| **Task 3** | `streamlit-ui-engineer` | `.agents/skills/streamlit-ui-engineer/SKILL.md` | Exibir badge de fonte oficial + data/competência dos datasets e aviso de verificação de homônimos nas Abas 6 e 7 de `app.py`, com testes em `tests/test_frontend_helpers.py`. | Task 2 | `feat(ui): exibe procedencia oficial e competencia das bases nas abas 6 e 7` |
| **Task Final** | `qa-auditor` | `.agents/skills/qa-auditor/SKILL.md` | Executar carga real controlada, validar `python -m pytest -v`, checar neutralidade ética/LGPD, ausência de CPFs não mascarados/segredos, atualizar `README.md`, `CHANGELOG.md` e espelho no Obsidian. | Task 3 | `test(qa): homologa coleta real de servidores e contratos SC e atualiza docs` |

---

## 6. Critérios de Aceite (BDD / Gherkin) & Gate `qa-auditor`

### Cenário 1 — Descoberta Dinâmica e Ingestão Real CKAN
- **Dado** que `VIGIA_USAR_REDE=1` e o portal `dados.sc.gov.br` está acessível
- **Quando** `carregar_dados_abertos_sc(usar_rede=True)` for executado
- **Então** o sistema consulta `package_show` para `remuneracao-servidores` e `contratos`, baixa os CSVs mais recentes com delimitador `;`, converte valores monetários pt-BR corretamente e popula `servidores_estaduais` e `contratos_estaduais` com registros reais e `fonte_url` oficial.

### Cenário 2 — Modo Offline / Pytest & Proteção LGPD
- **Dado** que o código executa sob `PYTEST_CURRENT_TEST` ou `VIGIA_USAR_REDE=0`
- **Quando** a suíte de testes roda sem acesso à rede
- **Então** nenhuma requisição HTTP é disparada, os testes passam com dados determinísticos e nenhum CPF completo (11 dígitos sem máscara) é persistido no SQLite ou exibido na UI.

### Checklist Obrigatório do Gate `qa-auditor`
- [x] `python -m pytest -v` com 100% de aprovação offline.
- [x] `tests/test_neutrality_and_terms.py` verde e varredura confirmando CPFs mascarados (`0` CPFs sem máscara) e zero segredos.
- [x] Validação real da carga no SQLite local: **`119.112` servidores ativos reais (`Servidores-Ativos-2026-10.csv`)** e **`820` contratos SIGEF reais (`contratos.csv`, competência `2026-12-04`)**, produzindo **36 casos** na Aba 6 (`11` alta severidade / `25` moderada) e **820 contratos / 5.567 cruzamentos** na Aba 7 (`4` inconsistências temáticas / `330` conformes).
- [x] `README.md`, `CHANGELOG.md` e espelho no Obsidian (`Vigia-Publico\00-INDEX.md`) atualizados.

---

## 7. Limites de Autonomia & Encerramento

- **Entrega concluída:** Todos os contratos *Contract-First* foram implementados pelos subagentes designados, incluindo correção do alinhamento de contrato entre `conflict_detector.py`/`contract_auditor.py` e as Abas 6 e 7 de `app.py`.
