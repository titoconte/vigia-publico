# Relatório Semanal — Global Civic-Tech, Dados Públicos & Fomento Radar — 2026-12-08

- **Agente:** `civictech-research-radar`
- **Projeto:** Vigia Público SC (Monitoramento Auditável de Emendas e Dados Públicos de SC)
- **Janela analisada:** Rodada inaugural sob demanda — consolidação 2025/2026 (referência `2026-12-08`)
- **Agendamento:** Toda segunda-feira às 13h12 (`12 13 * * 1` — Windows Task Scheduler + `agy.exe`)
- **Espelho Obsidian:** `C:\Users\titoc\OneDrive\Documentos\obsidian\Vigia-Publico\02-Pesquisas\2026-12-08-civictech-radar.md`

---

## Camada 1 — Resumo Executivo (Evolução Global, Novas Fontes & Fomento)

Esta rodada inaugural do **`civictech-research-radar`** consolidou o benchmark global de plataformas de controle social e compras públicas (Open Contracting/OCDS, OpenTender.eu, Red Flags/K-Monitor, DOZORRO, OpenOwnership/BODS, OCCRP Aleph, mySociety e o ecossistema brasileiro da OKBR — Serenata de Amor/Jarbas, Querido Diário e DadosJusBr), mapeou novas APIs oficiais integráveis ao Vigia Público SC e realizou a primeira varredura estruturada de editais, prêmios, grants e métodos de fomento ético.

O achado de maior retorno imediato para o produto é que o Vigia Público SC já cobre com excelência a camada estadual de SC (emendas SIGEF/TCE-SC, 295 municípios IBGE, Receita Federal/CNAEs, 119k servidores CKAN SC e 820 contratos SIGEF), mas ainda não cruza os CNPJs de fornecedores e OSCs beneficiárias contra os **cadastros oficiais de sanções e impedimentos da CGU (`CEIS`, `CNEP` e `CEPIM`)** nem contra contratações municipais no **PNCP**. No eixo de fomento, o **AWS Open Data Sponsorship Program** (fluxo contínuo com ciclos trimestrais de avaliação) destaca-se como oportunidade imediata para hospedagem gratuita de datasets públicos sanitizados em formato aberto (Parquet/CC-BY), enquanto os ciclos 2027 da **FAPESC**, **FINEP/ENAP**, **Prêmio Cláudio Weber Abramo** e **Mozilla Incubator** devem entrar em calendário ativo de preparação.

### Top 3 Destaques da Semana
1. **Melhoria de Produto Prioritária (Benchmark / Dados):** Cruzar CNPJs favorecidos e fornecedores de contratos do Vigia Público SC com os cadastros federais **CEIS, CNEP e CEPIM (CGU)** — padrão adotado por plataformas globais de *red flags* como OpenTender.eu e Red Flags/K-Monitor — gerando sinais objetivos de verificação prévia (Quick Win aprovado na triagem PO como `US-024`).
2. **Nova Fonte / Cruzamento Público Promissor:** **API de Consulta Pública do PNCP** (`pncp.gov.br/api/consulta/v1/contratos`, aberta e sem necessidade de autenticação) combinada ao **Querido Diário / DOM-SC** para ampliar a cobertura de contratos estaduais (Aba 7) para contratações dos 295 municípios catarinenses no médio prazo.
3. **Oportunidade de Edital / Grant / Fomento em Destaque:** **AWS Open Data Sponsorship Program** (fluxo contínuo, avaliação trimestral Jan/Abr/Jul/Out, cobre armazenamento S3 + tráfego público por 2 anos renováveis) + preparação antecipada para os editais **FAPESC/CIASC (GovTech/IA)**, **FINEP Subvenção Econômica** e **ciclo 2027 do Prêmio Cláudio Weber Abramo (OKBR/Abraji/Transparência Brasil)**.

---

## Camada 2 — Anexo Técnico Acionável

### 1. Benchmark Global de Plataformas Civic-Tech & Controle Social (Mundo e Brasil)

| Plataforma / Projeto | País / Região | Funcionalidade / Técnica Observada | Como Adaptar ao Vigia Público SC (Neutro / LGPD) | Fonte (URL) |
| :--- | :--- | :--- | :--- | :--- |
| **Open Contracting / OCDS** | Global | Padrão JSON estruturado cobrindo todo o ciclo de contratações (planejamento, licitação, adjudicação, contrato e aditivos) com catálogo aberto de *red flags* procedimentais. | Padronizar metadados da Aba 7 (Contratos SIGEF/PNCP) com chaves compatíveis com OCDS (ex.: vigência, aditivos, modalidade) e exportar JSON/CSV auditável. | https://www.open-contracting.org |
| **OpenTender.eu (GTI)** | União Europeia | Agrega milhões de licitações (TED + portais nacionais) e calcula indicadores objetivos de integridade e concentração de fornecedores (*single-bidder*, concentração por órgão). | Exibir indicador objetivo de concentração por órgão contratante e recorrência de fornecedor na Aba 5 (Alertas) e Aba 7 (Contratos), sempre em linguagem estatística neutra. | https://www.govtransparency.eu |
| **Red Flags (K-Monitor)** | Hungria / UE | Sistema automatizado de detecção precoce de sinais de risco procedimental (prazos curtos, exigências restritivas, aditivos frequentes, vínculos cadastrais). | Incorporar verificação automática de sanções oficiais (CEIS/CNEP/CEPIM) e alertas de aditivos/recorrência contratual com explicação transparente da regra e `hash_auditoria`. | https://www.redflags.eu |
| **DOZORRO / ProZorro** | Ucrânia | Ecossistema cívico sobre portal oficial de compras que permite a cidadãos e observatórios registrar validações e acompanhar revisões de contratos. | Evoluir o botão já existente de feedback de alertas (`alertas_feedback`: útil / falso positivo) para histórico auditável de revisões comunitárias/observatórios sociais. | https://www.open-contracting.org |
| **OpenOwnership / BODS** | Global | Padrão estruturado (JSON) para mapear cadeias de propriedade societária (*beneficial ownership*) e conectar empresas a sócios/controladores. | Expandir `cnpj_socios` para identificar grupos econômicos com sócios em comum entre múltiplos fornecedores de emendas (sempre mascarando CPFs e sem juízo acusatório). | https://www.openownership.org |
| **OCCRP Aleph** | Global | Plataforma de busca unificada e cruzamento de entidades entre registros empresariais, contratos e diários oficiais. | Implementar busca global rápida de CNPJ/Razão Social/Parlamentar/Município sobre SQLite FTS5 unificando Emendas, Alertas, QSA e Contratos. | https://www.occrp.org |
| **mySociety** | Reino Unido / Global | Ferramentas cívicas abertas e pesquisas sobre interoperabilidade de registros societários, compras abertas e participação cidadã. | Adotar foco em clareza explicativa ("por que este dado merece verificação?") e links diretos para fontes oficiais em todas as telas do painel. | https://www.mysociety.org |
| **Operação Serenata de Amor / Jarbas (OKBR)** | Brasil | Separação clara entre motor estatístico de triagem (Rosie) e interface web amigável de inspeção de evidências (Jarbas), permitindo validação humana caso a caso. | Reforçar no Vigia Público SC a ficha auditável de cada alerta com link direto ao extrato oficial SIGEF/TCE-SC e status de validação pelo revisor. | https://ok.org.br |
| **Querido Diário (OKBR)** | Brasil (inclui municípios de SC) | API pública (`api.queridodiario.ok.org.br`) que libera texto pesquisável de diários oficiais municipais para rastrear licitações, nomeações e extratos de contratos. | Cruzar CNPJs favorecidos por emendas municipais em SC com menções em diários oficiais municipais (licitações, dispensas e termos de fomento). | https://queridodiario.ok.org.br |
| **DadosJusBr** | Brasil | Padronização nacional de remunerações públicas heterogêneas com selos claros de completude e procedência dos dados. | Manter e expandir o selo de procedência oficial (`metadata_coleta`, já adotado nas Abas 6 e 7) para todas as fontes do sistema (incluindo CGU e PNCP). | https://ok.org.br |

### 2. Portais Oficiais de SC & Novas Fontes de Dados Públicos Possíveis

| Fonte / Dataset / API | Abrangência (SC / BR) | Atualização ou Novo Cruzamento Possível | Impacto nas Abas / Motor de Auditoria | Fonte (URL) |
| :--- | :--- | :--- | :--- | :--- |
| **Portal da Transparência CGU — API de Sanções (`CEIS`, `CNEP`, `CEPIM`)** | Federal (impacta fornecedores e OSCs em SC) | API REST oficial com Swagger (`GET /api-de-dados/ceis`, `/cnep`, `/cepim`, usando `chave-api-dados` gratuita por cadastro de e-mail) + downloads CSV oficiais. | **Alto impacto imediato:** cruza `fornecedor_cnpj` de `emendas_clean` e `contratos_estaduais` contra empresas inidôneas/punidas e OSCs impedidas; nova regra em `anomalies.py` e selo nas Abas 2, 5 e 7. | https://api.portaldatransparencia.gov.br/swagger-ui/index.html |
| **PNCP — API de Consulta Pública (`/v1/contratos`, `/v1/contratacoes/publicacao`, `/v1/atas`)** | Nacional (União, Estado de SC e 295 municípios de SC) | API pública aberta **sem necessidade de credenciais/token** com Swagger oficial; centraliza licitações, atas e contratos sob a Nova Lei de Licitações. | Amplia a Aba 7 (hoje restrita a contratos estaduais SIGEF) para contratações municipais de SC vinculadas a CNPJs favorecidos por emendas. | https://pncp.gov.br/api/consulta/swagger-ui/index.html |
| **Portal de Dados Abertos SC (`dados.sc.gov.br` — CKAN)** | Santa Catarina | Plataforma CKAN ativa já integrada no Vigia (`remuneracao-servidores` e `contratos`); permite monitorar novos recursos mensais e datasets adicionais de convênios/licitações. | Manter monitoramento contínuo da competência dos CSVs via `metadata_coleta` e prospectar datasets CKAN de convênios/transferências voluntárias. | https://dados.sc.gov.br |
| **Querido Diário (`api.queridodiario.ok.org.br`) & DOM/SC (FECAM)** | Municípios de SC | Consulta programática a atos oficiais municipais (decretos, dispensas de licitação, extratos contratuais e nomeações em prefeituras catarinenses). | Permite contextualizar a execução local de emendas transferidas a prefeituras e fundos municipais de SC. | https://api.queridodiario.ok.org.br · https://www.diariomunicipal.sc.gov.br |
| **SICONFI — API do Tesouro Nacional (`apidatalake.tesouro.gov.br`)** | Nacional / 295 municípios de SC | API REST sem *captcha* retornando JSON de RREO, RGF, DCA e Matriz de Saldos Contábeis dos municípios. | Enriquece a Aba 4 (Perfil do Município) com contexto fiscal (receita corrente líquida e peso relativo das emendas no orçamento municipal). | https://apidatalake.tesouro.gov.br/docs/siconfi/ |
| **Portal de Dados Abertos do TSE (`DivulgaCandContas`)** | Nacional / SC | Bases estruturadas (CSV/JSON) de candidaturas, bens declarados e prestação de contas eleitorais. | **Radar estratégico (alta sensibilidade LGPD):** requer estudo jurídico/ético prévio antes de qualquer cruzamento com fornecedores PJ, vedado uso de CPFs crus de pessoas físicas. | https://dadosabertos.tse.jus.br |

### 3. Varredura de Editais, Grants & Métodos de Fomento (SC, Brasil & Internacional)

#### 3.1 Editais, Chamadas Públicas, Prêmios & Grants Monitorados

| Programa / Edital / Fundo | Origem (SC / BR / Global) | Elegibilidade (PF / PJ / OSC / Acad.) | Valor / Benefício | Status & Prazo | Aderência ao Vigia Público SC | Fonte (URL) |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **AWS Open Data Sponsorship Program** | Global | PJ, OSC, Acad., Iniciativas de Dados Abertos | Custeio de armazenamento Amazon S3 + tráfego público (egress) por **2 anos renováveis** + listagem no Registry of Open Data on AWS | **Fluxo Contínuo** (avaliação trimestral: Jan, Abr, Jul, Out) | **Alta** — publicar snapshots sanitizados e abertos (Parquet, licença CC0/CC-BY) de emendas e indicadores públicos de SC. | https://aws.amazon.com/opendata/open-data-sponsorship-program/ · https://pages.awscloud.com/open-data-sponsorship-program.html |
| **FAPESC — Chamadas Públicas GovTech / IA / Subvenção (ex.: FAPESC/CIASC e Impulsiona SC)** | Santa Catarina (SC) | Pesquisadores/Bolsistas (Acad.), MPMEs/Startups catarinenses (PJ) | Bolsas de pesquisa aplicada em IA/dados e subvenção econômica não reembolsável (variável por edital) | **Encerrado — monitorar próximo ciclo** (ciclo 2026 do Edital FAPESC/CIASC nº 22/2026 e Impulsiona SC II encerrados; novos editais publicados em fluxo periódico no SIGFAPESC) | **Muito Alta** — alinhado a IA, arquitetura de dados e transparência estadual em SC; ideal via parceria com UFSC/UDESC ou PJ catarinense. | https://fapesc.sc.gov.br |
| **FINEP / FNDCT (Subvenção Econômica, Tecnova/Centelha SC e IA para Desafios Públicos c/ ENAP)** | Brasil (Federal / SC) | MPMEs/Startups (PJ) e ICTs parceiras | Recursos não reembolsáveis de subvenção econômica (valores definidos por chamada pública) | **Previsto / Monitorar chamadas ativas** no portal FINEP (chamadas temáticas contínuas ao longo do ano) | **Alta** — forte sinergia se o projeto estruturar braço GovTech/analytics de dados abertos via CNPJ catarinense. | https://www.finep.gov.br |
| **Mozilla Foundation — Grantmaking / Incubator (incl. Democracy x AI / Data Futures)** | Global | OSCs, pesquisadores, coletivos e projetos open-source de interesse público | Grants e bolsas de incubação para projetos de IA confiável, dados abertos e democracia | **Monitorar abertura de coortes** (chamadas periódicas no portal oficial de Grantmaking) | **Muito Alta** — aderência direta à proposta aberta, auditável e eticamente neutra do Vigia Público SC. | https://www.mozillafoundation.org/en/what-we-do/grantmaking/incubator/ |
| **Open Contracting Partnership — Lift Program** | Global / América Latina | Governos subnacionais em parceria com sociedade civil/OSCs | Assistência técnica intensiva, mentoria e aceleração de reformas de compras abertas (OCDS) | **Monitorar próximo ciclo** (chamadas periódicas para equipes governo + sociedade civil) | **Média-Alta** — aplicável em aliança com TCE/SC, CGE/SC ou Observatórios Sociais de SC. | https://lift.open-contracting.org |
| **Prêmio Cláudio Weber Abramo de Jornalismo de Dados (OKBR / Abraji / Transparência Brasil)** | Brasil | Jornalistas, equipes de dados, projetos cívicos e veículos | Reconhecimento nacional de referência + visibilidade institucional na Coda.Br | **Encerrado — monitorar próximo ciclo** (8ª edição premiada em nov/2026; janela da 9ª edição prevista para 2027) | **Muito Alta** — excelente vitrine para legitimar a metodologia aberta e atrair parceiros/financiadores em 2027. | https://ok.org.br |
| **Concurso Inovação no Setor Público (ENAP)** | Brasil | Equipes de servidores públicos (parceria possível com órgão público de SC) | Selo nacional de inovação pública (incluiu categoria *IA para o Bem Público* no 30º concurso em 2026) | **Encerrado — monitorar próximo ciclo** (30º Concurso premiado em nov/2026; 31º ciclo previsto para 2027) | **Média** — elegível mediante cooperação técnica com órgão público (ex.: CGE/SC, TCE/SC ou município catarinense). | https://www.enap.gov.br |
| **Concurso de Boas Práticas da Rede Nacional de Ouvidorias (CGU / Renouv)** | Brasil | Ouvidorias públicas federais, estaduais e municipais | Reconhecimento nacional de práticas proativas com uso estratégico de dados | **Encerrado — monitorar próximo ciclo** (IX Concurso teve inscrições até set/2026; acompanhar ciclo 2027) | **Média** — caminho indireto via adoção do Vigia Público SC por ouvidorias municipais catarinenses. | https://www.gov.br/cgu |

#### 3.2 Métodos de Fomento & Modelos de Sustentabilidade Ética
Para garantir sustentabilidade financeira **sem comprometer a independência e a neutralidade editorial/técnica** do Vigia Público SC, recomendam-se 4 trilhas complementares:
1. **Infraestrutura de Dados Abertos Subsidiada (Curto Prazo):** Preparar exportação automatizada em **Parquet + dicionário de dados + licença CC-BY/CC0** dos dados públicos sanitizados de SC e submeter ao **AWS Open Data Sponsorship Program** na próxima janela trimestral (janeiro/abril), reduzindo custo de hospedagem e ganhando projeção internacional.
2. **Parceria Institucional com OSCs / Observatórios Sociais de SC (MROSC — Lei 13.019/2014) e Universidades (UFSC / UDESC):** Muitos grants internacionais (Mozilla, OCP Lift, Luminate) e termos de fomento nacionais exigem proponente constituído como OSC sem fins lucrativos ou ICT/Universidade. Estabelecer parceria técnica formal com a rede **Observatório Social do Brasil em Santa Catarina (OSB/SC)** ou laboratório de dados da **UFSC/UDESC** destrava elegibilidade a editais FAPESC, CNPq e fundos filantrópicos sem descaracterizar o código aberto.
3. **Subvenção Econômica GovTech (PJ / Startup — FINEP & FAPESC):** Caso o projeto evolua para um braço tecnológico (modelo *open-core*), o motor de auditoria pública permanece 100% aberto e gratuito para cidadãos/imprensa, enquanto serviços de integração de dados públicos, painéis customizados para câmaras/prefeituras ou consultoria de conformidade (sempre vedado financiamento por parlamentares ou fornecedores auditados — **cláusula explícita anti-conflito de interesses**) sustentam a operação.
4. **Financiamento Comunitário Transparente (GitHub Sponsors / Open Collective):** Publicação de página pública de governança e prestação de contas de apoiadores com regra explícita de recusa a doações de partidos políticos, gabinetes parlamentares ou empresas fornecedoras presentes na base monitorada.

### 4. Evoluções da Stack Técnica & Conformidade LGPD/Ética (Streamlit, FastAPI, SQLite, Python ETL)

- **Streamlit 1.41–1.45+ (Performance e UX em Tabelas Analíticas):** Recursos estáveis disponíveis para adoção gradual incluem **congelamento de colunas (*column freezing*)** e reordenação interativa em `st.dataframe` (1.41/1.42), componente nativo `st.badge` e renderização mais ágil via React 18 `createRoot` (1.44), além de suporte opcional a `st.login()`/`st.logout()` (OIDC) caso o projeto evolua além do login por `st.secrets`.
- **SQLite em Modo WAL + FTS5:** Ativar `PRAGMA journal_mode=WAL;` em `database.py` reduz risco de `database is locked` sob recargas concorrentes do Streamlit e execuções do `scheduler.py`. O uso da extensão nativa **FTS5** do SQLite viabiliza busca textual instantânea sobre objetos contratuais (Aba 7) e razões sociais sem infraestrutura externa adicional.
- **Conformidade LGPD & Neutralidade Ética:** Ao incorporar bases federais como CEIS/CNEP/CEPIM, manter estritamente: (a) chave `CGU_API_KEY` fora do Git (`.env` / `st.secrets`), (b) foco em **CNPJ (pessoas jurídicas)** — nunca exibir CPFs crus de pessoas físicas sancionadas ou doadores, e (c) texto estritamente factual ("Consta registro no cadastro oficial CGU — verificar vigência e abrangência da sanção"), jamais linguagem condenatória.

### 5. Relatório Priorizado de Melhorias a Serem Implementadas (Triagem `po-orchestrator`)

#### Quick Wins (Alto Impacto / Baixo Esforço)
1. **Integração Oficial de Sanções CGU (`CEIS`, `CNEP` e `CEPIM`) + Nova Regra Auditável de Alerta (`US-024`)**
   - *Problema resolvido:* Detecta automaticamente quando um CNPJ favorecido por emenda ou contratado no SIGEF consta em cadastros oficiais de empresas inidôneas/suspensas (CEIS), punidas pela Lei Anticorrupção (CNEP) ou OSCs impedidas (CEPIM).
   - *Referência:* OpenTender.eu, Red Flags/K-Monitor e API oficial do Portal da Transparência CGU.
   - *Camadas:* Coleta/ETL (`cgu_sancoes_loader.py`), Banco (`schema.sql`: tabela `sancoes_cgu`), Motor de Regras (`anomalies.py` / `database.py`) e UI (`app.py`: selo nas Abas 2, 5 e 7).
   - *Subagentes sugeridos:* `data-pipeline-engineer` → `streamlit-ui-engineer` → `qa-auditor`.
2. **Habilitação de SQLite WAL (`PRAGMA journal_mode=WAL`) + Congelamento de Colunas Principais em `st.dataframe`**
   - *Problema resolvido:* Elimina contenção de escrita durante atualizações semanais concorrentes e melhora leitura horizontal de tabelas largas nas Abas 2, 6 e 7.
   - *Camadas:* `database.py` e `app.py`.
   - *Subagentes sugeridos:* `data-pipeline-engineer` e `streamlit-ui-engineer`.

#### Médio Prazo (Alto Impacto / Esforço Moderado)
1. **Ingestão de Contratos Municipais de SC via API Pública do PNCP (`/api/consulta/v1/contratos`)**
   - *Problema resolvido:* Estende a auditoria contratual da Aba 7 (hoje limitada a contratos estaduais SIGEF) para contratações das 295 prefeituras catarinenses, sem exigir token de API.
   - *Subagentes sugeridos:* `data-pipeline-engineer` → `streamlit-ui-engineer` → `qa-auditor`.
2. **Cruzamento de Emendas Municipais com Atos do Querido Diário (`api.queridodiario.ok.org.br`) / DOM-SC**
   - *Problema resolvido:* Permite rastrear publicações de dispensas de licitação, extratos de contratos e termos de fomento publicados nos diários oficiais dos municípios de SC.
   - *Subagentes sugeridos:* `data-pipeline-engineer` → `streamlit-ui-engineer` → `qa-auditor`.
3. **Contexto Fiscal Municipal via API SICONFI (Tesouro Nacional) na Aba 4**
   - *Problema resolvido:* Mostra o peso relativo das emendas recebidas frente à receita/despesa anual do município de SC.
   - *Subagentes sugeridos:* `data-pipeline-engineer` → `streamlit-ui-engineer` → `qa-auditor`.

#### Radar Estratégico (Evolução Futura & Captação)
1. **Grafo de Grupos Econômicos via QSA (`cnpj_socios`, inspirado em OpenOwnership/BODS)** — identificar múltiplos fornecedores distintos com sócios em comum recebendo emendas do mesmo parlamentar (CPFs mascarados, linguagem estritamente estatística).
2. **Exportação Aberta em Parquet + Dicionário de Dados (CC-BY/CC0) para Submissão ao AWS Open Data Sponsorship Program** — habilita hospedagem gratuita na AWS por 2 anos e cria base pública reutilizável por jornalistas e pesquisadores.
3. **Busca Unificada Global via SQLite FTS5 (inspirada no OCCRP Aleph)** — pesquisa instantânea por CNPJ, empresa, parlamentar, município ou objeto contratual em todas as 7 abas.
4. **Estudo Ético/LGPD para Eventual Integração com Dados Abertos do TSE (`DivulgaCandContas`)** — condicionado a parecer prévio de privacidade e neutralidade.

### 6. Encaminhamento Obrigatório ao `po-orchestrator`

- **Status do handoff:** `CONCLUÍDO (Triagem PO Branch B executada em 2026-12-08 — sem mutação de código-fonte ou Git)`
- **Plano gerado / Justificativa PO:** `docs/plans/2026-12-08-plano-po-sancoes-cgu-ceis-cnep-cepim.md` *(Status: `AGUARDANDO APROVAÇÃO` — espelho em `C:\Users\titoc\OneDrive\Documentos\obsidian\Vigia-Publico\04-Planos-PO\2026-12-08-plano-po-sancoes-cgu-ceis-cnep-cepim.md`)*
