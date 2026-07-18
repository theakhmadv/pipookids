# PipooKids

Ko'p bog'cha (multi-tenant) SaaS platforma — bog'cha ma'muriyati, tarbiyachilar va ota-onalar uchun.

To'liq arxitektura: [docs/pipookids-arxitektura.md](docs/pipookids-arxitektura.md)

## Struktura

- `frontend/` — Next.js (admin panel + ota-ona portali)
- `backend/` — FastAPI (API, modullar, worker)
- `docker-compose.yml` — lokal dev muhiti (PostgreSQL + Redis)

## Lokal ishga tushirish

```bash
docker compose up -d
```
