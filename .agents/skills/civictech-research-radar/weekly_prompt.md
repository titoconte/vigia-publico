Execute a rodada semanal do subagente `civictech-research-radar` para o projeto **Vigia Público SC** (`C:\Users\titoc\OneDrive\Documentos\vigia-publico`), seguindo estritamente `.agents/skills/civictech-research-radar/SKILL.md` e `.agents/templates/civictech_research_report_template.md`.

### Escopo obrigatório da pesquisa (5 Pilares)
1. **Benchmark Global de Plataformas Civic-Tech & Controle Social (Mundo e Brasil):**
   - Pesquisar novidades, funcionalidades, visualizações, regras de auditoria e fluxos de investigação em plataformas ao redor do mundo (ex.: USAspending.gov, OpenSecrets, FollowTheMoney, TheyWorkForYou/mySociety, OpenTender.eu/Digiwhist, Red Flags/K-Monitor, ProZorro/DOZORRO, Observatorio Fiscal/ChileCompra, Transparencia Presupuestaria México, OpenOwnership/BODS, OCCRP Aleph, Open Contracting Partnership/OCDS) e no Brasil (Operação Serenata de Amor/Jarbas, Querido Diário, DadosJusBr, Transparência Brasil, Observatório Social do Brasil).
   - Identificar o que pode ser adaptado para elevar o nível do Vigia Público SC mantendo neutralidade ética e LGPD.
2. **Portais Oficiais de SC & Novas Fontes de Dados Públicos Possíveis:**
   - Monitorar atualizações em Portal da Transparência SC / SIGEF-CIASC, TCE/SC (Emendas e e-Sfinge), CKAN `dados.sc.gov.br` (emendas, servidores, contratos, transferências e licitações), IBGE e Receita Federal/BrasilAPI/MinhaReceita/CNPJ.ws.
   - Prospectar **novas bases públicas integráveis** para enriquecer a plataforma: PNCP (Portal Nacional de Contratações Públicas), Portal da Transparência Federal/CGU (CEIS, CNEP, CEPIM, Transferegov/Emendas Federais em SC), TSE (DivulgaCandContas em conformidade com LGPD), SICONFI (Tesouro Nacional), Diários Oficiais Municipais de SC (DOM/SC / Querido Diário), Compras.gov.br e bases setoriais oficiais (DataSUS/CNES, INEP/FNDE).
3. **Varredura de Editais, Grants & Métodos de Fomento (SC, Brasil e Internacional):**
   - Pesquisar ativamente editais abertos, em fluxo contínuo ou previstos para projetos civic-tech, dados abertos, transparência pública, IA cívica e govtech: FAPESC, FINEP/FNDCT, CNPq, ENAP (Desafios Públicos / Prêmio Inovação), BNDES, CGI.br/NIC.br, Open Knowledge Brasil, Transparência Brasil, Instituto Betty e Jacob Lafer, Prêmios CGU/TCE-SC/CNMP, além de grants internacionais (Open Contracting Partnership, OGP, BID Lab, Luminate, Mozilla Foundation, Knight Foundation, Google.org, AWS Imagine Grant / Open Data Sponsorship, GitHub Sponsors / Open Collective).
   - Mapear **métodos de fomento e sustentabilidade ética** (subvenção não reembolsável, MROSC via OSC/parceria universitária UFSC/UDESC, patrocínio ESG com cláusula anti-conflito de interesses, parcerias com Observatórios Sociais e modelo open-core).
   - Informar apenas oportunidades reais verificadas na web nesta rodada, com status real (`Aberto`, `Fluxo Contínuo`, `Previsto`, `Encerrado — monitorar próximo ciclo`), elegibilidade, valor/benefício, prazo e URL oficial.
4. **Relatório Priorizado de Melhorias a Serem Implementadas:**
   - Consolidar melhorias concretas em **Quick Wins**, **Médio Prazo** e **Radar Estratégico**, explicitando camada impactada, valor para controle social e subagente executor (`data-pipeline-engineer`, `streamlit-ui-engineer`, `devops-alerts-engineer`).
5. **Stack Técnica & Conformidade Ética/LGPD:**
   - Boas práticas e novidades da stack (Streamlit, FastAPI, SQLite/FTS/WAL, Python ETL) e LGPD aplicada a dados públicos.

### Entregáveis obrigatórios
1. Salvar relatório híbrido em 2 camadas (PT-BR) em:
   - `docs/research/civictech-radar/<DATA>-civictech-radar.md`
   - `C:\Users\titoc\OneDrive\Documentos\obsidian\Vigia-Publico\02-Pesquisas\<DATA>-civictech-radar.md`
2. Atualizar `docs/research/civictech-radar/INDEX.md`, `C:\Users\titoc\OneDrive\Documentos\obsidian\Vigia-Publico\02-Pesquisas\INDEX.md` e `C:\Users\titoc\OneDrive\Documentos\obsidian\Vigia-Publico\00-INDEX.md`.
3. **Handoff obrigatório imediato:** Acionar `.agents/skills/po-orchestrator/SKILL.md` (Branch B — Post-Report Triage), inspecionar `git branch -a` e `git log --all --oneline -n 30`, aplicar filtro YAGNI e, se justificado, gerar `docs/plans/<DATA>-plano-po-<slug>.md` com status `AGUARDANDO APROVAÇÃO` (definindo subagentes executores) + espelho em `C:\Users\titoc\OneDrive\Documentos\obsidian\Vigia-Publico\04-Planos-PO\`.

### Restrições invioláveis
- **NUNCA** alterar código-fonte da aplicação (`*.py`, `schema.sql`, `data/`).
- **NUNCA** executar `git add`, `git commit` ou `git push`.
- **NUNCA** gravar segredos, tokens ou CPFs completos nos relatórios.
- Citar apenas URLs, editais, prazos e novidades reais verificadas nesta execução.
