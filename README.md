# SPBMS Option A POC

SPBMS helps a BIM department plan project hours, allocate work, and track actual effort.

Follow the [setup and deployment guide](DEPLOYMENT.md) to run the demo with Docker Compose. The [product brief](INITIAL.md) describes the roles and workflow. The [implementation plan](PRPs/spbms-poc-prp.md) records the validation and hosting goals.

## Reading SPBMS as a C# developer

Start with **Propose planning hours**. In [ProjectPlanning.tsx](frontend/src/components/ProjectPlanning.tsx), the form sends its hours through [ProjectWorkspace.tsx](frontend/src/pages/ProjectWorkspace.tsx) and the [API client](frontend/src/services/api.ts). In [main.py](backend/app/main.py), find the matching `/proposal` route and follow it through validation, saving, and reloading the project.

| Familiar concept | Where to look in SPBMS |
| --- | --- |
| C# record used as a request DTO | [schemas.py](backend/app/schemas.py) defines the incoming data and validation. |
| ASP.NET controller action | [main.py](backend/app/main.py) uses decorators like `@app.post(...)` to connect URLs to Python functions. |
| Entity Framework entity and DbContext | [models.py](backend/app/models.py) defines SQLAlchemy entities. The SQLAlchemy session plays the role of the database context. |
| Revit transaction | SPBMS saves database edits with `db.commit()` and rolls them back when a commit fails. |
| WPF view and view state | React components render from props and state. Updating state causes React to render the affected view again. |

After tracing the proposal, follow the approval and then the building allocation. You will see the same request pattern with different role and budget checks.
