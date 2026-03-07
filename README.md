# KözpénzGráf

Gráf-alapú közpénz-átláthatósági és kockázatelemző platform. Nyilvános adatokból
(közbeszerzések, cégadatok, EU pályázatok) interaktív gráfon mutatja meg a közpénzek
útját, és automatikusan jelöli a kockázatos mintázatokat.

## Tech stack

| Réteg | Technológia |
|---|---|
| Backend API | FastAPI + SQLAlchemy (async) + PostgreSQL 16 |
| Adatbetöltés | Apache Airflow + asyncpg |
| Adattransformáció | dbt-core |
| Keresőmotor | Elasticsearch 8 |
| Frontend | React 18 + TypeScript + Vite + Cytoscape.js |
| Stílusok | Tailwind CSS |
| Infrastruktúra | Docker Compose |
| CI/CD | GitHub Actions |

## Lokális futtatás

### Előfeltételek
- Docker 24+ és Docker Compose v2
- Node.js 20+ (frontend fejlesztéshez)
- Python 3.11+ (backend fejlesztéshez)

### Gyors indítás

```bash
# Klónozd a repót
git clone https://github.com/extraistvanszabo-max/KozpenzGraf.git
cd KozpenzGraf

# Környezeti változók beállítása
cp .env.example .env
# Szerkeszd a .env fájlt a helyi beállításokkal

# Indítsd el az összes service-t
docker compose up -d

# Adatbázis migráció futtatása
docker compose exec backend alembic upgrade head
```

A szolgáltatások elérhetők:
- **Frontend**: http://localhost:5173
- **Backend API**: http://localhost:8000
- **API docs**: http://localhost:8000/docs
- **Elasticsearch**: http://localhost:9200

## Fejlesztési útmutató

### Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

# Adatbázis migráció
alembic upgrade head

# Szerver indítása (hot reload)
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# Tesztek futtatása
pytest tests/ -v
```

### Frontend

```bash
cd frontend
npm install

# Dev szerver indítása
npm run dev

# Type check
npm run typecheck

# Lint
npm run lint
```

### Ingestion (Airflow)

```bash
cd ingestion
pip install -e "."

# Airflow inicializálás (standalone mód fejlesztéshez)
airflow standalone

# DAG-ok ellenőrzése
airflow dags list
airflow dags trigger ekr_ingestion_dag
```

### dbt transzformációk

```bash
cd dbt_project
pip install dbt-postgres

# Kapcsolat tesztelése
dbt debug

# Modellek futtatása
dbt run

# Tesztek futtatása
dbt test
```

## Architektúra

```mermaid
graph TD
    EKR[EKR API<br/>Közbeszerzési Hatóság] -->|Airflow DAG| ING[Ingestion Service]
    ING -->|validate + load| PG[(PostgreSQL 16)]
    PG -->|dbt transform| MART[dbt marts<br/>graph edges + profiles]
    MART --> PG
    PG -->|async queries| API[FastAPI Backend]
    API -->|REST JSON| FE[React Frontend<br/>Cytoscape.js]
    PG -.->|future: full-text search| ES[(Elasticsearch 8)]

    subgraph "Backend Services"
        API
        PG
        ES
    end

    subgraph "Data Pipeline"
        EKR
        ING
        MART
    end

    subgraph "Presentation"
        FE
    end
```

### Adatmodell (gráf)

```mermaid
graph LR
    I[Institution] -->|pays_contract| C[Company]
    P[Person] -->|owns| C
    C -->|subcontracts| C2[Company]
    T[Tender] -->|results_in| CN[Contract]
    FS[FundingSource] -->|funds| T
```

## MVP-0 Fázis scope (4 hét)

- [x] Projekt alapstruktúra
- [ ] EKR connector mock implementáció
- [ ] PostgreSQL séma + Alembic migráció
- [ ] FastAPI alapvégpontok
- [ ] React + Cytoscape.js gráf megjelenítés
- [ ] Docker Compose stack
- [ ] CI pipeline

## License

MIT License — © 2024 KözpénzGráf Contributors
