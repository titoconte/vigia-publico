# 🔍 Vigia Público SC

**Monitoramento transparente e auditável de emendas parlamentares estaduais de Santa Catarina para controle social e auditoria cívica.**

> ⚠️ **Aviso Ético Obrigatório:** *Esta ferramenta não substitui a verificação documental nem a apuração oficial. Os alertas gerados apontam padrões estatísticos e cadastrais em dados públicos que merecem verificação, não constituindo prova de irregularidade nem acusação.*

---

## 📌 Descrição do Projeto e Propósito

O **Vigia Público SC** é uma plataforma cívica open source desenvolvida para auxiliar pesquisadores, analistas de controle social e cidadãos de Santa Catarina no acompanhamento da execução das emendas parlamentares estaduais.

A ferramenta automatiza o cruzamento de múltiplas fontes públicas oficiais em tempo real:
1. **Portal da Transparência SC / SIGEF-CIASC e Painel TCE/SC** (índice integral das ~4.290 emendas estaduais impositivas + extratos oficiais com parlamentar/bancada, valor, município, entidade beneficiária, CNPJ do credor, área temática e status de execução).
2. **IBGE (API de Agregados `6579`)** (estimativa populacional oficial dos **295 municípios catarinenses** para cálculo exato do valor *per capita*).
3. **Portal de Dados Abertos SC (CKAN / SEF)** (despesas orçamentárias estaduais e transferências voluntárias).
4. **Receita Federal / BrasilAPI + MinhaReceita + CNPJ.ws** (data real de abertura do CNPJ, natureza jurídica CONCLA, capital social, CNAE principal e CNAEs secundários, UF de sede e quadro societário).
5. **Portal da Transparência do Governo Federal / CGU (`CEIS`, `CNEP` e `CEPIM`)** (cruzamento estritamente PJ — somente CNPJs de 14 dígitos, sem CPFs — contra cadastros oficiais federais de empresas inidôneas/suspensas, punidas pela Lei Anticorrupção e OSCs impedidas, via `cgu_sancoes_loader.py` com `CGU_API_KEY` opcional e fallback offline determinístico).
6. **Portal Nacional de Contratações Públicas — PNCP (`pncp.gov.br/api/consulta/v1/contratos`)** (API pública aberta sem necessidade de token para contratos municipais e estaduais de SC, PJ-only sem CPFs, unificada ao SIGEF na Aba 7 via `pncp_contratos_loader.py`).

---

## ⚖️ Limitações Éticas e Legais

Este projeto segue diretrizes éticas estritas em todas as suas camadas (banco de dados, motor de anomalias, API, frontend e alertas):
- **Apenas Dados Públicos e Oficiais:** Nenhuma informação privada ou obtida fora de portais de transparência é utilizada.
- **Ausência de Juízo de Valor:** Os alertas são classificados exclusivamente como *"padrões que merecem verificação"*, nunca como *"provas de irregularidade"* ou *"indícios de crime"*.
- **Transparência e Auditabilidade:** Cada alerta exibe a memória de cálculo completa (`dados_contexto`), a justificativa textual da regra, o link para a fonte original (`fonte_url`) e uma assinatura criptográfica **SHA-256** (`hash_auditoria`).
- **Conformidade com a LGPD:** O sistema não cria *"scores de corrupção"* de pessoas físicas nem armazena dados pessoais além do estritamente público no exercício da função parlamentar ou empresarial.

---

## 🧠 Motor de Anomalias (8 Regras Auditáveis)

Cada regra em [`anomalies.py`](file:///C:/Users/titoc/OneDrive/Documentos/vigia-publico/anomalies.py) atribui uma pontuação objetiva de **0 a 100** e uma justificativa textual:

1. **Valor Absoluto Alto (`REGRA_1_VALOR_ABSOLUTO_P95`)**: Emenda individual acima do **percentil 95** do conjunto analisado.
2. **Valor Per Capita Alto (`REGRA_2_PER_CAPITA_ACIMA_2DP`)**: `valor_per_capita` acima da **média estadual + 2 desvios padrão**.
3. **Concentração de Fornecedor (`REGRA_3_CONCENTRACAO_FORNECEDOR_80`)**: Parlamentar que destinou **>80%** do seu volume total a um único fornecedor/entidade, com valor absoluto relevante.
4. **Concentração Temporal (`REGRA_4_CONCENTRACAO_TEMPORAL_70`)**: Parlamentar que concentrou **>70%** do valor anual de suas emendas em um único mês.
5. **Beneficiário Recém-Criado (`REGRA_5_CNPJ_RECEM_CRIADO_12M`)**: Entidade beneficiária ou fornecedor com CNPJ aberto há **menos de 12 meses** da data da emenda.
6. **Capital Social Baixo (`REGRA_6_CAPITAL_SOCIAL_BAIXO`)**: Empresa fornecedora com **capital social < R$ 10.000** recebendo emenda de alto valor.
7. **Discrepância Geográfica (`REGRA_7_DISCREPANCIA_GEOGRAFICA_UF`)**: Fornecedor sediado em **outro estado (UF ≠ SC)** recebendo recursos destinados a município catarinense.
8. **Registro Oficial em Sanções CGU (`sancao_cgu_ativa`)**: CNPJ favorecido por emenda ou contratado no SIGEF constante em cadastro oficial federal vigente da CGU (**CEIS**, **CNEP** ou **CEPIM**) — com linguagem neutra, memória de cálculo JSON, `fonte_url` oficial e `hash_auditoria` SHA-256.

---

## 🚀 Como Rodar Localmente (Passo a Passo)

### 1. Pré-requisitos
- **Python 3.11+**
- **Git**

### 2. Clonar o repositório e instalar dependências
```bash
git clone https://github.com/titoconte/vigia-publico.git
cd vigia-publico
pip install -r requirements.txt
cp .env.example .env
```

### 3. Executar o Pipeline de Dados Reais (Coleta → Enriquecimento → ETL → Anomalias)
```bash
# 1. Coleta dados reais do Portal da Transparência SC, IBGE (295 municípios) e Dados Abertos SC em data/raw/
#    (Por padrão detalha 250 emendas prioritárias; defina VIGIA_MAX_EMENDAS=0 para detalhar 100% da base)
python collect_tce.py

# 2. Enriquece CNPJs reais na Receita Federal (BrasilAPI) em data/enriched/
python enrich_cnpj.py

# 3. Normaliza municípios, calcula per capita e gera tabelas limpas/agregadas no banco
python etl.py

# 4. Executa as regras do motor de anomalias (incluindo sanções CGU) e popula a tabela de alertas
python anomalies.py

# 5. Baixa e indexa os datasets oficiais CKAN SC (Servidores Ativos e Contratos SIGEF)
python dados_sc_loader.py

# 6. (Opcional com CGU_API_KEY no .env) Sincroniza sanções oficiais CGU (CEIS/CNEP/CEPIM) somente para CNPJs (PJ)
python cgu_sancoes_loader.py

# 7. Sincroniza contratos municipais e estaduais via API pública do PNCP (sem token, somente PJ)
python pncp_contratos_loader.py
```

### 4. Iniciar a API FastAPI (Backend + Swagger)
```bash
uvicorn main:app --reload --port 8000
```
- **Documentação interativa (Swagger UI):** `http://localhost:8000/docs`
- **Endpoints principais:**
  - `GET /api/emendas` — Lista com filtros (`parlamentar`, `municipio`, `area`, `valor_minimo`)
  - `GET /api/parlamentares` — Lista de parlamentares com totais agregados
  - `GET /api/alertas` — Lista de anomalias detectadas, ordenadas por pontuação
  - `GET /api/alertas/{id}` — Detalhe de um alerta com justificativa e dados de contexto
  - `GET /api/municipios/{codigo}` — Perfil do município (população, total recebido, per capita, emendas, alertas)
  - `POST /api/alertas/{id}/feedback` — Usuário marca alerta como `"útil"` ou `"falso positivo"`
  - `GET /api/sancoes-cgu` — Consulta registros oficiais CGU (CEIS/CNEP/CEPIM) por `cnpj` (apenas PJ), `cadastro` e `apenas_vigentes`, com `metadata` de procedência e aviso ético
  - `GET /api/contratos-pncp` — Consulta contratos municipais/estaduais coletados via API pública do PNCP por `cnpj` (apenas PJ), `codigo_ibge` e `ano`, com `metadata` e aviso ético

### 5. Iniciar o Frontend (Streamlit — 7 Abas + Login Seguro)
```bash
streamlit run app.py
```
O painel abrirá em `http://localhost:8501` protegido por tela de autenticação via cofre `st.secrets` / variáveis de ambiente (`auth.py`) e menu horizontal com **7 abas** em Dark Mode:
1. **🚨 1. Central de Alertas** (ordenado por pontuação, filtros por tipo de autor/bancada/município/regra, alertas `sancao_cgu_ativa`, selo de procedência CGU, memória de cálculo JSON e botões de feedback `"Útil"` / `"Falso Positivo"`)
2. **📊 2. Explorador de Emendas** (filtros por autor, município, área e grupo de CNPJ — *CNPJs de Municípios* vs. *Outros CNPJs* —, coluna neutra `Registro CGU (CEIS/CNEP/CEPIM)`, métricas comparativas, gráficos por grupo e seção expansível de CNAEs principal e secundários)
3. **🏛️ 3. Perfil do Parlamentar** (totais por fase orçamentária, separação entre CNPJs de Municípios e Outros CNPJs, gráfico por município/CPF-CNPJ, seção expansível de CNAEs dos favorecidos e alertas associados)
4. **🏙️ 4. Perfil do Município** (população IBGE, macrorregião, total recebido, valor *per capita*, separação de favorecidos e filtro direto na tabela de emendas destinadas ao município entre *CNPJs de Municípios* e *Outros CNPJs*, consulta expansível de CNAEs e alertas)
5. **🔍 5. Rastreabilidade & Fluxo de Recursos (TCE/SC)** (acompanhamento do ciclo orçamentário Empenhado → Liquidado → Pago com integração TCE/SC e e-Sfinge)
6. **👥 6. Conflito de Interesses (Servidores vs. QSA)** (cruzamento de sócios de fornecedores beneficiários com a base de servidores estaduais de SC, com classificação de severidade e filtro por órgão)
7. **📄 7. Conformidade de Contratos (SIGEF + PNCP)** (auditoria unificada de aderência semântica entre contratos estaduais SIGEF e contratos municipais/estaduais do PNCP, com filtro `SIGEF/SC` vs `PNCP`, selos de procedência e coluna neutra `Registro CGU (CEIS/CNEP/CEPIM)`)

### 6. Arquitetura de Subagentes e Agendamento Semanal
O repositório segue a regra de orquestração em [`.agents/rules/subagent_orchestration.md`](.agents/rules/subagent_orchestration.md), com 7 subagentes especializados (`po-orchestrator`, `data-pipeline-engineer`, `streamlit-ui-engineer`, `devops-alerts-engineer`, `civictech-research-radar`, `ux-ui-auditor` e `qa-auditor`) e duas rotinas semanais agendadas no Windows Task Scheduler via `agy.exe --print`:
- `scripts/install_civictech_research_schedule.ps1` — Radar semanal Global Civic-Tech, Novas Fontes de Dados Públicos, Melhorias Priorizadas & Varredura de Editais/Fomento (toda segunda-feira às 13h12, com handoff automático ao `po-orchestrator`).
- `scripts/install_ux_ui_auditor_schedule.ps1` — Auditoria semanal UX/UI ao vivo (sextas-feiras às 10h00).
- Toda documentação, planos PO e relatórios são espelhados no Segundo Cérebro (`Obsidian\Vigia-Publico\`).

### 7. Executar o Agendador Semanal de Alertas e Bot do Telegram
```bash
# Gera o relatório HTML semanal (Top 10 alertas) imediatamente
python scheduler.py

# Testar resposta do bot do Telegram localmente
python telegram_bot.py
```

### 8. Executar os Testes Automatizados
```bash
python -m pytest -v
```

---

## 🤝 Como Contribuir

Contribuições de auditores cívicos, pesquisadores, analistas de dados e desenvolvedores são muito bem-vindas!

1. Faça um **Fork** do projeto e crie uma branch a partir da `develop` (`git checkout -b feature/minha-melhoria`).
2. Adicione testes unitários em `tests/` cobrindo qualquer nova regra ou endpoint (seguimos **TDD**).
3. Documente todas as funções com docstrings claras e mantenha o compromisso ético de neutralidade textual.
4. Certifique-se de que toda a suíte passa (`pytest -v`) e abra um **Pull Request**.

---

## 📄 Licença

Distribuído sob a licença **MIT**. Consulte o arquivo [`LICENSE`](file:///C:/Users/titoc/OneDrive/Documentos/vigia-publico/LICENSE) para mais informações.
