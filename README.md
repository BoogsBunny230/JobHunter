# JobHunter

Sistema local de búsqueda, extracción, filtrado y seguimiento de vacantes de empleo para portales de México (**OCC Mundial**, **Indeed México** y **Computrabajo México**).

## Arquitectura

- **Backend (`backend/`)**: API REST + WebSocket con FastAPI (`server.py`), SQLite con modo WAL (`core/database.py`), extractor local estructurado de habilidades/experiencia/modalidad/beneficios (`core/extractor.py`) y agentes SeleniumBase UC (`agents/`).
- **Frontend (`frontend/`)**: Interfaz web con SvelteKit 2, Svelte 5 y Tailwind CSS v4 conectada al backend en `http://localhost:8090`.

## Cómo iniciar el proyecto en Windows

### Opción rápida (recomendada)
Haz doble clic en `start_jobhunter.bat` o ejecuta desde PowerShell:

```powershell
.\start_jobhunter.ps1
```

Esto abrirá dos consolas (Backend en el puerto `8090` y Frontend en el puerto `5173`) y abrirá automáticamente `http://localhost:5173` en tu navegador.

### Opción manual

1. **Backend**:
```powershell
cd backend
.\venv\Scripts\python.exe -m uvicorn server:app --host 127.0.0.1 --port 8090
```

2. **Frontend** (en otra terminal):
```powershell
cd frontend
npm run dev -- --host localhost --port 5173
```

## Estructura principal

```text
job_crawler_project/
├── backend/
│   ├── agents/              # Agentes de scraping (occ_agent, indeed_agent, computrabajo_agent)
│   ├── cookies/             # Cookies CSV opcionales para OCC Mundial (occ_mundial_*.csv)
│   ├── core/
│   │   ├── browser_manager.py
│   │   ├── database.py
│   │   ├── extractor.py     # Extractor local de habilidades y requisitos
│   │   └── database/        # schema.sql y migration.sql
│   ├── job_hunter.db        # Base de datos SQLite
│   └── server.py            # Servidor FastAPI + WebSocket
├── frontend/
│   └── src/
│       ├── lib/             # Configuración, tipos, store WebSocket y componentes UI
│       └── routes/          # Vistas: /agents, /vacancies, /postulations
├── start_jobhunter.bat
└── start_jobhunter.ps1
```

## Solución de problemas

- **Chrome / ChromeDriver**: Si actualizas Google Chrome y un agente falla al abrir el navegador, actualiza el driver dentro del entorno virtual:
  ```powershell
  .\backend\venv\Scripts\sbase.exe get chromedriver latest
  .\backend\venv\Scripts\sbase.exe get uc_driver latest
  ```
- **Verificación anti-bot**: Si un portal muestra pantalla de verificación humana en modo oculto, inicia el agente desde la interfaz con el botón **Iniciar (Visible)** para revisar la ventana del navegador.
- **API externa opcional de extracción**: El proyecto incluye un extractor local automático (`core/extractor.py`). Si deseas usar un servicio externo compatible, define la variable de entorno `EXTRACTION_API_URL` antes de iniciar el backend.
