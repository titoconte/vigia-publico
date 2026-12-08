# Histórico de Alterações (Changelog)

Todas as mudanças notáveis neste projeto serão documentadas neste arquivo.
O formato é baseado em [Keep a Changelog](https://keepachangelog.com/pt-BR/1.0.0/).

## [1.6.0] - 2026-12-08

### 🚀 Novas Funcionalidades (US-025 — Contratos Municipais/Estaduais via PNCP)
- **`[schema.sql]` e `[database.py]`**: Criação da tabela `contratos_pncp` com índices (`fornecedor_cnpj`, `codigo_ibge`, `ano`), migração retrocompatível automática (`garantir_tabela_contratos_pncp`) e consulta auxiliar PJ-only (`carregar_contratos_pncp`).
- **`[pncp_contratos_loader.py]`**: Novo coletor da **API pública de consulta do PNCP** (`https://pncp.gov.br/api/consulta/v1/contratos`, aberta sem token), com janelas `yyyyMMdd`, rejeição estrita de CPFs (LGPD), tratamento de HTTP `204`/`429`, procedência em `metadata_coleta` e fallback offline determinístico sob `PYTEST_CURRENT_TEST` / `VIGIA_USAR_REDE=0`.
- **`[contract_auditor.py]`, `[scheduler.py]` e `[main.py]`**: Unificação de `contratos_estaduais` (`SIGEF`) e `contratos_pncp` (`PNCP`) na auditoria semântica de contratos, integração não-bloqueante no agendador semanal e novo endpoint FastAPI `GET /api/contratos-pncp`.
- **`[app.py]`**: Selo transparente de procedência PNCP (`formatar_selo_procedencia_pncp`) e filtro `Sistema / Origem` (`Todos`, `SIGEF/SC`, `PNCP`) na **Aba 7**, mantendo as 7 abas e a coluna neutra `Registro CGU (CEIS/CNEP/CEPIM)`.
- **`[tests/test_pncp_contratos.py]` e `[tests/test_frontend_helpers.py]`**: Cobertura 100% offline cobrindo `200`, `204`, `429`, descarte de CPFs, unificação SIGEF+PNCP, endpoint `/api/contratos-pncp` e helpers da Aba 7.

## [1.5.0] - 2026-12-08

### 🚀 Novas Funcionalidades (US-024 — Sanções CGU & SQLite WAL)
- **`[schema.sql]` e `[database.py]`**: Criação da tabela `sancoes_cgu` (com índices `idx_sancoes_cgu_cnpj` e `idx_sancoes_cgu_cadastro`), migração retrocompatível automática (`garantir_tabela_sancoes_cgu`), helpers PJ-only (`carregar_sancoes_cgu`, `obter_mapa_sancoes_cgu`, `obter_metadata_coleta`) e ativação segura de **SQLite WAL** (`PRAGMA journal_mode=WAL` + `busy_timeout=5000`) para leitura/escrita concorrente.
- **`[cgu_sancoes_loader.py]`**: Novo coletor oficial da API REST do Portal da Transparência do Governo Federal (`CEIS`, `CNEP` e `CEPIM` via header `chave-api-dados` lido de `CGU_API_KEY`), com rejeição estrita de CPFs de 11 dígitos (somente CNPJs de 14 dígitos — LGPD), registro de procedência em `metadata_coleta` e fallback offline determinístico sob `PYTEST_CURRENT_TEST`, `VIGIA_USAR_REDE=0` ou ausência de chave.
- **`[anomalies.py]`, `[etl.py]`, `[scheduler.py]` e `[main.py]`**: Nova regra auditável neutra `sancao_cgu_ativa` cruzando CNPJs de `emendas_clean` e `contratos_estaduais` contra registros vigentes da CGU (com `fonte_url` oficial e `hash_auditoria` SHA-256), integração não-bloqueante no ETL/scheduler e novo endpoint FastAPI `GET /api/sancoes-cgu`.
- **`[app.py]`**: Exibição de selo transparente de procedência CGU (`metadata_coleta`) e rótulo estritamente neutro `Registro CGU (CEIS/CNEP/CEPIM)` nas Abas 1 (Central de Alertas), 2 (Explorador de Emendas), 5 (Rastreabilidade & Fluxo de Recursos) e 7 (Conformidade de Contratos SIGEF), com congelamento seguro de colunas-chave (`pinned=True`) quando suportado pela versão do Streamlit.
- **`[tests/test_cgu_sancoes.py]` e `[tests/test_frontend_helpers.py]`**: Cobertura automatizada 100% offline validando SQLite WAL, migração, descarte de CPFs, mocks de CEIS/CNEP/CEPIM, fallback sem chave, regra neutra `sancao_cgu_ativa`, endpoint `/api/sancoes-cgu` e helpers/renderização do frontend.

## [1.4.1] - 2026-12-08

### 🏗️ Evolução do Radar Civic-Tech Global, Fomento & Agendamento
- **`.agents/skills/civictech-research-radar/` e `.agents/templates/civictech_research_report_template.md`**: Evolução do subagente `civictech-research-radar` para atuar sobre 5 pilares obrigatórios em relatórios híbridos de 2 camadas: (1) benchmark global de plataformas civic-tech e controle social (Mundo e Brasil), (2) monitoramento de portais de SC e descoberta de novas fontes de dados públicos oficiais (PNCP, CGU/CEIS/CNEP/CEPIM, TSE/LGPD, SICONFI, DOM/SC, DataSUS/INEP), (3) relatório priorizado de melhorias acionáveis (*Quick Wins*, *Médio Prazo* e *Radar Estratégico*), (4) varredura recorrente de editais, chamadas públicas, grants e métodos de fomento ético (FAPESC, FINEP, ENAP, BNDES, OCP, OGP, BID Lab, Mozilla, Google.org, AWS Imagine Grant, MROSC) e (5) evoluções de stack técnica/LGPD — sempre com handoff imediato ao `po-orchestrator` Branch B e proibição estrita de mutação de código/Git.
- **`scripts/install_civictech_research_schedule.ps1` e `scripts/run_civictech_research_agent.ps1`**: Reagendamento da tarefa Windows `VigiaPublico-CivicTech-Research-Radar` para toda **segunda-feira às 13h12** (`Monday`, `13:12`, limite de 30 minutos), aumento do timeout padrão de `agy.exe --print` para `20m` e validação pós-execução obrigatória de `Camada 1`, `Camada 2` e seção de `Editais/Fomento/Grants` no repositório e no espelho Obsidian.
- **`docs/plans/2026-12-08-plano-po-radar-global-melhorias-fomento.md`, `tests/test_subagents_and_governance.py`, `README.md` e Obsidian**: Registro do Plano PO US-023, cobertura automatizada de governança do contrato expandido e do agendamento segunda 13h12, além de sincronização completa no Segundo Cérebro (`Vigia-Publico\` e `00-MASTER-INDEX.md`).

## [1.4.0] - 2026-12-04

### 🚀 Novas Funcionalidades
- **`[dados_sc_loader.py]` e `[schema.sql]`**: Implementada coleta real via API CKAN oficial do Portal de Dados Abertos de Santa Catarina (`dados.sc.gov.br`), descobrindo dinamicamente os CSVs mais recentes de **`remuneracao-servidores`** (`Servidores-Ativos-2026-10.csv` — **119.112 servidores ativos**) e **`contratos`** (`contratos.csv` — **820 contratos SIGEF** de fornecedores de emendas), com parser pt-BR, mascaramento obrigatório LGPD de CPF (`0` CPFs crus) e tabela `metadata_coleta`.
- **`[app.py]`**: Exibição de selo transparente de procedência oficial (`🟢 Base Oficial CKAN SC` vs `🟡 Base de Referência Local`) com competência e contagem nas Abas 6 e 7, exibição de `CPF Mascarado`, filtro `"🟡 Requer Verificação / Genérico"` na Aba 7 e paginação visual Top 50 nos expanders.
- **`[scheduler.py]`**: Integração da atualização de Servidores SC e Contratos SIGEF no ciclo semanal automático.
- **`.agents/skills/devops-alerts-engineer/SKILL.md`**: Adição do 7º subagente especialista cobrindo Deploy (Docker/Railway/Render), CI/CD, `scheduler.py`, `telegram_bot.py` e higiene de segredos.

### 🐛 Correções de Bugs
- **`[conflict_detector.py]` e `[contract_auditor.py]`**: Corrigido desalinhamento de contrato entre os motores analíticos e a interface Streamlit (`app.py`), passando a expor os DataFrames `"conflitos"` e `"contratos"` além das chaves originais (`resumo`, `casos_detalhados`/`auditorias`, `df_agrupado`) e `"metadata_coleta"` — habilitando os **36 cruzamentos reais** na Aba 6 e **820 contratos / 5.567 cruzamentos** na Aba 7.

## [1.3.1] - 2026-12-04

### 🏗️ Governança, Subagentes & Documentação
- **`.agents/` e `scripts/`**: Implantação da Arquitetura Padrão de Subagentes (`subagent_orchestration.md`, `po-orchestrator`, `data-pipeline-engineer`, `streamlit-ui-engineer`, `civictech-research-radar`, `ux-ui-auditor` e `qa-auditor`), templates de relatórios em 2 camadas e agendamento semanal no Windows Task Scheduler (`VigiaPublico-CivicTech-Research-Radar` às quintas 10h00 e `VigiaPublico-UX-UI-Auditor` às sextas 10h00).
- **`docs/plans/2026-12-04-plano-po-coleta-real-servidores-contratos-sc.md`**: Criação do plano *Contract-First* (status `AGUARDANDO APROVAÇÃO`) para substituir a amostra de referência das abas 6 e 7 pela coleta real via API CKAN do `dados.sc.gov.br` (`remuneracao-servidores` e `contratos`).
- **`README.md`, `CHANGELOG.md` e Obsidian**: Atualização da documentação para refletir as 7 abas, login seguro e espelhamento completo no Segundo Cérebro (`Vigia-Publico\00-INDEX.md` + `00-MASTER-INDEX.md`).
- **`tests/test_subagents_and_governance.py`**: Testes automatizados validando integridade dos subagentes, templates, scripts agendados, documentação das 7 abas e contrato do plano PO.

## [1.3.0] - 2026-11-18

### 🚀 Novas Funcionalidades
- **`[dados_sc_loader.py]`, `[conflict_detector.py]` e `[contract_auditor.py]`**: Adição do módulo de carga de dados de SC (sócios QSA em `cnpj_socios`, servidores em `servidores_estaduais` e contratos em `contratos_estaduais`), motor de detecção de potenciais conflitos de interesses (Servidores × QSA) e auditor de conformidade contratual (Objeto do Contrato × CNAEs do fornecedor).
- **`[app.py]`, `[main.py]` e `[schema.sql]`**: Inclusão das abas **6. Conflito de Interesses (Servidores vs. QSA)** e **7. Conformidade de Contratos (SIGEF)** no painel Streamlit, novas tabelas e índices SQLite e suporte na API FastAPI.

## [1.2.1] - 2026-11-13

### 🚀 Novas Funcionalidades
- **`[app.py]`**: Adição de filtro dedicado por grupo de CNPJ (`Todos`, `CNPJs de Municípios` e `Outros CNPJs`) diretamente na tabela **Emendas Destinadas ao Município** da aba **4. Perfil do Município**, acompanhado de função auxiliar `filtrar_emendas_destinadas_municipio`, coluna explícita `grupo_cnpj` posicionada antes do favorecido e resumo instantâneo de quantidade e valor total filtrado.
- **`[tests/test_frontend_helpers.py]`**: Cobertura automatizada em TDD validando a filtragem isolada de `CNPJs de Municípios` vs. `Outros CNPJs` e a renderização do seletor na seção final de emendas municipais.

## [1.2.0] - 2026-11-13

### 🚀 Novas Funcionalidades
- **`[cnpj_validator.py]` e `[schema.sql]`**: Classificação estruturada de favorecidos em dois grupos canônicos (`CNPJ de Município` — Administração Municipal Completa: prefeituras, fundos municipais, câmaras, autarquias e fundações municipais — vs. `Outro CNPJ` — OSCs, associações privadas, empresas, consórcios e órgãos estaduais), além de persistência de `cnaes_secundarios` em `cnpj_cache` com migração automática retrocompatível.
- **`[app.py]`**: Separação visual e analítica entre **CNPJs de Municípios** e **Outros CNPJs** nas abas **2. Explorador de Emendas**, **3. Perfil do Parlamentar** e **4. Perfil do Município**, incluindo cartões comparativos de volume/participação percentual, filtros rápidos de grupo, coluna `Grupo CNPJ` e seções expansíveis (`st.expander` recolhido por padrão) exibindo o **CNAE Principal** e os **CNAEs Secundários** de cada CNPJ favorecido.

### 🔧 Ajustes e Melhorias
- **`[enrich_cnpj.py]`**: Extração padronizada do código e descrição do CNAE principal (`XXXX-X/XX - Descrição`), lista de CNAEs secundários e código oficial de natureza jurídica CONCLA na Receita Federal (`BrasilAPI` com *fallback* imediato em `MinhaReceita` e `publica.cnpj.ws`), além da rotina `sanear_cnpjs_fallback` para atualização cadastral em lote.

### 🐛 Correções de Bugs
- **`[cnpj_validator.py]` e `[enrich_cnpj.py]`**: Correção de falsos positivos de associações privadas cujo nome continha `"DO MUNICIPIO DE ..."` e substituição dos registros legados com CNAE genérico de *fallback* (`4789-0/99 - Comércio e serviços gerais`), aplicando `8411-6/00 - Administração pública em geral` para entes municipais sem retorno externo.

## [1.1.0] - 2026-11-11

### 🚀 Novas Funcionalidades
- **`[collect_tce.py]`**: Integração real com a API oficial do Portal da Transparência SC / SIGEF-CIASC (`emendaparlamentar/exportcsv` e `emendaparlamentar/extratoemenda`), baixando o índice integral de 4.292 emendas estaduais e detalhando extratos oficiais com cache persistente em disco e controle de *rate-limit*.
- **`[collect_tce.py]`**: Coleta real da população estimada de todos os **295 municípios de Santa Catarina** na API de Agregados `6579` do IBGE, além do download real das bases de Despesas do Executivo SC (`despesa/exportcsv`) e Transferências Voluntárias na API CKAN (`dados.sc.gov.br`).
- **`[enrich_cnpj.py]`**: Ativação por padrão do enriquecimento real de CNPJs na Receita Federal via `BrasilAPI` (com *retry/backoff* e *fallback* em `publica.cnpj.ws`), enriquecendo 192 CNPJs reais de entidades e órgãos beneficiários.

### 🔧 Ajustes e Melhorias
- **`[etl.py]` e `[scheduler.py]`**: Propagação automática da UF cadastral oficial da Receita Federal e do modo de rede (`VIGIA_USAR_REDE` / `VIGIA_MAX_EMENDAS`), mantendo execução offline determinística na suíte automatizada Pytest/CI.
- **`[feedback.md]` e `[README.md]`**: Atualização do relatório de verificação manual com alertas reais detectados na base estadual de SC e documentação das novas variáveis de ambiente.

### 🐛 Correções de Bugs
- **`[etl.py]` e `[collect_tce.py]`**: Normalização de localidades de abrangência estadual (`* Santa Catarina` e `Estado de Santa Catarina`) e garantia de unicidade estrita de chaves primárias nas tabelas `agregados_municipio` (`codigo_ibge`) e `agregados_fornecedor` (`fornecedor_cnpj`).

## [1.0.0] - 2026-11-10

### Adicionado
- **Fase 1 (Coleta de Dados):** Scripts `collect_tce.py` (emendas TCE/SC, estimativa populacional IBGE e Dados Abertos SC) e `enrich_cnpj.py` (enriquecimento cadastral de CNPJs com data de abertura, capital social, CNAE e sócios).
- **Fase 2 (Limpeza e Modelagem ETL):** `schema.sql`, `database.py` e `etl.py` com normalização de municípios sem acentos, cálculo de `valor_per_capita`, tabelas limpas (`emendas_clean`) e agregadas (`agregados_parlamentar`, `agregados_municipio`, `agregados_fornecedor`) com índices de performance.
- **Fase 3 (Motor de Anomalias):** `anomalies.py` implementando as 7 regras de detecção (Valor Absoluto P95, Valor Per Capita > Média + 2DP, Concentração de Fornecedor > 80%, Concentração Temporal > 70%, CNPJ Recém-Criado < 12 meses, Capital Social Baixo < R$ 10.000 e Discrepância Geográfica UF ≠ SC) com justificativa ética e hash SHA-256.
- **Fase 4 (API e Backend FastAPI):** `main.py` com documentação automática Swagger e endpoints `/api/emendas`, `/api/parlamentares`, `/api/alertas`, `/api/alertas/{id}`, `/api/municipios/{codigo}` e `POST /api/alertas/{id}/feedback`.
- **Fase 5 (Frontend Streamlit):** `app.py` com 4 páginas interativas (Painel de Alertas, Explorador de Emendas, Perfil do Parlamentar e Perfil do Município) e aviso ético permanente.
- **Fase 6 (Alertas Automáticos):** `scheduler.py` (execução semanal às segundas-feiras 8h, geração de relatório HTML Top 10 e envio SMTP) e `telegram_bot.py` (comandos `/alertas` e `/parlamentar <nome>`).
- **Fases 7 e 8 (Testes, Validação e Deploy):** Suíte completa de testes unitários e de integração em `tests/` (Pytest + HTTPX), validação manual e feedback de jornalistas em `feedback.md`, GitHub Actions CI (`.github/workflows/ci.yml`), `Dockerfile`, `railway.json` e `render.yaml`.
