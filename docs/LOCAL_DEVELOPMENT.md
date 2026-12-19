# Local development

## Prerequisites
- Docker Engine and Docker Compose v2
- Git
- Optional: Node.js 22 and Python 3.12 for running services outside containers

## Start the stack
```bash
git clone https://github.com/mithuns1986/kubernetes-real-world-project-deploy.git
cd kubernetes-real-world-project-deploy
cp .env.example .env
# Change POSTGRES_PASSWORD and DATABASE_URL in .env to the same local-only value.
docker compose up --build
```
Open the UI at http://localhost:8080 and API documentation at http://localhost:8000/docs.

## Validate
```bash
curl -fsS http://localhost:8000/health/live
curl -fsS http://localhost:8000/health/ready
curl -fsS http://localhost:8000/api/orders
```

Create an order:
```bash
curl -X POST http://localhost:8000/api/orders \
  -H 'Content-Type: application/json' \
  -d '{"customer_name":"Mithun Demo","item_name":"SRE lab","quantity":1,"amount":999.00}'
```
Stop with `docker compose down`. To delete the local database volume too, use `docker compose down -v` (destructive).

## Troubleshooting
- `docker compose ps`: check service health.
- `docker compose logs -f api`: inspect API logs.
- `docker compose logs -f db`: inspect PostgreSQL logs.
- If the API cannot connect, verify `DATABASE_URL` host is `db` inside Compose, not `localhost`.
- If the UI cannot reach the API, check `VITE_API_BASE_URL`. The browser must be able to resolve that URL.
