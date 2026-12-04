Execute a rodada semanal do subagente `civictech-research-radar` para o projeto **Vigia Público SC** (`C:\Users\titoc\OneDrive\Documentos\vigia-publico`), seguindo estritamente `.agents/skills/civictech-research-radar/SKILL.md` e `.agents/templates/civictech_research_report_template.md`.

### Escopo obrigatório da pesquisa
1. Atualizações em portais e APIs oficiais de Santa Catarina: Portal da Transparência SC / SIGEF-CIASC, TCE/SC (Emendas e e-Sfinge) e CKAN `dados.sc.gov.br` (emendas, servidores, contratos, transferências e licitações).
2. Evoluções em bases públicas de enriquecimento cadastral e cruzamento: Receita Federal / BrasilAPI / MinhaReceita / CNPJ.ws, CEIS/CNEP (CGU) e IBGE.
3. Metodologias open source de controle social e auditoria cívica (OCDS, Querido Diário, análise de conflitos QSA × servidores, detecção estatística neutra em conformidade com a LGPD).
4. Boas práticas e novidades da stack (Streamlit, FastAPI, SQLite, Python ETL) relevantes para o painel.

### Entregáveis obrigatórios
1. Salvar relatório híbrido em 2 camadas (PT-BR) em:
   - `docs/research/civictech-radar/<DATA>-civictech-radar.md`
   - `C:\Users\titoc\OneDrive\Documentos\obsidian\Vigia-Publico\02-Pesquisas\<DATA>-civictech-radar.md`
2. Atualizar `docs/research/civictech-radar/INDEX.md` e `C:\Users\titoc\OneDrive\Documentos\obsidian\Vigia-Publico\00-INDEX.md`.
3. **Handoff obrigatório imediato:** Acionar `.agents/skills/po-orchestrator/SKILL.md` (Branch B — Post-Report Triage), inspecionar `git branch -a` e `git log --all --oneline -n 30`, aplicar filtro YAGNI e, se justificado, gerar `docs/plans/<DATA>-plano-po-<slug>.md` com status `AGUARDANDO APROVAÇÃO` (definindo subagentes executores) + espelho em `C:\Users\titoc\OneDrive\Documentos\obsidian\Vigia-Publico\04-Planos-PO\`.

### Restrições invioláveis
- **NUNCA** alterar código-fonte da aplicação (`*.py`, `schema.sql`, `data/`).
- **NUNCA** executar `git add`, `git commit` ou `git push`.
- **NUNCA** gravar segredos, tokens ou CPFs completos nos relatórios.
- Citar apenas URLs e novidades reais verificadas nesta execução.
