Execute a auditoria semanal ao vivo do subagente `ux-ui-auditor` para o painel **Vigia Público SC** (URL padrão `http://localhost:8501`, ou a URL informada acima), seguindo estritamente `.agents/skills/ux-ui-auditor/SKILL.md` e `.agents/templates/ux_ui_audit_report_template.md`.

### Foco exclusivo (UX/UI)
1. Hierarquia visual do Painel de Inteligência (Dark Mode), cartões de métricas e clareza das 7 abas horizontais.
2. Heurísticas de Nielsen, aviso ético obrigatório, ergonomia de filtros (`CNPJs de Municípios` vs `Outros CNPJs`, bancada, severidade, órgão), expanders de CNAEs e feedback nos cartões de alerta.
3. Contraste WCAG AA em fundo escuro, legibilidade de tabelas/gráficos, formatação de valores monetários (`R$`) e densidade de informação.
4. Responsividade e ausência de cortes/overflow nos viewports **`1440x900`**, **`1280x720`** e **`390x844`**.

### Entregáveis obrigatórios
1. Salvar auditoria híbrida em 2 camadas (PT-BR) em:
   - `docs/research/ux-ui-audit/<DATA>-ux-ui-audit.md`
   - `C:\Users\titoc\OneDrive\Documentos\obsidian\Vigia-Publico\03-Auditorias-UX-UI\<DATA>-ux-ui-audit.md`
2. Atualizar `docs/research/ux-ui-audit/INDEX.md` e `C:\Users\titoc\OneDrive\Documentos\obsidian\Vigia-Publico\00-INDEX.md`.
3. **Handoff obrigatório imediato:** Acionar `.agents/skills/po-orchestrator/SKILL.md` (Branch B — Post-Report Triage), inspecionar `git branch -a` e `git log --all --oneline -n 30`, aplicar filtro YAGNI e, se justificado, gerar `docs/plans/<DATA>-plano-po-<slug>.md` com status `AGUARDANDO APROVAÇÃO` (definindo subagentes executores) + espelho em `C:\Users\titoc\OneDrive\Documentos\obsidian\Vigia-Publico\04-Planos-PO\`.

### Restrições invioláveis
- **NUNCA** alterar código-fonte da aplicação (`app.py`, `auth.py`, etc.).
- **NUNCA** executar `git add`, `git commit` ou `git push`.
- **NUNCA** gravar senhas ou tokens nos relatórios; se a URL alvo estiver offline ou protegida sem acesso disponível, registrar a indisponibilidade com honestidade sem inventar evidências.
