# SPBMS

This repository contains the SPBMS Option A POC. Use INITIAL.md as the product definition.

## Stack and conventions

- Default to FastAPI with Python 3.11+, React with TypeScript and Vite, and PostgreSQL with SQLAlchemy and Alembic. Use the choices recorded in INITIAL.md for the product.
- Use JWT and Google OAuth when specified. Hash passwords with bcrypt and load secrets from environment variables. Document variable names and example values in an environment template.
- Use Python type hints and the existing logging conventions. Use async FastAPI handlers with nonblocking I/O. Use typed TypeScript interfaces and avoid any and production console.log calls.
- Use Chakra UI or Tailwind for styling and Framer Motion where appropriate. Keep style rules in the selected UI framework.
- Put backend application code in backend/app and migrations and tests in backend/alembic and backend/tests. Organize frontend/src into components, pages, hooks, services, context, and types as needed.

## Codex workflow

Use the following workflows when requested in chat.

1. **Set up the product.** Use INITIAL.md as the product definition. Record the audience, core modules, models, endpoints, pages, MVP scope, and acceptance criteria from the user's brief. Preserve existing decisions when updating an established product. Record material assumptions and ask only for decisions that block progress.
2. **Generate an implementation plan.** Read INITIAL.md. Write PRPs/<product-slug>-prp.md with the stack, data model, API and UI contracts, dependencies, implementation phases, environment variables, and validation gates.
3. **Implement the plan.** Read the selected PRP and inspect existing code. Establish shared data and API contracts before implementing dependent work. Build the foundation, deliver each module end to end, and validate integration against the acceptance criteria. On resume, inspect the worktree and continue from the first unfinished requirement.

Work directly by default. If the user explicitly requests parallel agents, assign independent work with clear file ownership and verify the combined result.

## Validation

Use the scripts and configuration available in the scaffolded project. Typical checks include Ruff and pytest for the backend, npm lint and type-check scripts from frontend/, and docker compose build from the project root after a Compose file exists. Verify the requested user flows and report any checks blocked by missing services or credentials.
