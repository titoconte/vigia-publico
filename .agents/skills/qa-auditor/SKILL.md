---
name: qa-auditor
description: Mandatory final QA gate for Vigia Público SC. Validates full pytest suite, ethical neutrality/LGPD compliance, zero leaked secrets, documentation sync (README/CHANGELOG), and Obsidian mirror integrity.
---

# QA & Civic-Ethics Auditor — Vigia Público SC

## Mandatory Final Gate Checklist

Run before closing any code or governance task:

1. **Automated Test Suite:** Execute `python -m pytest -v` and confirm 100% pass rate (offline deterministic, zero collection errors, zero skipped critical checks).
2. **Ethical Neutrality & LGPD Audit:** Verify `tests/test_neutrality_and_terms.py` passes and inspect changed texts to ensure zero accusatory terms or unmasked personal CPFs.
3. **Secrets & Repo Hygiene:** Confirm `.env` and `.streamlit/secrets.toml` are untracked/ignored, no hardcoded tokens/passwords exist in diffs, and `git status` has no unintended dirty files.
4. **Documentation & Mirror Sync:** Confirm `README.md`, `CHANGELOG.md`, `docs/plans/` and the Obsidian mirror (`C:\Users\titoc\OneDrive\Documentos\obsidian\Vigia-Publico\` + `00-INDEX.md`) reflect the delivered work.
5. **Atomic Commits:** Verify each logical task has its own clear commit on the published feature branch.
