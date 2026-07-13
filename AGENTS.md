# Blogger Distiller Agent Guidance

- Prefer Chinese for user-facing documentation and messages when the user writes in Chinese.
- The code repository is the source of truth for code, tests, schemas, CLI behavior, and Agent Skills.
- The Project Hub at `/Users/leq/everydayDo/everydayDo/03_Projects/蒸馏博主项目` is the source of truth for decisions, plans, execution logs, and repository links.
- Never edit the legacy Qoder workspace. Treat it as a read-only migration source.
- Use test-first changes: add a failing test, observe the failure, implement the smallest change, then run the focused and full offline suites.
- Keep platform semantics in platform adapters and network/tool behavior in provider adapters.
- Store creator-specific results in Profile Packs, never in a creator-specific Skill.
- Never persist API keys, cookies, signed URLs, or tokens in the repository, Profile Packs, logs, fixtures, or Hub.
- Do not run live platform tests unless the user explicitly authorizes the network scope and credentials are present in the process environment.
- Do not push GitHub, delete legacy files, or alter real credentials without explicit confirmation.
