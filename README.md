# Riah Code

Riah Code is an experimental platform for collecting and preparing text corpora,
training BPE tokenizers, training Transformer language models, and testing
model inference through a Flask API and a React dashboard.

> **Project status:** under active development. Run the local test and quality
> checks before sharing changes.

## Features

- Corpus collection, cleaning, deduplication, and shard preparation
- BPE tokenizer training and corpus encoding
- Transformer architecture, training runs, checkpoints, and inference
- REST and WebSocket chat support
- OpenAI-compatible chat completions endpoint
- React dashboard for corpus, tokenizer, model, and chat workflows
- Health and Prometheus metrics endpoints
- Docker Compose deployment and local monitoring with Prometheus and Grafana

## Technology Stack

- **Backend:** Python 3.11, Flask, Flask-Sock, PyTorch, Transformers
- **Frontend:** React 19, TypeScript, Vite, Tailwind CSS
- **Data:** SQLite and Python data-processing libraries
- **Monitoring:** Prometheus and Grafana
- **Deployment:** Docker and Docker Compose

## Prerequisites

- Python 3.11 or newer
- Node.js 20 or newer and npm
- NVIDIA GPU and CUDA-compatible PyTorch for GPU training (optional)
- Docker Desktop for the containerized setup (optional)

## Installation

From the repository root on Windows PowerShell:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -e ".[dev,test]"
npm --prefix web ci --legacy-peer-deps
```

PyTorch installations can be large. Install the CPU or CUDA build that matches
your environment by following the official PyTorch installation instructions.

## Running Locally

Start the Flask API:

```powershell
.\.venv\Scripts\python.exe run.py
```

The API listens on `http://localhost:5000` by default.

- Health check: `http://localhost:5000/health`
- Prometheus metrics: `http://localhost:5000/metrics`

In a second terminal, start the React dashboard:

```powershell
npm --prefix web run dev
```

Vite prints the local dashboard URL, usually `http://localhost:5173`.

Backend settings can be configured with environment variables or a `.env` file
in the repository root. See [apps/modules/shared/config.py](apps/modules/shared/config.py)
for available settings and defaults.

## API Overview

The application registers corpus, tokenizer, training, inference, and chat
routes with Flask. The main entry point is [run.py](run.py).

The chat completions endpoint is available at:

```text
POST /v1/chat/completions
```

Additional chat and model routes are implemented in
[apps/modules/chat/](apps/modules/chat/) and
[apps/modules/model/](apps/modules/model/).

## Testing and Quality

The test runner prefers `.venv\Scripts\python.exe`, so it can use the
CUDA-enabled PyTorch installation when available.

```powershell
.\scripts\runTests.ps1 -Suite fast
.\scripts\runTests.ps1 -Suite unit
.\scripts\runTests.ps1 -Suite integration
```

Run the GPU suite and require CUDA to be available:

```powershell
.\scripts\runTests.ps1 -Suite gpu -RequireGpu
```

Run the backend quality checks:

```powershell
.\.venv\Scripts\python.exe -m ruff check --select F apps\ tests\
.\.venv\Scripts\python.exe -m ruff format --check apps\ tests\ conftest.py
.\.venv\Scripts\python.exe -m mypy apps\
```

Run the frontend checks:

```powershell
npm --prefix web run lint
npm --prefix web run build
```

Storybook is also available:

```powershell
npm --prefix web run storybook
```

## Docker Compose

Start the backend, frontend, Redis, Prometheus, and Grafana:

```powershell
docker compose -f docker\docker-compose.yml up --build
```

Default container URLs:

| Service | URL |
| --- | --- |
| Frontend | `http://localhost:3000` |
| Backend | `http://localhost:5000` |
| Prometheus | `http://localhost:9090` |
| Grafana | `http://localhost:3001` |
| Redis | `localhost:6379` |

The GPU Compose configuration is provided separately:

```powershell
docker compose -f docker\docker-compose.yml -f docker\docker-compose.gpu.yml up --build
```

## Repository Structure

```text
apps/                   Flask API and backend modules
apps/modules/corpus/    Corpus collection and preparation
apps/modules/tokenizer/ BPE training and encoding
apps/modules/model/     Transformer models, training, and inference
apps/modules/chat/      REST and WebSocket chat
web/                    React, TypeScript, and Vite dashboard
tests/                  Unit, integration, GPU, and ML tests
PRD/                    Functional and technical specifications
docker/                 Dockerfiles and Compose configurations
monitoring/             Prometheus and Grafana configuration
scripts/                Test, backup, restore, and maintenance utilities
migrations/             Data migrations
```

## CI and Container Publishing

[ci.yml](.github/workflows/ci.yml) runs backend and frontend checks for pushes
and pull requests.

[build.yml](.github/workflows/build.yml) builds and publishes backend and
frontend images to GitHub Container Registry when a `v*` tag is pushed.

## Documentation

- [Corpus specification](PRD/RC_2_module_corpus.md)
- [Tokenizer specification](PRD/RC_3_module_tokenizer.md)
- [Model specification](PRD/RC_4_module_model.md)
- [Chat and inference specification](PRD/RC_5_module_chat_inference.md)
- [Deployment and monitoring specification](PRD/RC_6_deploiement_monitoring.md)
- [Testing and quality specification](PRD/RC_7_tests_qualite.md)
- [Backend coding rules](CODING_RULES.md)
- [Frontend coding rules](web/CODING_RULES.md)
