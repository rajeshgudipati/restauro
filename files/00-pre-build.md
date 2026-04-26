# Pre-build — Environment setup & foundation

**Goal:** Get the developer machine, accounts, repositories, and local infrastructure ready so Build 1 can start cleanly on Day 1.

This is not code-writing time. This is "everything needed to write code" time.

---

## 1. Local machine prerequisites

### Hardware & OS
- macOS 13+ / Ubuntu 22.04+ / Windows 11 with WSL2
- 16 GB RAM minimum (32 GB recommended once React Native simulators are running)
- 50 GB free disk

### Core toolchain

| Tool | Version | Why |
|------|---------|-----|
| Git | latest | Source control |
| Docker Desktop | latest | Run Odoo, Postgres, Redis locally |
| Docker Compose | v2+ | Orchestrate local services |
| Python | 3.11+ | FastAPI services, Odoo custom modules |
| `uv` or `pip` + `venv` | latest | Python package management |
| Node.js | 20 LTS | React PWA + React Native tooling |
| `pnpm` | 9+ | Faster, disk-efficient Node package manager |
| PostgreSQL client (`psql`) | 15+ | Direct DB access |
| VS Code (or JetBrains) | latest | IDE with Python + ESLint + Prettier + Tailwind extensions |

### React Native prerequisites
- **macOS required for iOS builds.** Xcode 15+ with command-line tools
- **Android:** Android Studio with SDK 34+, a physical Android tablet or emulator
- `react-native-cli` or use Expo (we'll decide during Build 3)

### Verify installs
```bash
git --version
docker --version && docker compose version
python3 --version
node --version && pnpm --version
psql --version
```

---

## 2. Accounts & API keys to create

Create these **before Build 1 starts**. Some have approval delays.

### Required for Build 1
- [ ] **GitHub** organization or personal account for the Restauro repo
- [ ] **Anthropic Console** → generate a Claude API key ([console.anthropic.com](https://console.anthropic.com))

### Required by Build 2
- [ ] **AWS** (for S3) or **Cloudflare** (for R2) — pick one for file storage; provision the bucket and test upload/download before Build 2 starts
- [ ] **pdfplumber** confirmed as PDF extraction library (no account needed; pip install)

### Required by Build 3
- [ ] **Sysco** and/or **US Foods** EDI/API access — start early, takes weeks; design for CSV fallback
- [ ] **USDA FoodData Central** — free, no key needed; confirm API access during Build 3

### Required by Build 6
- [ ] **Stripe** account → publishable + secret keys (test mode initially; live keys before Build 7 launch)

### Required by Build 7 — start applications NOW (long lead times)
- [ ] **Gusto** partner/developer account — application + review required; **start this at Build 5 at the latest**
- [ ] **Stripe Terminal** reader ordered (BBPOS WisePOS E or Stripe Reader M2) — hardware lead time 1–2 weeks

### Required by Build 8
- [ ] **React Native** toolchain: Xcode 15+ (macOS required for iOS), Android Studio SDK 34+

### Required by Build 10
- [ ] **SendGrid** account → API key + verified sender domain + Inbound Parse configured for `invoices@{restaurantname}.com`
- [ ] **AWS Textract** credentials (fallback for invoice OCR)
- [ ] Gusto partner approval confirmed (applied in Build 7)

### Required by Build 11
- [ ] **Plaid** developer account → client ID + secret (sandbox initially)
- [ ] **Modern Treasury** account for ACH execution (or Stripe Treasury as fallback)
- [ ] **Avalara** or **TaxJar** developer account + tax codes mapped to Odoo product categories

### Required by Build 12 — start applications NOW (long lead times)
- [ ] **Twilio** account → SID + auth token + phone number + **A2P 10DLC registration** (2–4 weeks carrier queue — start at Build 5)
- [ ] **Google Cloud** project → Business Profile API enabled + OAuth credentials
- [ ] **Yelp Fusion API** key
- [ ] **OpenTable** partner access (application + approval; restaurant must be an OpenTable customer — **start at Build 10**)
- [ ] **Resy** partner access (application + approval — **start at Build 10**)

### Required by Build 13
- [ ] **TripAdvisor Content API** access (application required; approval not guaranteed — **start at Build 11**)

### Decision needed before Build 1
- [ ] **Odoo hosting:** self-hosted Community (free, we manage) OR **Odoo.sh** (managed, paid). Default for local dev is self-hosted Docker.
- [ ] **React Native approach:** bare React Native (recommended) vs Expo — decide before Build 8 starts; bare RN required for Stripe Terminal SDK.

---

## 3. Repository structure

Monorepo with 4 top-level apps + shared infrastructure.

```
Restauro/
├── README.md
├── docs/
├── .gitignore
├── .editorconfig
├── docker-compose.yml              ← local dev: Odoo + Postgres + Redis + pgAdmin
├── .env.example                    ← template, committed
├── .env                            ← real secrets, NEVER committed
│
├── odoo/
│   ├── addons/
│   │   └── restauro_core/          ← custom Odoo module, created in Build 1
│   ├── config/
│   │   └── odoo.conf
│   └── Dockerfile
│
├── backend/                        ← FastAPI services (Build 2 onwards)
│   ├── pyproject.toml
│   ├── src/
│   │   └── restauro_api/
│   └── tests/
│
├── web/                            ← React PWA management dashboard (Build 2 onwards)
│   ├── package.json
│   ├── src/
│   └── public/
│
├── mobile/                         ← React Native POS + KDS (Build 3 onwards)
│   ├── package.json
│   ├── src/
│   ├── ios/
│   └── android/
│
└── infra/
    ├── terraform/                  ← production IaC (Build 4+)
    └── scripts/                    ← helper shell scripts
```

### Initialize the repo
```bash
cd ~/projects  # or wherever you keep code
# Restauro folder already exists — cd into it
cd Restauro
git init
git branch -M main
git add .
git commit -m "chore: initial project skeleton"
# Create remote on GitHub, then:
git remote add origin git@github.com:<org>/restauro.git
git push -u origin main
```

### Branching strategy
- `main` — always deployable
- `develop` — integration branch
- `feature/<build-N>-<short-desc>` — one branch per feature or build milestone
- PRs into `develop`, merged to `main` on release

---

## 4. Local infrastructure (Docker Compose)

Create `docker-compose.yml` at the project root with these services. This is the bedrock that Build 1 will depend on.

**Services to include:**
- `db` — PostgreSQL 15, with a named volume for persistence
- `odoo` — Odoo 17 (official image), mounting `./odoo/addons` as a volume so custom modules are live-editable
- `redis` — Redis 7 for caching and Celery queues
- `pgadmin` — optional, for DB inspection during development

**Ports (suggested):**
- Odoo: `8069`
- Postgres: `5432`
- Redis: `6379`
- pgAdmin: `5050`

**Environment variables** (put real values in `.env`, not `docker-compose.yml`):
```
POSTGRES_USER=odoo
POSTGRES_PASSWORD=<generate a strong password>
POSTGRES_DB=postgres
ODOO_MASTER_PASSWORD=<generate a strong password>
ANTHROPIC_API_KEY=<your key from console.anthropic.com>
```

### Smoke test
```bash
docker compose up -d
# wait ~30s for Odoo to initialize
open http://localhost:8069
# create a new database named "restauro_dev" via Odoo's setup wizard
```

---

## 5. Coding standards & conventions

Agree up-front so every build follows the same rules.

### Python (Odoo modules + FastAPI)
- Formatter: **Ruff** (replaces Black + isort + flake8)
- Type hints required on all FastAPI endpoints and service functions
- Test runner: **pytest** with `pytest-asyncio`
- Coverage target: 80% on FastAPI services

### JavaScript/TypeScript (web + mobile)
- Language: **TypeScript** strict mode everywhere
- Formatter: **Prettier**
- Linter: **ESLint** with `@typescript-eslint` + `eslint-plugin-react`
- Test runner: **Vitest** (web) and **Jest** (mobile)
- Component library: **shadcn/ui** (web); we'll decide mobile during Build 3

### Commit messages
Conventional Commits: `feat:`, `fix:`, `chore:`, `docs:`, `refactor:`, `test:`

### Secrets management
- Never commit `.env`
- Use `.env.example` as the template, committed
- Production secrets via cloud secret manager (AWS Secrets Manager / GCP Secret Manager / Doppler)

---

## 6. Pre-build checklist

Tick these off before Build 1 begins.

- [ ] All core toolchain installed and version-verified
- [ ] GitHub repo created, skeleton pushed to `main`
- [ ] Docker Compose stack boots cleanly with `docker compose up -d`
- [ ] Odoo setup wizard accessible at `http://localhost:8069`
- [ ] `restauro_dev` database created in Odoo
- [ ] Admin user created in Odoo with a strong password
- [ ] Anthropic API key generated and stored in `.env`
- [ ] `.env.example` committed; `.env` in `.gitignore`
- [ ] Ruff + Prettier + ESLint configs committed at root
- [ ] Team has read the README and all 13 build docs
- [ ] Odoo hosting decision made (self-hosted vs Odoo.sh)
- [ ] React Native decision made (Expo vs bare) — must be confirmed before Build 8 starts; bare RN required for Stripe Terminal
- [ ] Time estimate and team assignments for Build 1 agreed

---

## 7. Out of scope for pre-build

- Any actual feature code — this is environment only
- Production infrastructure (handled in Build 4's deployment spike)
- CI/CD pipelines (add at end of Build 1 once there's something to test)

---

**Next:** Once every checkbox above is green, proceed to `01-build-core-foundation.md`.
