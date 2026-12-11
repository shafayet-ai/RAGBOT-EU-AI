# EU-AI — Eastern University Assistant

EU-AI is a multilingual assistant for questions about Eastern University. It
searches a curated collection of university documents, then uses Groq to
generate a concise answer grounded in the retrieved evidence. Answers include
source citations; when the available sources do not support an answer, the
assistant is designed to say so rather than guess.

The project has a Next.js web application, a FastAPI backend, and an optional
Streamlit interface. The Next.js app is the primary user interface.

## What it includes

- **Web chat:** Next.js and React frontend with English, Bangla, and Auto
  language-matching support, Markdown formatting, clickable inline citations,
  saved conversation history, and response feedback.
- **API and accounts:** FastAPI endpoints for chat, user registration and
  sign-in, conversation history, message feedback, rate limiting, security
  headers, and health checks.
- **Tuition Estimator & Academic Assistant:** Verified Spring 2027 BDT tuition
  and waiver calculator, optional self-reported student profile, graduation
  credit planner, and CGPA / 2.50 academic standing calculator.
- **Admin tools:** A protected admin area for system overview, document
  uploads and removal, temporal status metadata (`current`/`archived`/`draft`),
  live Eastern University web scraping, knowledge-base re-indexing, chat log
  analytics, and knowledge gap detection.
- **Retrieval-augmented generation:** Local Chroma vector search combined with
  BM25 keyword search and multilingual query handling.
- **Grounded responses:** Retrieved evidence is cited and checked before it is
  included in an answer.
- **University knowledge:** Curated source files live in `data/raw/scraped/`;
  uploaded documents are stored separately under `data/raw/uploaded/`.
- **Optional Streamlit UI:** An alternative local chat interface in
  `root/app.py`.

The app focuses on Eastern University information; it is not intended to
answer every general-purpose question like an unrestricted chatbot. Answer
quality depends on the available source documents and on Groq API availability
and quota.

## How the project fits together

```text
Browser
  └── Next.js frontend (localhost:3000)
        └── /api proxy
              └── FastAPI (localhost:8000)
                    ├── Groq chat model
                    ├── Chroma + multilingual Hugging Face embeddings
                    ├── BM25 and hybrid retrieval
                    └── SQLite (local) or PostgreSQL (deployed)
```

The embedding model runs locally and is separate from Groq. Groq is used for
answer generation and review. The first index or chat run may download the
multilingual embedding model.

## Project layout

```text
backend/
  app/                 FastAPI app, auth, chat, admin endpoints, and database
  alembic/             Database schema migrations
  evals/               Retrieval and answer evaluation data and runner
  tests/               Backend regression tests
  requirements.txt     Python API and retrieval dependencies
data/raw/scraped/      Curated university source documents
data/raw/uploaded/     Admin-uploaded source documents
frontend/
  app/                 Next.js application routes
  components/          Frontend components
root/
  app.py               Optional Streamlit interface
  ingest.py            Build/update the Chroma index
  rag_core.py          RAG chain and model setup
  rag_retrieval.py     Hybrid search and multilingual query handling
  web_scraper.py       Scraper for selected official EU pages
```

## Requirements

- Windows 10/11 with PowerShell
- Python 3.13
- Node.js 20.9 or newer (Node.js 22 LTS recommended) and npm
- A Groq API key for generated chat answers
- Internet access for the first Python dependency install and embedding-model
  download

Run all commands below from the project directory (the directory containing
this `README.md`).

## Local setup on Windows

### 1. Create a Python environment and install dependencies

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r .\backend\requirements.txt
```

The Streamlit interface is optional. To use it, install Streamlit in the same
environment:

```powershell
.\.venv\Scripts\python.exe -m pip install "streamlit>=1.57,<2"
```

### 2. Configure the backend

Create a local environment file from the example:

```powershell
Copy-Item .\backend\.env.example .\backend\.env
notepad .\backend\.env
```

Set these values in `backend\.env`:

```dotenv
GROQ_API_KEY=your_groq_api_key
SECRET_KEY=your_generated_random_secret
DATABASE_URL=sqlite+aiosqlite:///./eu_ai.db
FRONTEND_ORIGINS=http://localhost:3000
LOG_LEVEL=INFO
```

Get a Groq API key from your Groq account. Generate a unique signing secret
locally and paste the printed value into `SECRET_KEY`:

```powershell
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(48))"
```

Keep the API key and signing secret private. Do not commit `.env` files or put
real keys in source code. SQLite is the simplest option for local development;
the application also supports PostgreSQL with an async URL such as
`postgresql+asyncpg://user:password@localhost:5432/eu_ai`.

### 3. Configure the frontend

The frontend reads `BACKEND_URL` from `frontend\.env.local`. If that file does
not exist, create it from the example:

```powershell
Copy-Item .\frontend\.env.local.example .\frontend\.env.local
```

For local development its contents should be:

```dotenv
BACKEND_URL=http://localhost:8000
```

Install the JavaScript dependencies:

```powershell
Set-Location .\frontend
npm ci
Set-Location ..
```

### 4. Set up the database and knowledge index

Apply the database schema:

```powershell
.\.venv\Scripts\python.exe -m alembic -c .\backend\alembic.ini upgrade head
```

The checked-in Chroma index is under `root\chroma_db_huggingface`. Build or
refresh it when it is missing or after source documents change:

```powershell
.\.venv\Scripts\python.exe .\root\ingest.py
```

Indexing uses the local multilingual embedding model. Its initial download can
take a few minutes. The scraper can refresh selected official pages before
re-indexing:

```powershell
.\.venv\Scripts\python.exe .\root\web_scraper.py
.\.venv\Scripts\python.exe .\root\ingest.py
```

The scraper skips pages that return only a JavaScript loading placeholder.
Some university pages require browser rendering and are not available through
the scraper. The native tuition page is one of them: its dated Spring 2027
snapshot is stored in
[`data/raw/scraped/general_tuition_fees_native_students.md`](data/raw/scraped/general_tuition_fees_native_students.md).
Refresh this snapshot manually when the official page changes, and confirm
fees with the university before relying on them for another term. The
international tuition page currently exposes no fee details to the browser
snapshot and no international rates are included in the index.

### 5. Start the API and web application

Open two PowerShell windows at the project directory.

**PowerShell window 1 — backend API:**

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

**PowerShell window 2 — Next.js frontend:**

```powershell
Set-Location .\frontend
npm run dev
```

Open the app at <http://localhost:3000>. The API health check is
<http://localhost:8000/api/v1/health>; a healthy response includes the indexed
document count. The admin interface is at <http://localhost:3000/admin>.

Stop either development server with `Ctrl+C` in its PowerShell window.

### Optional: start the Streamlit interface

The Streamlit app reads `GROQ_API_KEY` from `root\.env`. Create that ignored
local file and set the same Groq key there if you want to use this interface:

```powershell
notepad .\root\.env
```

```dotenv
GROQ_API_KEY=your_groq_api_key
```

Start Streamlit from the `root` folder:

```powershell
Set-Location .\root
..\.venv\Scripts\python.exe -m streamlit run app.py
```

Open <http://localhost:8501>.

## Accounts and admin access

Students can register in the app with a unique student ID, email, full name,
and password, then sign in with their student ID. Public registrations are
always assigned the student role.

To create the first administrator, first apply the database migration above,
then run this from the project directory:

```powershell
.\.venv\Scripts\python.exe -m backend.app.cli --email admin@example.edu --full-name "EU Administrator" --student-id EU-ADMIN-001
```

The command prompts for the admin password without echoing it. Passwords must
be 12–72 UTF-8 bytes. The admin page supports PDF, Markdown, and text uploads
up to 20 MiB and can re-index the knowledge base. Documents in
`root\university_docs\` and `data\raw\scraped\` are managed source files and
cannot be deleted through the admin page.

## Tests and evaluation

Run the backend regression suite:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s backend\tests
```

Run the frontend type check:

```powershell
Set-Location .\frontend
npm run typecheck
Set-Location ..
```

Compare retrieval modes against the multilingual evaluation set:

```powershell
.\.venv\Scripts\python.exe -m backend.evals.run
```

The evaluation reports source and section recall at six, mean reciprocal rank,
per-language results, and retrieval latency. The unanswerable-query chunk
return rate measures retrieval only; it is not an answer abstention score.
Answer-level evaluation also calls Groq and can use API quota:

```powershell
.\.venv\Scripts\python.exe -m backend.evals.run --answers --answer-limit 10
```

Results depend on the indexed source corpus and model availability and are not
a general guarantee of answer quality.

## Troubleshooting

- **Frontend cannot reach the API:** Check that the backend is running on port
  `8000`, and that `frontend\.env.local` contains
  `BACKEND_URL=http://localhost:8000`. Restart the Next.js server after
  changing environment settings.
- **Authentication/database error:** Confirm `DATABASE_URL` is set in
  `backend\.env`, then apply the Alembic migration.
- **No documents or unsupported answers:** Run `root\ingest.py` and check that
  the official source files are present under `data\raw\scraped\`.
- **Groq authentication or rate-limit error:** Check the API key in
  `backend\.env` and your Groq account's key status and quota. Re-indexing
  documents does not change Groq limits.
- **First run is slow:** The multilingual embedding model may still be
  downloading or loading.
- **Port already in use:** Stop the other process using port `3000` or `8000`,
  or configure a different port and update `BACKEND_URL` and `FRONTEND_ORIGINS`
  to match.

## Deployment notes

The project can be deployed with the Next.js frontend on Vercel and the FastAPI
service on Render. Set `BACKEND_URL` in the frontend deployment to the public
API URL and configure `GROQ_API_KEY` as a backend secret. The Render free
service may sleep while idle and uses an ephemeral filesystem; local SQLite
data, uploads, and admin re-indexing changes may be lost after a restart or
redeploy. Use durable database and file storage for persistent deployments.
