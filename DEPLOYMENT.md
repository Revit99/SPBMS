# Run SPBMS

## Local POC

1. Copy .env.example to .env.
2. Set POSTGRES_PASSWORD to a random alphanumeric value and SECRET_KEY to at least 32 random characters. Keep BIND_ADDRESS set to 127.0.0.1 for this local demo. Use alphanumeric database passwords because Compose places the value in the database URL.
3. Run `docker compose up --build -d`. The API applies Alembic migrations on startup.
4. Run `docker compose run --rm --build seed python -m app.seed --local-demo` to set up the sample project and accounts.
5. Open http://localhost:8080 and sign in with the shared local password `demo`.

The local seed converts the original demo accounts in place, preserving project data. You can rerun it safely.

The seed also adds Marina Office Campus, Creekside Residential, and Central Transit Hub for the dashboard pie chart.
To publish a new project, sign in as Head and choose **Manage Project → Add project**. Enter its name, contract hours, and dates.
After publishing, select the **Project Coordinator** and assign a planning budget to give that Coordinator access.

| Account | Role |
| --- | --- |
| head@demo.test | Department Head |
| pc@demo.test | Project Coordinator |
| member@demo.test | Team Member |
| reviewer@demo.test | Second team member for assignment checks |
| management@demo.test | Management invoice access |

Sign in as Head and open Manage Project → Project Planning → Actions → Planning. Assign the Coordinator a 110-hour planning budget. Sign in as PC and propose 100 hours. Sign back in as Head and approve the proposal. Open Approvals & team to declare the BIM Team Member for the activity demo. Sign in as PC, allocate 80 hours to a building and 40 hours to a floor, then assign a 20-hour activity to the declared member. Sign in as that member, log 3.5 hours and set completion to 25%. The Head and PC summaries should show 20 assigned hours and 3.5 logged hours. Try a floor over-allocation to verify the validation message.

Use **Project planning** for budgets and assignments. Use **Project requests & team** as Coordinator to submit a change order, end-date extension, additional hours request, or closure. Head reviews them under **Approvals & team**. Upload any change order attachments before the Head reviews the request. Closure requires both files and confirmation of client feedback status. An entry cannot cross the logging limit, so record any remaining hours up to the limit before requesting additional hours.

The efficiency tracker credits each log with the activity's planned hours multiplied by the change in completion percentage, divided by total logged hours for the selected period. The monthly invoice allocates each employee's salary across projects in proportion to that employee's logged project hours for the month. Enter synthetic salaries while testing. Invoice totals use the currency of the entered salaries and exclude any line still missing a salary.

## Free Render demo with Neon

1. Create a free Neon project and copy the connection string from **Connect** with **Connection pooling** off. For `DATABASE_URL`, change only the leading `postgresql://` to `postgresql+psycopg://`. Keep the TLS parameters.
2. Commit and push SPBMS to the GitHub branch Render will deploy. Keep `.env` local.
3. In Render choose **New → Web Service**, connect the GitHub repository and branch, and select **Docker** and the **Free** instance type. Leave **Root Directory** blank, use `./Dockerfile.render` for **Dockerfile Path**, and leave **Docker Command** blank. Set **Health Check Path** to `/api/health`.
4. Under **Environment**, set `DATABASE_URL` to the Neon URL and `SECRET_KEY` to a fresh random secret at least 32 characters long. To seed the hosted demo accounts, set `DEMO_PASSWORD` to a fresh shared demo password between 12 and 72 bytes. The seed runs at startup and preserves existing accounts and project data.
5. Deploy the web service and open its `onrender.com` URL. Sign in with `head@spbms.example` and the hosted demo password. The first request after idle may take about a minute.

This setup runs migrations and serves React and FastAPI from the same container. Use a dedicated demo database with sample data.

## Hostinger VPS

Deploy from an authorized project repository or transfer the working tree to the VPS over SSH. On a VPS with ports 80 and 443 available:

1. Point the chosen domain or subdomain to the VPS.
2. Set SITE_ADDRESS to that hostname, BIND_ADDRESS to 0.0.0.0, HTTP_PORT to 80, and HTTPS_PORT to 443 in the server's .env. Open those ports in the VPS firewall. Use fresh server-side secrets. Caddy issues and renews HTTPS certificates.
3. Set DEMO_PASSWORD to a separate password between 12 and 72 bytes. Start the stack with `docker compose -f compose.yaml -f compose.https.yaml up --build -d`, then run `docker compose run --rm seed`. Hosted accounts use `@spbms.example`. Check `docker compose ps` and open `https://<hostname>/api/health`.
4. Repeat the role workflow over HTTPS and verify that the summary reflects the saved activity and logs.

If the VPS already uses a reverse proxy on ports 80 and 443, integrate the web service with it and use its HTTPS routing. Keep API and database ports internal. Back up the PostgreSQL database before deploying changes to an existing instance.

## Checks

Run the workflow test with `python -m pytest` from backend/ after installing backend requirements, pytest, and httpx. Run `npm run build` in frontend/ after installing dependencies.
