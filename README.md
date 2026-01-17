# Haven 🏠

> Your **AI Staff Engineer** for GitHub repositories. Analyze any codebase, ask questions with code citations, and generate risk-scored refactor plans—all through a beautiful web interface.

[![Python 3.12](https://img.shields.io/badge/python-3.12-blue.svg)](https://www.python.org/downloads/)
[![React](https://img.shields.io/badge/react-18-61dafb.svg)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/fastapi-0.100+-009688.svg)](https://fastapi.tiangolo.com/)

---

## ✨ Features

| Feature | Description |
|---------|-------------|
| **📖 Analyze Repos** | Clone and parse any GitHub repository |
| **💬 Chat with Code** | Ask questions, get answers with file:line citations |
| **🔗 Dependency Graphs** | Visualize code dependencies with Mermaid diagrams |
| **🛠️ Refactor Planning** | Generate risk-scored, PR-sized refactor plans |
| **📊 Risk Assessment** | Blast radius, complexity, test coverage scoring |

---

## 🚀 Quick Start

### 1. Clone & Install

```bash
git clone https://github.com/1KingOfCurses1/HackVille.git
cd HackVille

# Create virtual environment
python -m venv venv
source venv/bin/activate  # Linux/Mac
# venv\Scripts\activate   # Windows

# Install dependencies
pip install -r requirements.txt
```

### 2. Configure Environment

```bash
cp .env.example .env
# Edit .env and add your OPENAI_API_KEY
```

### 3. Start the Backend

```bash
uvicorn api.main:app --reload --port 8000
```

### 4. Start the Frontend

```bash
cd frontend
npm install
npm run dev
```

Open **http://localhost:5173** to use Haven!

---

## 🎨 Screenshots

Haven features a sleek, dark-themed interface inspired by Vercel:

- **Landing Page**: Clean hero with gradient effects
- **Chat Interface**: ChatGPT-style Q&A with code citations
- **Graph Modal**: Interactive Mermaid dependency diagrams
- **Refactor Planner**: Risk-scored refactoring options

---

## 🏗️ Architecture

```
Haven/
├── frontend/            # React + Vite web interface
│   └── src/
│       ├── components/  # LandingPage, ChatInterface, Modals
│       └── App.jsx      # Main application
│
├── api/                 # FastAPI REST endpoints
│   ├── main.py          # App entry point
│   ├── routes_repo.py   # Repository CRUD
│   ├── routes_qa.py     # Q&A endpoints
│   ├── routes_refactor.py  # Refactor planning
│   └── routes_analysis.py  # Graph & diagram access
│
├── core/
│   └── orchestrator.py  # Central pipeline coordinator
│
├── ai/                  # LLM & embedding services
│   ├── llm_client.py    # OpenAI/Anthropic wrapper
│   ├── embedding_service.py  # Code embeddings
│   └── prompts.py       # Prompt templates
│
├── reasoning/           # AI reasoning engine
│   ├── question_answerer.py  # Q&A with RAG
│   ├── refactor_planner.py   # Generate refactor plans
│   └── risk_calculator.py    # Risk scoring
│
├── analysis/            # Code analysis
│   ├── graph_builder.py      # Build dependency graphs
│   ├── graph_analyzer.py     # Graph algorithms
│   └── mermaid_generator.py  # Diagram generation
│
├── ingestion/           # Repository processing
│   ├── git_service.py   # Clone & manage repos
│   ├── file_scanner.py  # Scan directories
│   └── parser.py        # Parse code entities
│
├── storage/             # Data persistence
│   ├── db.py            # SQLite/PostgreSQL
│   ├── vector_store.py  # ChromaDB embeddings
│   └── graph_store.py   # Graph JSON storage
│
├── models/              # Pydantic data models
└── tests/               # Test suite
```

---

## 🔧 Configuration

### Required Environment Variables

| Variable | Description | Required |
|----------|-------------|----------|
| `OPENAI_API_KEY` | OpenAI API key for LLM and embeddings | ✅ Yes |
| `ANTHROPIC_API_KEY` | Anthropic API key for Claude models | ❌ Optional |
| `GITHUB_TOKEN` | GitHub PAT for private repos | ❌ Optional |

---

## 📚 API Endpoints

### Repository Management

```bash
# Create repository
POST /api/repos
{"url": "https://github.com/owner/repo"}

# Get repository status
GET /api/repos/{id}/status

# Delete repository
DELETE /api/repos/{id}
```

### Question & Answer

```bash
# Ask a question
POST /api/repos/{id}/questions
{"question": "How does authentication work?"}

# Get Q&A history
GET /api/repos/{id}/questions
```

### Refactor Planning

```bash
# Generate refactor plan
POST /api/repos/{id}/refactor
{"request": "Extract auth logic into a separate module"}
```

### Analysis

```bash
# Get dependency graph
GET /api/repos/{id}/graph

# Get Mermaid diagram
GET /api/repos/{id}/diagram

# Get detected modules
GET /api/repos/{id}/modules
```

---

## 🧪 Testing

```bash
# Run all tests
python tests/run_all_tests.py

# Run specific test files
python tests/test_orchestrator.py
python tests/test_api_routes.py
```

---

## 🐳 Docker

```bash
# Build and run
docker-compose up

# Or build manually
docker build -t haven .
docker run -p 8000:8000 -e OPENAI_API_KEY=sk-... haven
```

---

## 👥 Team

Built by the HackVille team.

---

## 📄 License

MIT License - see [LICENSE](LICENSE) for details.
