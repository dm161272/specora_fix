# Specora — Guía de instalación y uso

Specora es un espacio de trabajo para diseñar especificaciones de API con Python y Reflex. Permite generar y validar contratos de API, guardar versiones, exportar OpenAPI en JSON/YAML y crear la estructura de un proyecto FastAPI + React. También incorpora una API REST independiente.

## Requisitos

- Python 3.12 o posterior.
- Gestor de paquetes [uv](https://docs.astral.sh/uv/).
- Una clave de Gemini o Groq para la generación mediante IA (opcional para editar y validar manualmente).
- MongoDB es opcional. Sin MongoDB se utiliza un repositorio en memoria y los datos se pierden al detener el proceso.

## Instalación completa

### 1. Obtener el código

Clona el repositorio y entra en su carpeta:

```bash
git clone <repository-url>
cd specora
```

Si has recibido un ZIP, descomprímelo y abre una terminal dentro de la carpeta `specora`.

### 2. Instalar uv

**macOS / Linux**
```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

**Windows PowerShell**
```powershell
irm https://astral.sh/uv/install.ps1 | iex
```

Cierra y vuelve a abrir la terminal si fuera necesario. Comprueba la instalación:

```bash
uv --version
```

### 3. Crear el entorno e instalar dependencias

Desde la raíz del proyecto:

```bash
uv sync
```

`uv` creará el entorno virtual e instalará las dependencias definidas en `pyproject.toml` y `uv.lock`.

### 4. Crear y configurar `.env`

**macOS / Linux**
```bash
cp .env.example .env
```

**Windows PowerShell**
```powershell
Copy-Item .env.example .env
```

Edita `.env` con un editor de texto. Para utilizar Gemini:

```dotenv
AI_PROVIDER=gemini
GEMINI_API_KEY=tu-clave-de-gemini
GEMINI_MODEL=gemini-3.8-flash
```

Para utilizar Groq:

```dotenv
AI_PROVIDER=groq
GROQ_API_KEY=tu-clave-de-groq
GROQ_MODEL=openai/gpt-oss-20b
Groq utiliza el endpoint asíncrono Chat Completions (`/openai/v1/chat/completions`), no el endpoint Responses de OpenAI. Las interfaces de escritorio y Reflex comparten la misma configuración del proveedor en el servidor. Si Groq devuelve HTTP 404, comprueba que `GROQ_MODEL` sea un identificador de modelo activo en Groq Console.

```

Puedes configurar ambas claves y cambiar de proveedor desde Studio. Las claves se guardan en el servidor, dentro de `.env`; no las introduzcas en el código del navegador ni las publiques en el repositorio.

### 5. (Opcional) Configurar MongoDB

Sin `MONGODB_URI`, Specora funciona con almacenamiento temporal en memoria. Para conservar especificaciones, versiones y registros de API, inicia MongoDB y añade:

```dotenv
MONGODB_URI=mongodb://localhost:27017
MONGODB_DATABASE=specora
```

### 6. Iniciar la aplicación

```bash
uv run reflex run
```

Abre en el navegador:

- Aplicación web: http://localhost:3000
- Documentación REST: http://localhost:8000/api/docs
- Esquema OpenAPI: http://localhost:8000/api/openapi.json

Para detener el servidor, pulsa `Ctrl+C`.

## Funcionalidades principales

- Generación de especificaciones con Gemini o Groq.
- Validación de contratos y almacenamiento de versiones.
- Biblioteca de especificaciones y registro de APIs/proyectos.
- Exportación OpenAPI en JSON y YAML.
- Generación y descarga ZIP de proyectos FastAPI + React.
- API REST para gestionar especificaciones y vistas previas simuladas.
- Selector de idioma de interfaz: inglés, español y catalán.

## Ejecutar la API REST por separado

Por defecto, Reflex monta las rutas REST en su servidor backend. Para iniciar la API como proceso independiente:

```bash
uv run uvicorn specora.api_main:app --host 0.0.0.0 --port 8000
```

Si ejecutas ambos procesos a la vez, cambia `backend_port` en `rxconfig.py` para evitar conflictos de puertos.

## Pruebas

```bash
uv run pytest
```

## Seguridad y notas operativas

- No publiques `.env`, claves de API, credenciales de base de datos ni secretos.
- El repositorio en memoria está pensado para desarrollo y demostraciones, no para producción.
- Los proyectos generados son código fuente: Specora no los ejecuta ni despliega automáticamente.
- Las vistas previas son simulaciones; no significan que la API generada esté en ejecución.
- Configura `DEPLOYMENT_PROVIDER_URL` y `DEPLOYMENT_PROVIDER_TOKEN` solo si dispones de un adaptador de despliegue compatible.

## Estructura del proyecto

```text
specora/
  api/                 Rutas REST
  pages/               Páginas Reflex
  services/            IA, validación, persistencia y generación
  state.py             Estado de sesión
  ui.py                Componentes compartidos y selector de idioma
specora_desktop/       Cliente de escritorio opcional
assets/                Logotipo y hoja de estilos
tests/                 Pruebas automatizadas
```

## Variables de configuración

| Variable | Función |
|---|---|
| `AI_PROVIDER` | Proveedor predeterminado: `gemini` o `groq` |
| `GEMINI_API_KEY` | Clave de Gemini |
| `GEMINI_MODEL` | Identificador del modelo Gemini |
| `GROQ_API_KEY` | Clave de Groq |
| `GROQ_MODEL` | Identificador del modelo Groq |
| `AI_DAILY_REQUEST_BUDGET` | Presupuesto diario local de solicitudes |
| `MONGODB_URI` | URI opcional de MongoDB |
| `MONGODB_DATABASE` | Nombre de la base de datos |
| `DEPLOYMENT_PROVIDER_URL` | URL opcional del adaptador de despliegue |
| `DEPLOYMENT_PROVIDER_TOKEN` | Token del adaptador de despliegue |

## Ejecutar la aplicación de escritorio ttkbootstrap

El cliente nativo de escritorio es una aplicación independiente de la interfaz web Reflex. Se conecta al mismo backend REST; por tanto, inicia primero el backend y mantenlo en ejecución.

### 1. Instalar las dependencias de escritorio

Desde la raíz del proyecto (Python 3.12 o posterior):

```bash
uv sync --extra desktop
```

Esto instala las dependencias opcionales `ttkbootstrap` y Pillow en el entorno del proyecto. Si todavía no tienes `uv`, sigue los pasos de instalación anteriores.

### 2. Configurar únicamente la clave del proveedor que quieras utilizar

La aplicación de escritorio nunca almacena ni solicita claves API. Las claves permanecen en el archivo `.env` del backend. Puedes configurar una sola clave o las dos si quieres alternar entre proveedores. Para Gemini:

```dotenv
AI_PROVIDER=gemini
GEMINI_API_KEY=tu-clave-de-gemini
```

Para Groq:

```dotenv
AI_PROVIDER=groq
GROQ_API_KEY=tu-clave-de-groq
```

Si configuras ambas claves, el único selector **Proveedor** de la barra superior del escritorio elige qué clave configurada se utiliza para generar contenido. La selección es global para Studio y el Creador IA. Al elegir Groq se utiliza `GROQ_API_KEY`; al elegir Gemini se utiliza `GEMINI_API_KEY`. El proveedor seleccionado debe tener su clave correspondiente configurada en el backend. No pegues claves API en la interfaz de escritorio ni en el código, y nunca publiques `.env`.

### 3. Iniciar el backend (Terminal 1)

Desde la raíz del proyecto:

```bash
uv run reflex run
```

Mantén este terminal abierto. Por defecto, el cliente de escritorio utiliza la API REST en `http://127.0.0.1:8000`. Puedes comprobar el backend en `http://127.0.0.1:8000/api/salud` y consultar la documentación en `http://127.0.0.1:8000/api/docs`.

### 4. Iniciar la aplicación de escritorio (Terminal 2)

Abre un segundo terminal, entra en la misma raíz del proyecto y ejecuta:

```bash
uv run --extra desktop python -m specora_desktop
```

Para conectarte a otra URL de backend REST:

```bash
uv run --extra desktop python -m specora_desktop --url http://127.0.0.1:8000
```

Se abrirá la ventana nativa de Specora. Utiliza el selector de idioma de la barra superior para cambiar entre inglés, español y catalán. Utiliza el único selector de proveedor de esa misma barra para elegir Gemini o Groq; la selección se comparte entre Studio y el Creador IA del escritorio. La selección de idioma web y escritorio es independiente.

### Solución de problemas

| Problema | Qué comprobar |
|---|---|
| `No module named ttkbootstrap` | Ejecuta `uv sync --extra desktop` desde la raíz del proyecto. |
| Conexión rechazada / sin conexión | Inicia el backend en el Terminal 1 y comprueba el puerto 8000. |
| Error de clave ausente | Comprueba que la clave del proveedor seleccionado (`GEMINI_API_KEY` o `GROQ_API_KEY`) esté en el `.env` del backend. |
| Se utiliza otro proveedor | Cambia el único selector Proveedor de la barra superior; el valor elegido se envía en las peticiones de generación. |
| Servidor incorrecto | Reinicia el escritorio con `--url http://127.0.0.1:8000` o la URL de tu backend. |

Cierra la ventana de escritorio normalmente y detén el backend con `Ctrl+C`.

## Notas de verificación final

Se ha comprobado la sintaxis de Python, la hoja de estilos frente al error anterior de saltos de línea escapados, el mapeo de idiomas del escritorio y la existencia de un único selector global de proveedor mediante comprobaciones estáticas. Las pruebas completas de ejecución, interfaz y proveedores deben realizarse en el equipo de destino después de instalar las dependencias (`uv sync --extra desktop --group dev`); este entorno de construcción no pudo acceder a PyPI. El selector de idioma funciona, pero algunos textos de páginas, mensajes dinámicos y diálogos pueden seguir en español si todavía no tienen una traducción definida.
