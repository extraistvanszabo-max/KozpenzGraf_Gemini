# KözpénzGráf — Docker Compose parancsok
# Használat: make <parancs>

.PHONY: up down start stop restart logs status \
        up-db down-db start-db stop-db \
        up-backend down-backend start-backend stop-backend \
        up-frontend down-frontend start-frontend stop-frontend \
        up-es down-es start-es stop-es

# =============================================================================
# Teljes stack
# =============================================================================

up:
	docker compose up -d

down:
	docker compose down

restart:
	docker compose restart

status:
	docker compose ps

logs:
	docker compose logs -f

# =============================================================================
# Adatbázis (PostgreSQL)
# =============================================================================

up-db:
	docker compose up -d db

down-db:
	docker compose stop db

start-db:
	docker compose start db

stop-db:
	docker compose stop db

logs-db:
	docker compose logs -f db

# =============================================================================
# Backend (FastAPI)
# =============================================================================

up-backend:
	docker compose up -d backend

down-backend:
	docker compose stop backend

start-backend:
	docker compose start backend

stop-backend:
	docker compose stop backend

logs-backend:
	docker compose logs -f backend

# =============================================================================
# Frontend (React + Vite)
# =============================================================================

up-frontend:
	docker compose up -d frontend

down-frontend:
	docker compose stop frontend

start-frontend:
	docker compose start frontend

stop-frontend:
	docker compose stop frontend

logs-frontend:
	docker compose logs -f frontend

# =============================================================================
# Elasticsearch
# =============================================================================

up-es:
	docker compose up -d elasticsearch

down-es:
	docker compose stop elasticsearch

start-es:
	docker compose start elasticsearch

stop-es:
	docker compose stop elasticsearch

logs-es:
	docker compose logs -f elasticsearch

# =============================================================================
# Build
# =============================================================================

build:
	docker compose build

build-backend:
	docker compose build backend

build-frontend:
	docker compose build frontend
