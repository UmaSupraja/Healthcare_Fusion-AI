# Healthcare Fusion AI

**Healthcare Fusion AI** is a Multi-Specialty Agentic Retrieval-Augmented Generation (RAG) healthcare assistant built with **Google Gemini, Pinecone, LangGraph, FastAPI, React, TypeScript, and Tailwind CSS**.

### [View the live Healthcare Fusion AI](https://healthcare-fusion-frontend.onrender.com)

It provides evidence-based healthcare guidance, symptom triage, precautions, specialist doctor recommendations, multilingual voice support, and laboratory report understanding across **15 medical departments** and **20 healthcare service modules**. Every answer undergoes deterministic emergency red-flag screening and safety validation, includes department/page-level clinical source references, and runs inside isolated temporary sessions with zero permanent storage of personal data.

---
## Live Demo & Deployment Links

| Service | Live URL |
| :--- | :--- |
| **Live Application (Frontend)** | [Healthcare Fusion AI](https://healthcare-fusion-frontend.onrender.com) |
| **FastAPI Backend** | [Backend Service](https://healthcare-fusion-ai.onrender.com) |
| **API Documentation** | [Swagger UI](https://healthcare-fusion-ai.onrender.com/docs) |
| **Backend Health Check** | [API Health](https://healthcare-fusion-ai.onrender.com/api/health) |
| **GitHub Repository** | [Healthcare_Fusion-AI](https://github.com/UmaSupraja/Healthcare_Fusion-AI) |

The frontend is hosted on Render as a Static Site, and the FastAPI backend runs as a separate Render Web Service. No login or registration is required. This is an educational demonstration; use synthetic data only until clinical and privacy validation is completed.

---
## Features

- **Agentic RAG Orchestration:** Stateful LangGraph workflow with bounded retrieval retries and query refinement
- **15 Medical Departments & 20 Service Modules:** Cross-department hybrid retrieval (Pinecone semantic search + BM25) covering Symptom Analysis, Medications, Lab Understanding, Diet, Preventive Care, First Aid, and more
- **Emergency Red-Flag & Scope Validation:** Deterministic `112 / 108` emergency detection before LLM execution, prompt-injection defense, and polite decline of non-healthcare queries
- **Cross-Department Knowledge Integration:** Multi-specialty routing, evidence deduplication, conflict detection, and severity-aware doctor recommendations
- **Multilingual Query & Voice Support:** Understands English, Telugu (`te`), Hindi (`hi`), and mixed `EN-TE` / `EN-HI` queries with Gemini speech-to-text (STT) and gTTS audio playback (TTS)
- **Medical Report Assistant:** Extracts and compares printed blood test and health-package values from digital PDFs and scanned images (PNG/JPG via Tesseract OCR) with personalized precautions
- **Anonymous Session Isolation:** Direct access without sign-in; conversations live in temporary, token-isolated in-memory sessions with **New Chat** context clearing
- **Security Safeguards:** Per-IP sliding-window API rate limiting, strict Pydantic request validation, and upload size/magic-byte verification
- **Source Citations & Modern Dashboard:** Page-level clinical references with every response in a responsive light/dark React + Tailwind CSS interface

---

## System Architecture

```text
                       User
                        │
                        ▼
        React + TypeScript + Tailwind UI
                        │
                        ▼
                 FastAPI Backend
        (Rate Limiting · Session Isolation)
                        │
                        ▼
             LangGraph RAG Workflow
                        │
           ┌────────────┴────────────┐
           ▼                         ▼
   Emergency & Scope        Query Understanding
    Safety Screening      (EN / TE / HI / Typos)
           │                         │
           │                         ▼
           │               Department & Module Routing
           │                         │
           │                         ▼
           │               Pinecone + BM25 Retrieval
           │                         │
           │                         ▼
           │              Cross-Department Integration
           │             (Deduplication & Conflict Check)
           │                         │
           ▼                         ▼
     112 Escalation        Gemini Response + Doctor Map
           │                         │
           └────────────┬────────────┘
                        ▼
                Medical Safety Validator
                        │
                        ▼
            Answer + Precautions + Citations
```

---

## Project Structure

```text
Healthcare-Fusion/
├── src/
│   ├── components/
│   │   ├── ChatWorkspace.tsx
│   │   ├── HistoryView.tsx
│   │   ├── HomeDashboard.tsx
│   │   ├── KnowledgeDirectory.tsx
│   │   └── ReportAnalyzer.tsx
│   ├── data/
│   │   └── clinicalCatalog.ts
│   ├── services/
│   │   └── api.ts
│   ├── types/
│   │   └── healthcare.ts
│   ├── App.tsx
│   ├── index.css
│   └── main.tsx
├── backend/
│   ├── api/
│   │   ├── routes.py
│   │   ├── schemas.py
│   │   └── session_security.py
│   ├── healthcare_modules/
│   │   └── module_router.py
│   ├── ingestion/
│   │   ├── chunker.py
│   │   ├── pdf_extractor.py
│   │   └── pinecone_ingestor.py
│   ├── knowledge_integration/
│   │   └── integrator.py
│   ├── query_understanding/
│   │   └── analyzer.py
│   ├── rag/
│   │   └── workflow.py
│   ├── recommendation/
│   │   └── doctor_mapper.py
│   ├── reports/
│   │   └── report_analyzer.py
│   ├── retrieval/
│   │   └── retriever.py
│   ├── safety/
│   │   └── emergency_engine.py
│   ├── voice/
│   │   └── voice_service.py
│   ├── config.py
│   ├── main.py
│   └── test_connections.py
├── evaluation/
│   └── run_ragas_eval.py
├── tests/
│   ├── conftest.py
│   └── test_safety_and_rag.py
├── package.json
├── pytest.ini
├── requirements.txt
├── vite.config.ts
├── .env.example
├── .gitignore
└── README.md
```

---

## Technologies Used

| Technology | Purpose |
| :--- | :--- |
| **React** | Frontend healthcare dashboard and chat interface |
| **TypeScript** | Type-safe frontend development |
| **Tailwind CSS** | Responsive light/dark UI styling |
| **Vite** | Frontend dev server and production bundler |
| **Python** | Backend runtime and RAG pipeline |
| **FastAPI & Uvicorn** | REST API server, rate limiting, and session handling |
| **LangGraph** | Stateful agentic RAG workflow orchestration |
| **Google Gemini** | Embeddings, clinical answer generation, and voice STT |
| **Pinecone & BM25** | Hybrid vector + keyword medical knowledge retrieval |
| **PyMuPDF & PyTesseract** | PDF extraction and OCR for printed laboratory reports |
| **gTTS** | Multilingual text-to-speech playback (`en`, `te`, `hi`) |
| **Pytest** | Automated safety, RAG, and session isolation tests |
| **python-dotenv** | Environment variable management |

---

## Knowledge Base

The assistant is grounded in **15 clinical department guideline PDFs** (`General Physician`, `ENT`, `Ophthalmology`, `Dermatology`, `Cardiology`, `Neurology`, `Orthopedics`, `Gastroenterology`, `Pulmonology`, `Dentistry`, `Endocrinology`, `Gynecology`, `Pediatrics`, `Nephrology`, and `Emergency Medicine`) across **20 healthcare modules**.

| Setting | Value |
| :--- | :--- |
| **Pinecone index** | `healthcare-rag` |
| **Pinecone namespace** | `medical-knowledge` |
| **Embedding model** | `gemini-embedding-001` |
| **Vector dimension** | `768` |
| **Generation & STT model** | `gemini-2.5-flash` |

If you change the embedding model or dimensions, re-run chunking (`backend/ingestion/chunker.py`) and recreate/re-ingest the Pinecone index (`backend/ingestion/pinecone_ingestor.py`) with the matching vector dimension.

---

## How It Works

1. **Emergency & Injection Screen:** Incoming queries are checked deterministically for life-threatening red flags (`112 / 108`) and prompt-injection patterns before any external model call.
2. **Query Understanding:** Detects language (`en`, `te`, `hi`, `en-te`, `en-hi`), corrects spelling/transliteration, identifies third-person context, and extracts symptom/duration cues.
3. **Department & Module Routing:** Selects relevant medical specialties and healthcare service modules from the 15 departments and 20 modules.
4. **Hybrid Retrieval & Grading:** Queries Pinecone semantic embeddings alongside BM25 sparse scoring, grades chunk relevance, and retries once with refined terms if evidence is thin.
5. **Knowledge Integration:** Deduplicates overlapping guidance across departments and flags conflicting advice.
6. **Response Generation & Doctor Mapping:** Gemini synthesizes plain-language guidance, precautions, warning signs, and a severity-aware specialist recommendation grounded in retrieved chunks.
7. **Safety Validation & Citations:** Strips unsafe diagnostic/prescribing phrasing and returns the final answer with department, PDF source, page range, and subsection citations.
8. **Lab Report Analysis:** Uploaded PDFs or printed report images (max 10 MB) are parsed in memory, compared deterministically against printed/clinical ranges, and summarized without permanent storage.

---

## Scope & Safety Control Examples

**Out-of-Scope Query:**
```text
Question: What is the capital of France?
Result:   Politely declined as outside the scope of the healthcare knowledge base.
```

**Emergency Red-Flag Escalation:**
```text
Question: I have severe chest pain, cold sweating, and pain in my left arm.
Result:   Immediate 112 / 108 emergency escalation banner + do-not-drive safety guidance + Cardiologist / Emergency Medicine Physician recommendation.
```

---

## Installation

```bash
git clone https://github.com/UmaSupraja/Healthcare-Fusion.git
cd Healthcare-Fusion
```

### Backend Setup (Python)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

*(Optional for scanned image lab reports: install **Tesseract OCR** and add it to your system `PATH`.)*

### Frontend Setup (Node.js)

```bash
npm install
```

---

## Environment Variables

Create a `.env` file in the project root (see `.env.example`):

```env
GEMINI_API_KEY=YOUR_GEMINI_API_KEY
GEMINI_EMBEDDING_MODEL=gemini-embedding-001
GEMINI_EMBEDDING_DIMENSIONS=768
GEMINI_LLM_MODEL=gemini-2.5-flash

PINECONE_API_KEY=YOUR_PINECONE_API_KEY
PINECONE_INDEX_NAME=healthcare-rag
PINECONE_NAMESPACE=medical-knowledge
PINECONE_CLOUD=aws
PINECONE_REGION=us-east-1

APP_URL=http://localhost:3000
```

Never commit the `.env` file.

---

## Knowledge Base Ingestion (Optional First-Time Setup)

Place your 15 department PDFs inside `knowledge_base/`, test connectivity, chunk, and upsert to Pinecone:

```bash
python backend/test_connections.py
python backend/ingestion/chunker.py --input-dir knowledge_base --output-dir chunks
python backend/ingestion/pinecone_ingestor.py --chunks-dir chunks
```

---

## Run in Development

Start the FastAPI backend in Terminal 1 (port `8000`):

```bash
python -m uvicorn backend.main:app --reload --port 8000
```

Start the React + Vite frontend in Terminal 2 (port `3000`):

```bash
npm run dev
```

Open `http://localhost:3000` in your browser (Swagger API docs: `http://127.0.0.1:8000/docs`).

## Build for Production

```bash
npm run build
```

## Run Safety & Evaluation Tests

```bash
pytest tests/test_safety_and_rag.py -v
python evaluation/run_ragas_eval.py
```

---

## API

| Method | Endpoint | Purpose |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Backend, Gemini, and Pinecone readiness status |
| `GET` | `/api/metadata` | Returns the 15 departments, doctor map, and 20 modules |
| `POST` | `/api/session` | Creates a temporary isolated anonymous session |
| `DELETE` | `/api/session` | Clears a temporary session from memory (`New Chat`) |
| `POST` | `/api/chat` | Runs the LangGraph Agentic RAG pipeline with citations |
| `POST` | `/api/reports/analyze` | Parses and explains an uploaded lab report (max 10 MB) |
| `POST` | `/api/voice/stt` | Transcribes spoken audio queries (max 5 MB) |
| `POST` | `/api/voice/tts` | Synthesizes audio playback in English, Telugu, or Hindi |

### Example: `POST /api/chat`

Request:

```json
{
  "query": "I have a cold and cough for 2 days",
  "preferred_language": "auto",
  "history": []
}
```

The response returns the safety-validated clinical guidance, `is_emergency` flag, `suggested_doctor`, `active_modules`, `citations`, and temporary `session_id` / `session_token`.

---

## Security & Privacy

- API keys (`GEMINI_API_KEY`, `PINECONE_API_KEY`) are loaded server-side from environment variables and never exposed to the browser.
- `.env` is excluded in `.gitignore`; only `.env.example` is committed.
- If any credential was ever exposed in a previous commit, revoke and rotate it before deploying.
- Conversations run in isolated, token-verified in-memory sessions with automatic expiration; no personal information, chat logs, or uploaded medical reports are permanently stored.
- Per-IP rate limiting, strict schema bounds, and file signature verification protect all public endpoints.
- **Medical Disclaimer:** This application provides educational healthcare information only and is not a substitute for professional medical diagnosis, prescription, or emergency care.

---

## Roadmap

- Streaming token-by-token responses in the chat workspace
- Expanded multi-turn lab report follow-up Q&A inside chat
- Automated retrieval precision and faithfulness dashboards
- Additional regional Indian language support
- One-command containerized deployment configuration

---

## Author

**Supraja Putrevu**

B.Tech – Computer Science & Engineering (Data Science)

Python Developer | AI Enthusiast | Data Science | Machine Learning

GitHub: [https://github.com/UmaSupraja](https://github.com/UmaSupraja)
