# Regra de Orquestração via `po-orchestrator` & Subagentes — Vigia Público SC

Esta regra é **obrigatória e inegociável** para todas as tarefas desenvolvidas no repositório **Vigia Público SC** (monitoramento transparente e auditável de emendas parlamentares, conflitos de interesses e conformidade contratual de Santa Catarina).

---

## 1. Princípio Central

1. **Definição Obrigatória pelo `po-orchestrator`:**
   - Toda nova tarefa (feature, coleta de dados reais, nova regra de auditoria, evolução de interface Streamlit, endpoint FastAPI, pesquisa cívica ou auditoria UX/UI) **começa pela leitura e aplicação de `.agents/skills/po-orchestrator/SKILL.md`**.
   - Cabe ao **`po-orchestrator`** fechar o escopo, o contrato *Contract-First*, os critérios de aceite (*Definition of Done*), a branch Git (`feature/US-XXX-<slug>` ou `fix/<slug>`, publicada no GitHub) e a quebra em **tasks atômicas por domínio**.

2. **Execução Delegada aos Subagentes Especializados:**
   - Após a definição pelo `po-orchestrator`, cada task é delegada ao subagente especialista correspondente (carregando sua `SKILL.md` em `.agents/skills/<subagente>/SKILL.md`), em paralelo quando as frentes forem independentes.
   - Evitar edição concorrente do mesmo arquivo por dois subagentes; respeitar dependências sequenciais (ex.: schema/loader → motor de análise/API → UI Streamlit → Gate QA).

3. **Invariantes Inegociáveis do Vigia Público SC:**
   - **Apenas Dados Públicos Oficiais:** toda ingestão deriva exclusivamente de portais oficiais (Portal da Transparência SC / SIGEF-CIASC, TCE/SC / e-Sfinge, Dados Abertos SC `dados.sc.gov.br`, IBGE, Receita Federal / BrasilAPI / MinhaReceita / CNPJ.ws).
   - **Neutralidade Ética & LGPD:** os alertas apontam *padrões estatísticos e cadastrais que merecem verificação* — nunca acusações, juízos de valor ou "scores de corrupção" de pessoas físicas. Todo alerta mantém justificativa, `fonte_url` e `hash_auditoria` SHA-256.
   - **Testabilidade Offline & Segurança:** a suíte `pytest` roda 100% offline/determinística (`PYTEST_CURRENT_TEST`), sem segredos em código, logs, relatórios ou Obsidian (`.streamlit/secrets.toml` e `.env` nunca entram no Git).

---

## 2. Roteamento Obrigatório de Subagentes

| Domínio da Task | Subagente / Skill Obrigatória | Escopo de Execução |
| :--- | :--- | :--- |
| **Definição, Contrato & Triagem PO** | `po-orchestrator` (`.agents/skills/po-orchestrator/SKILL.md`) | Escopo, contrato *Contract-First*, YAGNI, quebra em tasks, branch Git, triagem pós-pesquisa/UX e espelhamento no Obsidian. |
| **Coleta, ETL, Auditoria & API Backend** | `data-pipeline-engineer` (`.agents/skills/data-pipeline-engineer/SKILL.md`) | `collect_tce.py`, `dados_sc_loader.py`, `enrich_cnpj.py`, `cnpj_validator.py`, `etl.py`, `anomalies.py`, `conflict_detector.py`, `contract_auditor.py`, `fund_tracker.py`, `schema.sql`, `database.py` e `main.py`. |
| **Painel Streamlit, Auth & Visualização** | `streamlit-ui-engineer` (`.agents/skills/streamlit-ui-engineer/SKILL.md`) | `app.py`, `auth.py`, 7 abas analíticas, Dark Mode de inteligência, filtros de grupo CNPJ/CNAEs, `st.cache_data` e ergonomia visual. |
| **Deploy, CI/CD, Scheduler & Telegram** | `devops-alerts-engineer` (`.agents/skills/devops-alerts-engineer/SKILL.md`) | `Dockerfile`, `railway.json`, `render.yaml`, `.github/workflows/ci.yml`, `scheduler.py`, `telegram_bot.py`, `.env.example`, `.streamlit/secrets.toml.example` e `scripts/*.ps1`. |
| **Pesquisa Semanal Global Civic-Tech, Dados & Fomento** | `civictech-research-radar` (`.agents/skills/civictech-research-radar/SKILL.md`) | Radar semanal (**segundas 13h12**) de benchmark global de plataformas civic-tech, novas fontes de dados públicos (SC/BR), relatório priorizado de melhorias acionáveis e varredura de editais, grants e métodos de fomento. |
| **Auditoria UX/UI ao Vivo** | `ux-ui-auditor` (`.agents/skills/ux-ui-auditor/SKILL.md`) | Auditoria semanal (sextas 10h00) **exclusivamente em UX/UI** no painel Streamlit ao vivo (`http://localhost:8501` ou ambiente configurado): 7 abas, Heurísticas de Nielsen, contraste WCAG AA no Dark Mode, densidade e responsividade. |
| **Homologação, Testes & Ética** | `qa-auditor` (`.agents/skills/qa-auditor/SKILL.md`) | **Gate final obrigatório** antes de encerrar qualquer tarefa de código: `pytest` completo, auditoria de neutralidade ética/LGPD, varredura de segredos, `README.md`, `CHANGELOG.md` e espelho no Obsidian. |

---

## 3. Protocolo Operacional Padrão

1. **Entrada:** Receber a demanda do usuário ou gatilho pós-relatório.
2. **Definição (`po-orchestrator`):**
   - Ler `.agents/skills/po-orchestrator/SKILL.md` e inspecionar branches/commits (`git branch -a`, `git log --all --oneline -n 30`).
   - Definir arquivos impactados, contrato de entrada/saída, branch Git publicada e plano de delegação.
3. **Execução Delegada:**
   - Despachar frentes para `data-pipeline-engineer`, `streamlit-ui-engineer`, `civictech-research-radar` ou `ux-ui-auditor` com contrato fechado e critérios verificáveis.
4. **Gate Final (`qa-auditor`):**
   - Rodar `python -m pytest -v`, validar neutralidade ética/LGPD, ausência de segredos e coerência documental.
5. **Fechamento (`po-orchestrator`):**
   - Confirmar commits atômicos por task, publicação da branch e espelhamento da documentação em `C:\Users\titoc\OneDrive\Documentos\obsidian\Vigia-Publico\`.

---

## 4. Fluxo Encadeado Pós-Pesquisa e Pós-Auditoria UX/UI (Handoff Automático)

```mermaid
flowchart LR
    Radar["civictech-research-radar<br/>(Segunda 13h12 / sob demanda)"] --> SaveReport["Relatorio em 2 Camadas<br/>(Melhorias + Fomento / Repo + Obsidian)"]
    UxAudit["ux-ui-auditor<br/>(Sexta 10h00 / sob demanda)"] --> SaveReport
    SaveReport --> POTriage["po-orchestrator<br/>(Relatorios + git branch -a / git log -n 30 + YAGNI)"]
    POTriage -->|Justifica implementacao| Plan["Plano de Implementacao<br/>docs/plans/YYYY-MM-DD-plano-po-slug.md<br/>(AGUARDANDO APROVACAO + Obsidian)"]
    POTriage -->|Nao justifica nesta rodada| NoPlan["Justificativa objetiva de nao criacao"]
    Plan --> HumanApproval["Aprovacao Humana<br/>(So entao abre branch e despacha subagentes)"]
```

- **Entradas obrigatórias do `po-orchestrator` no handoff:** relatório recém-salvo + índices `docs/research/civictech-radar/INDEX.md` e `docs/research/ux-ui-audit/INDEX.md` + inspeção real do repositório (`git branch -a` e `git log --all --oneline -n 30`).
- **Saída quando aprovado pelo filtro YAGNI:** plano baseado em `.agents/templates/po_implementation_plan_template.md`, salvo em `docs/plans/YYYY-MM-DD-plano-po-<slug>.md` com status `AGUARDANDO APROVAÇÃO` e espelhado em `C:\Users\titoc\OneDrive\Documentos\obsidian\Vigia-Publico\04-Planos-PO\` (referenciado em `00-INDEX.md`), especificando contrato *Contract-First*, critérios de aceite e exatamente quais subagentes atuarão (`data-pipeline-engineer`, `streamlit-ui-engineer`, `qa-auditor`).
- **Restrição inviolável nas rodadas agendadas:** o handoff encerra na entrega do plano (`AGUARDANDO APROVAÇÃO`) ou na justificativa de não criação — **nunca** altera código-fonte nem executa `git add`, `git commit` ou `git push` automaticamente.

---

## 5. Exceções Permitidas

- Consultas puramente informativas ou leituras sem modificação de arquivos.
- Execução direta solicitada explicitamente pelo usuário naquela mensagem.
