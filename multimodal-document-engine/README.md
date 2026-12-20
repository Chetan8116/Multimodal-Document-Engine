# Multimodal Document Intelligence Engine

A local, single-process FastAPI and React application for evidence-grounded PDF question answering. Text-only RAG misses scanned content, charts and spatial relationships. This implementation retrieves text and table chunks and sends selected original page images to Gemini for answering and a separate verification call.

## Architecture
```mermaid
flowchart TD
 U[Upload PDF] --> V[Validate and hash] --> P[PyMuPDF and Docling]
 P --> O[OCR and render pages] --> C[Structured chunks and visual hints] --> E[MiniLM embeddings] --> D[ChromaDB]
 Q[Question] --> A[Analyze query] --> R[BM25 and semantic RRF]
 D --> R
 R --> M[Select original page images] --> G[Gemini answer] --> W[Verify quotes and visual claims]
 W -->|Insufficient, at most two retries| R
 W -->|Verified or retries exhausted| F[Structured response]
```

## Setup
Use Python 3.11 and Node 20 or 22. Install Tesseract and English trained data: Ubuntu `sudo apt install tesseract-ocr tesseract-ocr-eng`; macOS `brew install tesseract`; Windows install Tesseract and set `TESSDATA_PREFIX` to its tessdata directory if discovery fails. Docling and MiniLM download model weights on first use. Internet access and a Gemini API key are required for full operation.

From the project root on Linux/macOS:
```bash
cp .env.example .env
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r backend/requirements.txt
cd backend
python -m uvicorn app.main:app --port 8000
```
Windows PowerShell:
```powershell
Copy-Item .env.example .env
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend/requirements.txt
cd backend
python -m uvicorn app.main:app --port 8000
```
Before starting, edit `.env` and set `GEMINI_API_KEY` and a multimodal model available to your account in `GEMINI_MODEL`. Leave pricing blank unless you know the current per-million-token rates. Use an absolute storage path or leave `STORAGE_DIR` unset. In a second terminal from the project root:
```bash
cd frontend
npm install
npm run dev
```
Open http://localhost:5173. API docs: http://localhost:8000/docs. Upload a PDF, wait for completed status, ask a question, click evidence to navigate.

## API
```bash
curl -F "file=@evaluation/documents/report.pdf" http://localhost:8000/api/documents
curl http://localhost:8000/api/documents
curl http://localhost:8000/api/documents/DOCUMENT_ID/status
curl -H 'Content-Type: application/json' -d '{"question":"Who is the director?"}' http://localhost:8000/api/documents/DOCUMENT_ID/ask
```
Replace DOCUMENT_ID with the returned id. GET `/api/documents/{id}/file` returns PDF; GET `/api/documents/{id}/pages/{page}` returns PNG; DELETE `/api/documents/{id}` deletes associated data; GET `/api/metrics` returns recent metric events; GET `/health` reports service and key configuration. Upload returns 202, not-ready returns 409, invalid PDF 400, size limit 413, missing key 503. All page numbers are one-based.

## Design decisions
- PyMuPDF provides blocks, geometry, rendering and OCR; Docling augments extraction. Table fragments retain Markdown and adjacent matching headers link likely continuations. Visual descriptions are retrieval hints only.
- MiniLM semantic retrieval handles paraphrases; BM25 handles exact names and identifiers; RRF combines ranks without calibrating scores. Each document has a separate Chroma collection. Chroma is simpler than running a separate vector database for a local assignment.
- LangGraph makes conditional retries and shared state explicit; manual functions would also work for this small graph, but graph edges expose control flow clearly.
- Selected original page images preserve visual evidence and limit cost. Small documents can fall back to all pages within the configured bound. Larger documents expand candidate retrieval.
- Pydantic validates model output. Exact normalized text quotes and page membership are checked in Python; a second multimodal call checks entailment and visual claims. Unsupported answers abstain. This is not a proof of correctness.
- Python arithmetic uses explicit operations, finite values and compatible units; operand quotes are checked. No arbitrary code execution.
- SQLite WAL and filesystem storage avoid distributed infrastructure. Two ingestion threads and a six-job admission limit keep processing outside the event loop. Use one server worker; restart interrupts jobs and marks them failed. Delete failed uploads before retrying.

## Tests and evaluation
From `backend`: `python -m pytest -q`. From root with backend running: `python evaluation/generate_test_pdfs.py` then `python evaluation/evaluate.py`. The evaluator records actual responses and term-based answer/evidence checks, page correctness, abstention, category results, latency and costs. Inspect visual evidence manually; term checks are not semantic ground truth. See `evaluation/evaluation_report.md` and JSON/CSV outputs.

## Verification status
11 core unit tests passed and backend Python files compiled in the build environment. Full dependency installation was blocked by package availability; npm packages were not cached. Gemini credentials were unavailable, so no live ingestion/QA or evaluation accuracy is claimed. Dependency ranges are intended for Python 3.11, not a verified lockfile. Frontend build remains unverified. See docs/limitations.md.
