# Specora — Guia d’instal·lació i ús

Specora és un entorn de treball per dissenyar especificacions d’API amb Python i Reflex. Permet generar i validar contractes d’API, desar-ne versions, exportar OpenAPI en JSON/YAML i crear l’estructura d’un projecte FastAPI + React. També incorpora una API REST independent.

## Requisits

- Python 3.12 o posterior.
- Gestor de paquets [uv](https://docs.astral.sh/uv/).
- Una clau de Gemini o Groq per generar contingut amb IA (opcional per editar i validar manualment).
- MongoDB és opcional. Sense MongoDB s’utilitza un repositori en memòria i les dades es perden quan s’atura el procés.

## Instal·lació completa

### 1. Obtenir el codi

Clona el repositori i entra a la carpeta:

```bash
git clone <repository-url>
cd specora
```

Si has rebut un ZIP, descomprimeix-lo i obre un terminal dins la carpeta `specora`.

### 2. Instal·lar uv

**macOS / Linux**
```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

**Windows PowerShell**
```powershell
irm https://astral.sh/uv/install.ps1 | iex
```

Si cal, tanca i torna a obrir el terminal. Verifica la instal·lació:

```bash
uv --version
```

### 3. Crear l’entorn i instal·lar les dependències

Des de l’arrel del projecte:

```bash
uv sync
```

`uv` crearà l’entorn virtual i instal·larà les dependències declarades a `pyproject.toml` i `uv.lock`.

### 4. Crear i configurar `.env`

**macOS / Linux**
```bash
cp .env.example .env
```

**Windows PowerShell**
```powershell
Copy-Item .env.example .env
```

Edita `.env` amb un editor de text. Per utilitzar Gemini:

```dotenv
AI_PROVIDER=gemini
GEMINI_API_KEY=la-teva-clau-de-gemini
GEMINI_MODEL=gemini-3.8-flash
```

Per utilitzar Groq:

```dotenv
AI_PROVIDER=groq
GROQ_API_KEY=la-teva-clau-de-groq
GROQ_MODEL=openai/gpt-oss-20b
Groq utilitza l’endpoint asíncron Chat Completions (`/openai/v1/chat/completions`), no l’endpoint Responses d’OpenAI. Les interfícies d’escriptori i Reflex comparteixen la mateixa configuració del proveïdor al servidor. Si Groq retorna HTTP 404, comprova que `GROQ_MODEL` sigui un identificador de model actiu a Groq Console.

```

Pots configurar totes dues claus i canviar de proveïdor des de Studio. Les claus es desen al servidor, dins de `.env`; no les incorporis al codi del navegador ni les publiquis al repositori.

### 5. (Opcional) Configurar MongoDB

Sense `MONGODB_URI`, Specora funciona amb emmagatzematge temporal en memòria. Per conservar especificacions, versions i registres d’API, inicia MongoDB i afegeix:

```dotenv
MONGODB_URI=mongodb://localhost:27017
MONGODB_DATABASE=specora
```

### 6. Iniciar l’aplicació

```bash
uv run reflex run
```

Obre al navegador:

- Aplicació web: http://localhost:3000
- Documentació REST: http://localhost:8000/api/docs
- Esquema OpenAPI: http://localhost:8000/api/openapi.json

Per aturar el servidor, prem `Ctrl+C`.

## Funcionalitats principals

- Generació d’especificacions amb Gemini o Groq.
- Validació de contractes i emmagatzematge de versions.
- Biblioteca d’especificacions i registre d’APIs/projectes.
- Exportació OpenAPI en JSON i YAML.
- Generació i baixada ZIP de projectes FastAPI + React.
- API REST per gestionar especificacions i previsualitzacions simulades.
- Selector de llengua de la interfície: anglès, castellà i català.

## Executar l’API REST per separat

Per defecte, Reflex munta les rutes REST al servidor backend. Per iniciar l’API com a procés independent:

```bash
uv run uvicorn specora.api_main:app --host 0.0.0.0 --port 8000
```

Si executes tots dos processos alhora, canvia `backend_port` a `rxconfig.py` per evitar conflictes de ports.

## Proves

```bash
uv run pytest
```

## Seguretat i notes operatives

- No publiquis `.env`, claus d’API, credencials de base de dades ni secrets.
- El repositori en memòria està pensat per a desenvolupament i demostracions, no per a producció.
- Els projectes generats són codi font: Specora no els executa ni els desplega automàticament.
- Les previsualitzacions són simulacions; no indiquen que l’API generada estigui en execució.
- Configura `DEPLOYMENT_PROVIDER_URL` i `DEPLOYMENT_PROVIDER_TOKEN` només si disposes d’un adaptador de desplegament compatible.

## Estructura del projecte

```text
specora/
  api/                 Rutes REST
  pages/               Pàgines Reflex
  services/            IA, validació, persistència i generació
  state.py             Estat de sessió
  ui.py                Components compartits i selector de llengua
specora_desktop/       Client d’escriptori opcional
assets/                Logotip i full d’estils
tests/                 Proves automatitzades
```

## Variables de configuració

| Variable | Funció |
|---|---|
| `AI_PROVIDER` | Proveïdor predeterminat: `gemini` o `groq` |
| `GEMINI_API_KEY` | Clau de Gemini |
| `GEMINI_MODEL` | Identificador del model Gemini |
| `GROQ_API_KEY` | Clau de Groq |
| `GROQ_MODEL` | Identificador del model Groq |
| `AI_DAILY_REQUEST_BUDGET` | Pressupost diari local de sol·licituds |
| `MONGODB_URI` | URI opcional de MongoDB |
| `MONGODB_DATABASE` | Nom de la base de dades |
| `DEPLOYMENT_PROVIDER_URL` | URL opcional de l’adaptador de desplegament |
| `DEPLOYMENT_PROVIDER_TOKEN` | Token de l’adaptador de desplegament |

## Executar l’aplicació d’escriptori ttkbootstrap

El client natiu d’escriptori és una aplicació independent de la interfície web Reflex. Es connecta al mateix backend REST; per tant, inicia primer el backend i deixa’l en execució.

### 1. Instal·lar les dependències d’escriptori

Des de l’arrel del projecte (Python 3.12 o posterior):

```bash
uv sync --extra desktop
```

Això instal·la les dependències opcionals `ttkbootstrap` i Pillow a l’entorn del projecte. Si encara no tens `uv`, segueix els passos d’instal·lació anteriors.

### 2. Configurar només la clau del proveïdor que vulguis utilitzar

L’aplicació d’escriptori mai no desa ni demana claus API. Les claus es queden al fitxer `.env` del backend. Pots configurar una sola clau o totes dues si vols alternar entre proveïdors. Per a Gemini:

```dotenv
AI_PROVIDER=gemini
GEMINI_API_KEY=la-teva-clau-de-gemini
```

Per a Groq:

```dotenv
AI_PROVIDER=groq
GROQ_API_KEY=la-teva-clau-de-groq
```

Si configures totes dues claus, l’únic selector **Proveïdor** de la barra superior de l’escriptori tria quina clau configurada s’utilitza per generar contingut. La selecció és global per a Studio i el Creador IA. En triar Groq s’utilitza `GROQ_API_KEY`; en triar Gemini s’utilitza `GEMINI_API_KEY`. El proveïdor seleccionat ha de tenir la clau corresponent configurada al backend. No enganxis claus API a la interfície d’escriptori ni al codi, i no publiquis mai `.env`.

### 3. Iniciar el backend (Terminal 1)

Des de l’arrel del projecte:

```bash
uv run reflex run
```

Mantén aquest terminal obert. Per defecte, el client d’escriptori utilitza l’API REST a `http://127.0.0.1:8000`. Pots comprovar el backend a `http://127.0.0.1:8000/api/salud` i consultar la documentació a `http://127.0.0.1:8000/api/docs`.

### 4. Iniciar l’aplicació d’escriptori (Terminal 2)

Obre un segon terminal, entra a la mateixa arrel del projecte i executa:

```bash
uv run --extra desktop python -m specora_desktop
```

Per connectar-te a una altra URL de backend REST:

```bash
uv run --extra desktop python -m specora_desktop --url http://127.0.0.1:8000
```

S’obrirà la finestra nativa de Specora. Utilitza el selector d’idioma de la barra superior per canviar entre anglès, castellà i català. Utilitza l’únic selector de proveïdor de la mateixa barra per triar Gemini o Groq; la selecció es comparteix entre Studio i el Creador IA de l’escriptori. La selecció d’idioma web i d’escriptori és independent.

### Resolució de problemes

| Problema | Què cal comprovar |
|---|---|
| `No module named ttkbootstrap` | Executa `uv sync --extra desktop` des de l’arrel del projecte. |
| Connexió rebutjada / sense connexió | Inicia el backend al Terminal 1 i comprova el port 8000. |
| Error de clau absent | Comprova que la clau del proveïdor seleccionat (`GEMINI_API_KEY` o `GROQ_API_KEY`) sigui al `.env` del backend. |
| S’utilitza un altre proveïdor | Canvia l’únic selector Proveïdor de la barra superior; el valor triat s’envia amb les peticions de generació. |
| Servidor incorrecte | Reinicia l’escriptori amb `--url http://127.0.0.1:8000` o amb l’URL del teu backend. |

Tanca la finestra d’escriptori normalment i atura el backend amb `Ctrl+C`.

## Notes de verificació final

S’ha comprovat la sintaxi de Python, el full d’estils per descartar l’error anterior de salts de línia escapats, el mapatge d’idiomes de l’escriptori i l’existència d’un únic selector global de proveïdor mitjançant comprovacions estàtiques. Les proves completes d’execució, interfície i proveïdors s’han de fer a l’equip de destinació després d’instal·lar les dependències (`uv sync --extra desktop --group dev`); aquest entorn de construcció no ha pogut accedir a PyPI. El selector d’idioma funciona, però alguns textos de pàgina, missatges dinàmics i diàlegs poden continuar en castellà si encara no tenen una traducció definida.
