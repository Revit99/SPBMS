# SPBMS Product Brief

## SPBMS Option A

SPBMS helps a BIM department plan project hours, allocate work, and track actual effort. The POC uses one sample project with a Department Head, a Project Coordinator, and Team Members.

- The Head assigns the PC a planning budget up to contract hours. The PC submits a proposal within that budget and the Head approves it as the project's planning baseline.
- The PC allocates hours to buildings and floors, then assigns activities to declared team members with planned dates, trade, sub-trade, work type, and hours.
- Team Members log hours and completion on their own activities and can review prior entries.
- The Head and PC can see contract hours, approved hours, assigned hours, logged hours, and per-activity progress.
- The API rejects unauthorized actions, assignments outside the declared team, and allocations above their parent budgets.

## Presentation features

- Head and PC have project portfolio reports, a monthly resource view, a five-day staffing projection, a team timesheet, and a monthly review of progress and hours.
- Planning supports building, floor, and service budgets. Activity assignments capture deliverable details and team members can view assignments across projects, log hours and sheets, and review their entries.
- Head reviews additional hours, change orders, and proposed end-date extensions. Time logs cannot exceed 120% of contract hours plus approved additional hours. Approved change orders update contract and planning hours.
- The PC requests closure. The Head confirms client feedback status and uploads both required documents before completing a project.
- Employees submit non-billable time for Head review. Efficiency compares completed assigned hours with logged hours. Head can enter monthly salaries and Head and Management can view project invoices.

Use React, TypeScript, Vite, Chakra UI, FastAPI, PostgreSQL, and Docker Compose. The hosted POC uses seeded demo accounts and HTTPS on a Hostinger VPS. See [the implementation plan](PRPs/spbms-poc-prp.md) for scope and validation.
