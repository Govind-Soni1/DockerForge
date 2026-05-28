# 🐳 DockerForge — AI-Powered Dockerfile Generator

> An agentic AI application that clones any public GitHub repository, analyzes its codebase, generates an optimized Dockerfile, builds and validates it with automatic error-fixing retry logic, and verifies the container runs successfully — all autonomously.

---

## 📋 Table of Contents

- [Architecture](#-architecture)
- [Features](#-features)
- [Tech Stack](#-tech-stack)
- [Quick Start](#-quick-start)
- [Windows / WSL2 Setup](#-windows--wsl2-setup)
- [Environment Variables](#-environment-variables)
- [API Documentation](#-api-documentation)
- [LLM Provider](#-llm-provider)
- [Pipeline Workflow](#-pipeline-workflow)
- [Project Structure](#-project-structure)
- [Testing](#-testing)
- [Security](#-security-considerations)
- [Known Limitations](#-known-limitations)
- [Future Improvements](#-future-improvements)

---

## 🏗 Architecture

```mermaid
graph TB
    subgraph Frontend ["Frontend (Next.js 14)"]
        UI[Web UI]
        SSE[SSE Client]
    end

    subgraph Backend ["Backend (FastAPI)"]
        API[REST API + SSE]
        JM[Job Manager]
        FE[Forge Engine]
        RA[Repo Analyzer]
        AG[AI Generator]
        DS[Docker Service]
        EP[Error Parser]
        PD[Port Discovery]
    end

    subgraph External ["External Services"]
        GH[GitHub]
        OAI[OpenAI GPT-4o]
        DK[Docker Daemon]
    end

    UI -->|POST /api/forge| API
    SSE -->|GET /api/stream/job_id| API
    API --> JM
    JM --> FE
    FE --> RA
    FE --> AG
    FE --> DS
    FE --> EP
    FE --> PD
    RA -->|git clone| GH
    AG -->|Generate/Fix| OAI
    DS -->|build/run| DK
```

### Data Flow

```mermaid
sequenceDiagram
    participant U as User
    participant F as Frontend
    participant A as API
    participant E as ForgeEngine
    participant AI as GPT-4o
    participant D as Docker

    U->>F: Enter GitHub URL
    F->>A: POST /api/forge
    A-->>F: {job_id}
    F->>A: GET /api/stream/{job_id} (SSE)

    A->>E: Run pipeline (background)
    E->>E: Clone & Analyze repo
    E->>AI: Generate Dockerfile
    AI-->>E: Dockerfile
    E->>D: docker build
    D-->>E: Build result

    alt Build Failed (max 3 retries)
        E->>E: Parse & classify error
        E->>AI: Fix Dockerfile (with error summary)
        AI-->>E: Fixed Dockerfile
        E->>D: docker build (retry)
    end

    E->>D: docker run
    E->>D: Health check
    E-->>A: Final result
    A-->>F: SSE: complete event
    F-->>U: Display Dockerfile + logs
```

---

## ✨ Features

| Feature | Description |
|---------|-------------|
| **GitHub Repo Analysis** | Clones any public repo, scans structure, detects language/framework with confidence score |
| **AI Dockerfile Generation** | GPT-4o generates optimized, production-quality Dockerfiles |
| **Auto-Retry Loop** | Up to 3 retries with structured error parsing and AI-powered fixes |
| **Docker Validation** | Builds image, runs container, performs multi-step health checks |
| **Real-Time Streaming** | SSE-based live log streaming with polling fallback |
| **Async Jobs** | Non-blocking API — returns job ID immediately |
| **Framework Detection** | 14+ languages/frameworks with confidence scoring |
| **Port Discovery** | 5-layer port detection (EXPOSE → package.json → defaults → source scan → fallback) |
| **Resource Limits** | Memory, CPU, and timeout limits on all Docker operations |
| **Automatic Cleanup** | Containers, images, and temp files cleaned up after every run |
| **Rate Limiting** | API rate limiting with slowapi |
| **Security** | URL sanitization, repo size limits, sandboxed execution |

---

## 🛠 Tech Stack

| Layer | Technology |
|-------|-----------|
| **Frontend** | Next.js 14, TypeScript, TailwindCSS |
| **Backend** | FastAPI (Python 3.11) |
| **AI** | OpenAI SDK, GPT-4o |
| **Streaming** | Server-Sent Events (SSE) |
| **Container Runtime** | Docker (subprocess) |
| **Rate Limiting** | slowapi |
| **CI/CD** | GitHub Actions |
| **Containerization** | Docker, Docker Compose |

---

## 🚀 Quick Start

### Prerequisites

- Docker Desktop installed and running
- An OpenAI API key ([get one here](https://platform.openai.com/api-keys))

### Run with Docker Compose

```bash
# 1. Clone this repository
git clone <your-repo-url>
cd DockerForge

# 2. Create .env file
cp .env.example .env
# Edit .env and set your OPENAI_API_KEY

# 3. Build and start
docker compose up --build

# 4. Open in browser
# Frontend: http://localhost:3000
# API Docs: http://localhost:8000/docs
```

### Run Locally (Development)

**Backend:**
```bash
cd backend
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

**Frontend:**
```bash
cd frontend
npm install
npm run dev
```

---

## 🪟 Windows / WSL2 Setup

### 1. Install Docker Desktop

1. Download [Docker Desktop for Windows](https://www.docker.com/products/docker-desktop/)
2. During installation, ensure **"Use WSL 2 instead of Hyper-V"** is checked
3. Restart your computer after installation

### 2. Enable WSL2

```powershell
# Open PowerShell as Administrator
wsl --install
wsl --set-default-version 2
```

### 3. Verify Docker

```bash
# Verify Docker is running
docker run hello-world

# Verify Docker Compose
docker compose version
```

### 4. Common Windows Issues

| Issue | Solution |
|-------|----------|
| "Docker daemon not running" | Open Docker Desktop and wait for it to start |
| WSL2 kernel update needed | Download from [Microsoft](https://aka.ms/wsl2kernel) |
| Port already in use | Stop other services on ports 3000/8000 |
| Permission denied on docker.sock | Run Docker Desktop as administrator |
| Slow file system | Clone repo inside WSL2, not Windows filesystem |

---

## ⚙️ Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `OPENAI_API_KEY` | *(required)* | Your OpenAI API key |
| `OPENAI_MODEL` | `gpt-4o` | OpenAI model to use |
| `MAX_RETRIES` | `3` | Maximum build retry attempts |
| `MAX_REPO_SIZE_MB` | `500` | Maximum repository size in MB |
| `MAX_FILE_COUNT` | `5000` | Maximum number of files in repo |
| `CLONE_TIMEOUT` | `120` | Git clone timeout in seconds |
| `MAX_BUILD_TIME` | `300` | Docker build timeout in seconds |
| `MAX_CONTAINER_RUNTIME` | `30` | Container run timeout in seconds |
| `DOCKER_MEMORY_LIMIT` | `2g` | Docker memory limit |
| `DOCKER_CPU_LIMIT` | `2` | Docker CPU limit |
| `NEXT_PUBLIC_API_URL` | `http://localhost:8000` | Backend API URL for frontend |

---

## 📡 API Documentation

### Full Pipeline

**POST `/api/forge`** — Start the complete DockerForge pipeline

```bash
curl -X POST http://localhost:8000/api/forge \
  -H "Content-Type: application/json" \
  -d '{"github_url": "https://github.com/pallets/flask"}'
```

Response:
```json
{"job_id": "a1b2c3d4e5f6"}
```

### Real-Time Logs (SSE)

**GET `/api/stream/{job_id}`** — Subscribe to real-time pipeline logs

```javascript
const es = new EventSource("http://localhost:8000/api/stream/a1b2c3d4e5f6");
es.addEventListener("log", (e) => console.log(JSON.parse(e.data)));
es.addEventListener("complete", (e) => console.log(JSON.parse(e.data)));
```

### Job Status (Polling)

**GET `/api/status/{job_id}`** — Get current job status

### Standalone Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/analyze` | POST | Clone and analyze a repository |
| `/api/generate` | POST | Generate Dockerfile from analysis |
| `/api/build` | POST | Run docker build |
| `/api/run` | POST | Run container + health check |
| `/health` | GET | Backend health check |
| `/docs` | GET | Swagger UI API documentation |

---

## 🤖 LLM Provider

**Model: GPT-4o** (OpenAI)

### Why GPT-4o?

1. **Superior code understanding** — Accurately analyzes project structures across 14+ languages and frameworks
2. **Strong instruction following** — Generates clean Dockerfiles without markdown artifacts or explanations
3. **Effective error reasoning** — Can analyze structured build errors and generate targeted fixes
4. **Cost-effective** — Better price/performance ratio compared to GPT-4 for code generation tasks
5. **Fast response times** — Critical for the retry loop where multiple LLM calls may be needed

### Error-Fix Strategy

Instead of sending raw build logs (which can be 10,000+ lines) to the LLM:
1. Build errors are **classified** into categories (missing dependency, wrong package manager, etc.)
2. Only **relevant error lines** are extracted (max 30 lines)
3. A **fix suggestion** is generated based on the error category
4. This **structured summary** (not raw logs) is sent to the LLM for targeted fixes

---

## 🔄 Pipeline Workflow

The 10-step verification pipeline:

| Step | Action | Details |
|------|--------|---------|
| 1 | **Clone** | Shallow clone with timeout + size limits |
| 2 | **Analyze** | Framework detection matrix with confidence score |
| 3 | **Discover Port** | 5-layer port detection |
| 4 | **Generate** | AI generates optimized Dockerfile |
| 5 | **Build** | `docker build` with resource limits |
| 6 | **Parse Errors** | Structured error classification (if failed) |
| 7 | **Fix & Retry** | AI fixes Dockerfile based on error summary (max 3x) |
| 8 | **Build Again** | Retry with fixed Dockerfile |
| 9 | **Run + Health Check** | Start container, wait, HTTP check with retries |
| 10 | **Cleanup** | Remove containers, images, temp files (always) |

### Supported Frameworks

| Language | Frameworks | Detection |
|----------|-----------|-----------|
| JavaScript/TypeScript | Next.js, React, Vue, Angular, Express, Fastify, Svelte | package.json + config files |
| Python | Flask, FastAPI, Django, Streamlit | requirements.txt + import scanning |
| Go | Standard library, Gin, Echo | go.mod |
| Java/Kotlin | Spring Boot (Maven/Gradle) | pom.xml, build.gradle |
| Rust | Actix, Rocket | Cargo.toml |
| Ruby | Rails, Sinatra | Gemfile |
| PHP | Laravel, Symfony | composer.json |
| C#/.NET | ASP.NET | *.csproj |

---

## 📁 Project Structure

```
DockerForge/
├── backend/                          # FastAPI Backend
│   ├── app/
│   │   ├── main.py                   # FastAPI app entry point
│   │   ├── config.py                 # Environment settings
│   │   ├── routes/forge.py           # API endpoints + SSE
│   │   ├── services/
│   │   │   ├── forge_engine.py       # Pipeline orchestrator
│   │   │   ├── repo_analyzer.py      # Git clone + framework detection
│   │   │   ├── ai_generator.py       # OpenAI integration
│   │   │   ├── docker_service.py     # Docker build/run/health check
│   │   │   ├── error_parser.py       # Error classification
│   │   │   ├── port_discovery.py     # Port detection
│   │   │   └── job_manager.py        # Async job store
│   │   └── models/schemas.py         # Pydantic models
│   ├── tests/                        # Unit tests
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/                         # Next.js Frontend
│   ├── src/app/
│   │   ├── page.tsx                  # Main page
│   │   ├── layout.tsx                # Root layout
│   │   ├── globals.css               # Styles
│   │   └── components/               # React components
│   ├── package.json
│   └── Dockerfile
├── test-repos/                       # Sample repos for testing
│   ├── sample-express/               # Working Express.js app
│   ├── sample-flask/                 # Working Flask app
│   └── sample-broken/                # Broken app (tests retry logic)
├── .github/workflows/ci.yml          # CI/CD pipeline
├── scripts/test_e2e.sh               # E2E test script
├── docker-compose.yml                # Multi-service compose
├── .env.example                      # Environment template
└── README.md                         # This file
```

---

## 🧪 Testing

### Unit Tests

```bash
cd backend
pip install pytest
python -m pytest tests/ -v
```

### End-to-End Tests

```bash
# Start services first
docker compose up -d --build

# Run E2E tests
bash scripts/test_e2e.sh
```

### Sample Test Repositories

| Repo | Purpose |
|------|---------|
| `test-repos/sample-express/` | Working Express.js app — tests successful Dockerfile generation |
| `test-repos/sample-flask/` | Working Flask app — tests Python framework detection |
| `test-repos/sample-broken/` | Broken Python app — tests retry logic and error parsing |

---

## 🔒 Security Considerations

> ⚠️ **WARNING: Docker Socket Mounting**
>
> This application mounts `/var/run/docker.sock` into the backend container. This grants full Docker daemon access and is **NOT production-safe**.
>
> This approach is acceptable for:
> - Assignment/demo use
> - Local development
> - Controlled environments
>
> **Risks:**
> - A malicious repository could potentially run arbitrary Docker commands
> - Container escape is theoretically possible
>
> **Mitigations implemented:**
> - GitHub URL validation (only `github.com` URLs accepted)
> - Repository size limits (default 500MB)
> - Docker resource limits (memory: 2GB, CPU: 2 cores)
> - Build/run timeouts (300s/30s)
> - Automatic cleanup of all containers and images
> - Shallow cloning to limit data transfer
> - File count limits to prevent zip bombs
> - Rate limiting on API endpoints

---

## ⚠️ Known Limitations

| Limitation | Reason |
|-----------|--------|
| **Private repositories** | No authentication support — only public repos |
| **Monorepos** | May not correctly detect framework in deeply nested structures |
| **Database-dependent apps** | No database containers are started (no Postgres, MySQL, etc.) |
| **GPU applications** | Docker GPU passthrough not configured |
| **Kubernetes-only repos** | Helm charts and K8s manifests are not processed |
| **Repos requiring secrets** | Build-time secrets and private registries not supported |
| **External service dependencies** | Apps requiring Redis, RabbitMQ, etc. may fail at runtime |
| **Very large repos** | Repos >500MB or >5000 files are rejected |
| **Non-GitHub repos** | Only GitHub URLs are supported (no GitLab, Bitbucket) |
| **Multi-container apps** | Only generates a single Dockerfile (no compose generation) |

---

## 🔮 Future Improvements

- [ ] **Redis job store** — Persistent job storage for horizontal scaling
- [ ] **WebSocket support** — Alternative to SSE for bidirectional communication
- [ ] **Multi-container detection** — Auto-generate `docker-compose.yml` for complex apps
- [ ] **Private repository support** — GitHub PAT authentication
- [ ] **Dockerfile caching** — Cache generated Dockerfiles for similar repo patterns
- [ ] **GitLab/Bitbucket support** — Expand beyond GitHub
- [ ] **Build layer analysis** — Optimize Docker layer caching suggestions
- [ ] **Container metrics** — Show resource usage during run
- [ ] **User authentication** — Multi-tenant support
- [ ] **Dockerfile linting** — Hadolint integration for quality checks

---

## 📄 License

This project is built as a technical assignment for DevOps + Agentic AI evaluation.

---

*Built with ❤️ using Next.js 14 + FastAPI + GPT-4o*
