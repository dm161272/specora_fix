# Specora

Specora is an API design and specification workspace built with Python and Reflex. It generates and validates OpenAPI-oriented API contracts, keeps versioned specifications, exports JSON/YAML, and can scaffold a FastAPI + React project. It includes an independent REST API.

## Requirements

- Python 3.12 or newer
- [uv](https://docs.astral.sh/uv/) package manager
- A Gemini or Groq API key for AI generation (optional for manual editing and validation)
- MongoDB is optional; without it, Specora uses an in-memory repository and data is lost when the process stops.

## Installation

### 1. Get the source

```bash
git clone <repository-url>
cd specora
```

If you received a source ZIP, extract it and open a terminal in the extracted `specora` directory.

### 2. Install uv

**macOS / Linux**
```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

**Windows PowerShell**
```powershell
irm https://astral.sh/uv/install.ps1 | iex
```

Restart the terminal and check:
```bash
uv --version
```

### 3. Create the environment and install dependencies

```bash
uv sync
```

### 4. Configure environment variables

**macOS / Linux**
```bash
cp .env.example .env
```

**Windows PowerShell**
```powershell
Copy-Item .env.example .env
```

Edit `.env`. For Gemini:
```dotenv
AI_PROVIDER=gemini
GEMINI_API_KEY=your-gemini-api-key
GEMINI_MODEL=gemini-3.8-flash
```

Or for Groq:
```dotenv
AI_PROVIDER=groq
GROQ_API_KEY=your-groq-api-key
GROQ_MODEL=openai/gpt-oss-20b
Groq uses the asynchronous Chat Completions endpoint (`/openai/v1/chat/completions`), not the OpenAI Responses endpoint. The desktop and Reflex interfaces use the same server-side provider configuration. If Groq returns HTTP 404, verify that `GROQ_MODEL` is an active model ID in your Groq Console.

```

You can configure both providers and switch in Studio. Keep keys on the server in `.env`; never commit this file or expose keys in frontend code.

### 5. (Optional) Configure MongoDB

Without `MONGODB_URI`, Specora runs with temporary in-memory storage. To persist specifications and API records, run MongoDB and configure:
```dotenv
MONGODB_URI=mongodb://localhost:27017
MONGODB_DATABASE=specora
```

### 6. Start Specora

```bash
uv run reflex run
```

Open:
- Web interface: http://localhost:3000
- REST API documentation: http://localhost:8000/api/docs
- OpenAPI schema: http://localhost:8000/api/openapi.json

Stop the server with `Ctrl+C`.

## Main features

- API specification generation with Gemini or Groq.
- Contract validation and versioned specification storage.
- Specification library and API/project records.
- OpenAPI JSON and YAML export.
- FastAPI + React project scaffolding and ZIP download.
- REST endpoints for specification management and simulated API previews.
- Interface language selector: English, Spanish and Catalan.

## Run the REST API separately

The default Reflex process mounts the REST routes into its backend. To run the API as a separate process:
```bash
uv run uvicorn specora.api_main:app --host 0.0.0.0 --port 8000
```
If running both processes, change `backend_port` in `rxconfig.py` to avoid a port collision.

## Tests

```bash
uv run pytest
```

## Security and operational notes

- Do not commit `.env`, API keys, database credentials, or generated secrets.
- The in-memory repository is for development/demo use, not durable production storage.
- Generated projects are source code; Specora does not automatically execute or deploy them.
- Preview records are simulations and do not imply that a generated API is running.
- Set `DEPLOYMENT_PROVIDER_URL` and `DEPLOYMENT_PROVIDER_TOKEN` only when using a compatible deployment adapter.

## Project layout

```text
specora/
  api/                 REST routes
  pages/               Reflex pages
  services/            AI providers, validation, persistence and generation
  state.py             Session state
  ui.py                Shared UI components and language selector
specora_desktop/       Optional desktop client
assets/                Logo and stylesheet
tests/                 Automated tests
```

## Configuration reference

| Variable | Purpose |
|---|---|
| `AI_PROVIDER` | Default AI provider: `gemini` or `groq` |
| `GEMINI_API_KEY` | Gemini API key |
| `GEMINI_MODEL` | Gemini model ID |
| `GROQ_API_KEY` | Groq API key |
| `GROQ_MODEL` | Groq model ID |
| `AI_DAILY_REQUEST_BUDGET` | Local daily request budget |
| `MONGODB_URI` | Optional MongoDB connection URI |
| `MONGODB_DATABASE` | MongoDB database name |
| `DEPLOYMENT_PROVIDER_URL` | Optional deployment adapter URL |
| `DEPLOYMENT_PROVIDER_TOKEN` | Optional deployment adapter token |

## Run the ttkbootstrap desktop application

The optional native desktop client is a separate application from the Reflex web interface. It connects to the same REST backend; therefore, start the backend first and keep it running.

### 1. Install desktop dependencies

From the project root (Python 3.12 or newer):

```bash
uv sync --extra desktop
```

This installs the optional `ttkbootstrap` and Pillow dependencies in the project environment. If `uv` is not installed, follow the installation steps above.

### 2. Configure exactly the provider key you intend to use

The desktop application never stores or requests an API key. Keys stay in the backend `.env` file. You may configure only one provider key, or both if you want to switch between them. For Gemini, set:

```dotenv
AI_PROVIDER=gemini
GEMINI_API_KEY=your-gemini-api-key
```

For Groq, set:

```dotenv
AI_PROVIDER=groq
GROQ_API_KEY=your-groq-api-key
```

If both keys are present, the desktop's single **Provider** selector in the top bar chooses which configured key is used for generation. The choice applies globally to Studio and the AI Builder. Selecting Groq uses `GROQ_API_KEY`; selecting Gemini uses `GEMINI_API_KEY`. The selected provider must have its matching key configured on the backend. Do not paste API keys into the desktop UI, source code, or commit `.env`.

### 3. Start the backend (Terminal 1)

From the project root:

```bash
uv run reflex run
```

Keep this terminal open. The desktop client uses the REST API at `http://127.0.0.1:8000` by default. You can check the backend at `http://127.0.0.1:8000/api/salud` and open API docs at `http://127.0.0.1:8000/api/docs`.

### 4. Start the desktop app (Terminal 2)

Open a second terminal, change to the same project root, and run:

```bash
uv run --extra desktop python -m specora_desktop
```

To connect to another REST backend URL:

```bash
uv run --extra desktop python -m specora_desktop --url http://127.0.0.1:8000
```

The native Specora window should open. Use the language selector in the top bar to switch between English, Spanish and Catalan. Use the single provider selector in the same bar to choose Gemini or Groq; the selected provider is shared by the desktop's Studio and AI Builder. Web and desktop language choices are independent.

### Troubleshooting

| Problem | What to check |
|---|---|
| `No module named ttkbootstrap` | Run `uv sync --extra desktop` from the project root. |
| Connection refused / offline status | Start the backend in Terminal 1 and verify port 8000. |
| Missing-key error | Check that the selected provider's matching key (`GEMINI_API_KEY` or `GROQ_API_KEY`) is present in the backend `.env`. |
| Wrong provider is used | Change the one Provider selector in the desktop top bar; the selected value is sent with generation requests. |
| Wrong server | Restart the desktop with `--url http://127.0.0.1:8000` or your backend URL. |

Stop the desktop window normally, then stop the backend with `Ctrl+C`.

## Final verification notes

The source tree has been checked for Python syntax errors, the stylesheet has been checked for the previously reported escaped-newline corruption, and the desktop locale mapping and single global provider selector have source-level regression checks. Full runtime/UI and provider integration tests must be run on the target machine after installing dependencies (`uv sync --extra desktop --group dev`); this build environment could not reach PyPI. The language selector is functional, but some page copy, dynamic status/error messages and dialogs may still remain in Spanish where a translation entry is not yet defined.
