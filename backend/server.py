import os
import sys
import asyncio
import threading
import logging
from contextlib import asynccontextmanager
from glob import glob
from datetime import datetime
from pydantic import BaseModel, Field
from typing import List, Dict, Any, Optional

import uvicorn
from fastapi import Body, FastAPI, HTTPException, Query, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from starlette.concurrency import run_in_threadpool

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

# Configuración del Logger
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(threadName)s - %(levelname)s - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
logger = logging.getLogger(__name__)

# --- Componentes del Proyecto ---
from agents.base_agent import MEXICO_STATES
from agents.indeed_agent import IndeedAgent
from agents.computrabajo_agent import ComputrabajoAgent
from agents.occ_agent import OccAgent
from core.cv_generator import CVGenerator
from core.database import DatabaseManager
from core.matcher import VacancyMatcher

# --- Configuración Central de Agentes ---
AGENTS_CONFIG = {
    'occ_mundial': {'class': OccAgent, 'display_name': 'OCC Mundial', 'requires_cookies': False, 'supports_cookies': True},
    'indeed': {'class': IndeedAgent, 'display_name': 'Indeed', 'requires_cookies': False, 'supports_cookies': False},
    'computrabajo': {'class': ComputrabajoAgent, 'display_name': 'Computrabajo', 'requires_cookies': False, 'supports_cookies': False},
}

# --- Estado en memoria de los agentes ---
active_agents: Dict[str, Dict[str, Any]] = {}


# --- Gestor de Conexiones WebSocket ---
class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []
        self._loop: Optional[asyncio.AbstractEventLoop] = None

    def set_loop(self, loop: asyncio.AbstractEventLoop):
        self._loop = loop

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self._loop = asyncio.get_running_loop()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)

    async def broadcast(self, message: dict):
        for connection in list(self.active_connections):
            try:
                await connection.send_json(message)
            except Exception:
                self.disconnect(connection)

    def broadcast_threadsafe(self, message: dict) -> bool:
        """Programa el broadcast en el loop del servidor desde hilos de agentes."""
        loop = self._loop
        if loop is None or loop.is_closed():
            logger.debug("Broadcast WebSocket omitido: no hay loop del servidor activo.")
            return False
        asyncio.run_coroutine_threadsafe(self.broadcast(message), loop)
        return True


manager = ConnectionManager()


# --- Lógica de la base de datos y generador ---
def read_sql_file(filepath: str) -> str:
    with open(filepath, 'r', encoding='utf-8') as f:
        return f.read()


schema_sql = read_sql_file(os.path.join(BASE_DIR, 'core', 'database', 'schema.sql'))
migration_sql = read_sql_file(os.path.join(BASE_DIR, 'core', 'database', 'migration.sql'))

db_manager = DatabaseManager()
db_manager.setup_database(schema_sql, migration_sql)
cv_generator = CVGenerator()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    manager.set_loop(asyncio.get_running_loop())
    yield
    for entry in active_agents.values():
        thread = entry.get('thread')
        agent = entry.get('agent')
        if thread and thread.is_alive() and agent:
            agent.stop()


# --- Inicialización de la Aplicación FastAPI ---
app = FastAPI(title="JobHunter API", lifespan=lifespan)

# --- CORS Middleware ---
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class StartAgentRequest(BaseModel):
    headless: bool = True
    keywords: Optional[str] = None
    states: Optional[List[str]] = None
    days_ago: int = 3
    max_pages: int = 5


class VacanciesQuery(BaseModel):
    limit: int = 10
    offset: int = 0
    status: str = 'activa'
    profile_id: Optional[int] = None
    sort_by: str = 'fecha'  # 'fecha' | 'match' | 'salario'

    # Filtros
    puesto: Optional[str] = None
    sitio_web: Optional[List[str]] = Field(default_factory=list)
    empresas: Optional[List[str]] = Field(default_factory=list)
    empresas_excluidas: Optional[List[str]] = Field(default_factory=list)
    ubicacion: Optional[List[str]] = Field(default_factory=list)
    modalidades: Optional[List[str]] = Field(default_factory=list)
    niveles_experiencia: Optional[List[str]] = Field(default_factory=list)
    exp_min: Optional[int] = None
    exp_max: Optional[int] = None
    salario_min: Optional[float] = None
    salario_max: Optional[float] = None
    habilidades: Optional[List[str]] = Field(default_factory=list)
    areas_especializacion: Optional[List[str]] = Field(default_factory=list)
    idiomas: Optional[List[str]] = Field(default_factory=list)
    educacion: Optional[List[str]] = Field(default_factory=list)
    fecha_inicio: Optional[int] = None
    fecha_fin: Optional[int] = None


class ProfilePayload(BaseModel):
    name: str
    is_default: bool = False
    full_name: str
    headline: Optional[str] = ""
    email: Optional[str] = ""
    phone: Optional[str] = ""
    location: Optional[str] = ""
    linkedin_url: Optional[str] = ""
    github_url: Optional[str] = ""
    portfolio_url: Optional[str] = ""
    summary: Optional[str] = ""
    years_experience: int = 0
    preferred_modalities: List[str] = Field(default_factory=list)
    min_salary: Optional[float] = None
    skills: List[str] = Field(default_factory=list)
    experience: List[Dict[str, Any]] = Field(default_factory=list)
    projects: List[Dict[str, Any]] = Field(default_factory=list)
    education: List[Dict[str, Any]] = Field(default_factory=list)
    languages: List[Dict[str, Any]] = Field(default_factory=list)
    certifications: List[str] = Field(default_factory=list)


class CVRenderRequest(BaseModel):
    profile_id: Optional[int] = None
    template_style: str = "ats_classic"
    custom_summary: Optional[str] = None
    extra_keywords: List[str] = Field(default_factory=list)


# --- Endpoints de Salud y Agentes ---
@app.get("/api/health")
async def health_check():
    """Verifica el estado del servidor y la base de datos."""
    total_vacancies = await run_in_threadpool(db_manager.count_all_vacancies)
    return {"status": "ok", "total_vacancies": total_vacancies}


@app.get("/api/agents/states")
async def get_agent_states():
    """Devuelve el catálogo estándar de estados de México para configurar búsquedas."""
    return {"states": MEXICO_STATES}


@app.get("/api/agents")
async def get_agents_status():
    """Devuelve la lista de agentes disponibles, su configuración por defecto, métricas y logs recientes."""
    response = []
    cookies_dir = os.path.join(BASE_DIR, 'cookies')
    for name, config in AGENTS_CONFIG.items():
        cookie_status = "No necesita"
        if config.get('supports_cookies'):
            cookie_files = glob(os.path.join(cookies_dir, f"{name}_*.csv"))
            if cookie_files:
                latest_file = max(cookie_files, key=os.path.getctime)
                mod_time = datetime.fromtimestamp(os.path.getmtime(latest_file))
                cookie_status = f"Disponible ({mod_time.strftime('%Y-%m-%d')})"
            else:
                cookie_status = "No disponibles" if config['requires_cookies'] else "Opcional (sin archivo)"

        entry = active_agents.get(name)
        is_running = bool(entry and entry['thread'].is_alive())
        agent_obj = entry['agent'] if entry else None
        last_error = agent_obj.last_error if agent_obj and not is_running else None
        status = "running" if is_running else ("error" if last_error else "stopped")
        AgentClass = config['class']

        response.append({
            "name": name,
            "display_name": config['display_name'],
            "requires_cookies": config['requires_cookies'],
            "cookie_status": cookie_status,
            "status": status,
            "last_error": last_error,
            "default_config": AgentClass.get_default_search_config(),
            "stats": dict(agent_obj.stats) if agent_obj else {"found": 0, "saved": 0, "skipped": 0, "current_state": "", "current_page": 0},
            "recent_logs": list(agent_obj.recent_logs) if agent_obj else [],
        })
    return response


@app.get("/api/agents/{agent_name}/logs")
async def get_agent_logs(agent_name: str):
    if agent_name not in AGENTS_CONFIG:
        raise HTTPException(status_code=404, detail="Agente no encontrado.")
    entry = active_agents.get(agent_name)
    if not entry:
        return {"stats": {"found": 0, "saved": 0, "skipped": 0, "current_state": "", "current_page": 0}, "logs": []}
    agent_obj = entry['agent']
    return {"stats": dict(agent_obj.stats), "logs": list(agent_obj.recent_logs)}


@app.post("/api/agents/{agent_name}/start")
async def start_agent(agent_name: str, payload: StartAgentRequest = Body(default_factory=StartAgentRequest)):
    """Inicia un agente de scraping con parámetros personalizados en un hilo separado."""
    if agent_name not in AGENTS_CONFIG:
        raise HTTPException(status_code=404, detail="Agente no encontrado.")
    if agent_name in active_agents and active_agents[agent_name]['thread'].is_alive():
        raise HTTPException(status_code=409, detail="El agente ya está en ejecución.")

    AgentClass = AGENTS_CONFIG[agent_name]['class']
    search_config = {
        "keywords": payload.keywords,
        "states": payload.states,
        "days_ago": payload.days_ago,
        "max_pages": payload.max_pages,
    }
    agent_instance = AgentClass(
        db_manager=db_manager,
        connection_manager=manager,
        headless=payload.headless,
        search_config=search_config,
    )

    thread = threading.Thread(
        target=agent_instance.run,
        name=f"Agent-{agent_name}",
        daemon=True
    )
    active_agents[agent_name] = {'thread': thread, 'agent': agent_instance}
    thread.start()

    return {"status": "ok", "message": f"Agente {agent_name} iniciado."}


@app.post("/api/agents/{agent_name}/stop")
async def stop_agent(agent_name: str):
    """Detiene un agente de scraping en ejecución."""
    if agent_name not in AGENTS_CONFIG:
        raise HTTPException(status_code=404, detail="Agente no encontrado.")
    if agent_name not in active_agents or not active_agents[agent_name]['thread'].is_alive():
        raise HTTPException(status_code=409, detail="El agente no está en ejecución.")

    agent_instance = active_agents[agent_name]['agent']
    agent_instance.stop()

    return {"status": "ok", "message": f"Señal de detención enviada a {agent_name}."}


# --- Endpoint WebSocket ---
@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket)


# --- Endpoints de Vacantes y Match ---
@app.get("/api/filters/options")
async def get_filter_options():
    """Endpoint para obtener las opciones para los filtros de la UI."""
    return await run_in_threadpool(db_manager.get_filter_options)


def _resolve_profile(profile_id: Optional[int]) -> Optional[Dict[str, Any]]:
    if profile_id is not None:
        return db_manager.get_profile(profile_id)
    return db_manager.get_default_profile()


@app.post("/api/vacancies")
async def get_vacancies_list(query: VacanciesQuery):
    """Endpoint paginado con filtros, cálculo de match y ordenamiento inteligente."""
    filters_dict = query.model_dump(exclude_none=True, exclude={'limit', 'offset', 'status', 'profile_id', 'sort_by'})

    profile = await run_in_threadpool(_resolve_profile, query.profile_id)
    total = await run_in_threadpool(db_manager.count_vacancies, filters=filters_dict, status=query.status)

    if query.sort_by == 'match' and profile:
        all_items = await run_in_threadpool(
            db_manager.get_vacancies,
            filters=filters_dict,
            status=query.status,
            sort_by='fecha',
            fetch_all=True,
        )
        for item in all_items:
            m = VacancyMatcher.calculate_match(profile, item)
            item['match_score'] = m['score']
            item['matched_skills'] = m['matched_skills']
            item['missing_skills'] = m['missing_skills']
            item.pop('descripcion_cruda', None)
        all_items.sort(key=lambda x: (x.get('match_score') or 0, x.get('fecha_publicacion') or 0, x.get('id_vacante') or 0), reverse=True)
        items = all_items[query.offset:query.offset + query.limit]
    else:
        items = await run_in_threadpool(
            db_manager.get_vacancies,
            filters=filters_dict,
            status=query.status,
            limit=query.limit,
            offset=query.offset,
            sort_by=query.sort_by,
            fetch_all=False,
        )
        if profile:
            for item in items:
                m = VacancyMatcher.calculate_match(profile, item)
                item['match_score'] = m['score']
                item['matched_skills'] = m['matched_skills']
                item['missing_skills'] = m['missing_skills']

    vacancy_ids = [item['id_vacante'] for item in items]
    latest_cvs = await run_in_threadpool(db_manager.get_latest_cvs_by_vacancy_ids, vacancy_ids)
    for item in items:
        item['latest_cv'] = latest_cvs.get(item['id_vacante'])

    return {"items": items, "total": total, "active_profile_id": profile["id_profile"] if profile else None}


@app.get("/api/vacancies/{id_vacante}")
async def get_vacancy_detail(id_vacante: int, profile_id: Optional[int] = Query(default=None)):
    details = await run_in_threadpool(db_manager.get_vacancy_details, id_vacante=id_vacante)
    if not details:
        raise HTTPException(status_code=404, detail="Vacante no encontrada")

    profile = await run_in_threadpool(_resolve_profile, profile_id)
    if profile:
        details['match'] = VacancyMatcher.calculate_match(profile, details)
        details['active_profile_id'] = profile['id_profile']
    else:
        details['match'] = None
        details['active_profile_id'] = None

    details['generated_cvs'] = await run_in_threadpool(db_manager.list_generated_cvs_for_vacancy, id_vacante)
    return details


@app.patch("/api/vacancies/{id_vacante}/status")
async def update_vacancy_status(id_vacante: int, payload: Dict[str, str] = Body(...)):
    new_status = payload.get("status")
    if new_status not in ['activa', 'expirada', 'eliminada', 'postulado']:
        raise HTTPException(status_code=400, detail="Estado no válido")

    success = await run_in_threadpool(db_manager.update_vacancy_status, id_vacante=id_vacante, new_status=new_status)
    if not success:
        raise HTTPException(status_code=404, detail="Vacante no encontrada para actualizar")
    return {"status": "ok", "message": f"Estado de la vacante actualizado a '{new_status}'"}


@app.post("/api/empresas/bloquear")
async def block_company(payload: Dict[str, str] = Body(...)):
    company_name = payload.get("nombre")
    if not company_name:
        raise HTTPException(status_code=400, detail="Nombre de empresa requerido")
    await run_in_threadpool(db_manager.block_company, company_name=company_name)
    return {"status": "ok", "message": f"Empresa '{company_name}' bloqueada."}


@app.get("/api/companies/postulated")
async def get_postulated_companies_list():
    """Devuelve una lista de nombres de empresas a las que ya se ha postulado."""
    return await run_in_threadpool(db_manager.get_postulated_companies)


@app.post("/api/vacancies/{id_vacante}/hide")
async def hide_vacancy(id_vacante: int):
    """Marca una vacante como oculta para el usuario."""
    await run_in_threadpool(db_manager.hide_vacancy, id_vacante=id_vacante)
    return {"status": "ok", "message": f"Vacante {id_vacante} ocultada."}


# --- Endpoints de Perfiles de CV ---
@app.get("/api/profiles")
async def list_profiles():
    return await run_in_threadpool(db_manager.list_profiles)


@app.post("/api/profiles")
async def create_profile(payload: ProfilePayload):
    return await run_in_threadpool(db_manager.create_profile, payload.model_dump())


@app.get("/api/profiles/{id_profile}")
async def get_profile(id_profile: int):
    profile = await run_in_threadpool(db_manager.get_profile, id_profile)
    if not profile:
        raise HTTPException(status_code=404, detail="Perfil no encontrado")
    return profile


@app.put("/api/profiles/{id_profile}")
async def update_profile(id_profile: int, payload: ProfilePayload):
    updated = await run_in_threadpool(db_manager.update_profile, id_profile, payload.model_dump())
    if not updated:
        raise HTTPException(status_code=404, detail="Perfil no encontrado")
    return updated


@app.delete("/api/profiles/{id_profile}")
async def delete_profile(id_profile: int):
    deleted = await run_in_threadpool(db_manager.delete_profile, id_profile)
    if not deleted:
        raise HTTPException(status_code=404, detail="Perfil no encontrado")
    return {"status": "ok"}


@app.post("/api/profiles/{id_profile}/set-default")
async def set_default_profile(id_profile: int):
    ok = await run_in_threadpool(db_manager.set_default_profile, id_profile)
    if not ok:
        raise HTTPException(status_code=404, detail="Perfil no encontrado")
    return {"status": "ok"}


@app.post("/api/profiles/{id_profile}/duplicate")
async def duplicate_profile(id_profile: int):
    dup = await run_in_threadpool(db_manager.duplicate_profile, id_profile)
    if not dup:
        raise HTTPException(status_code=404, detail="Perfil no encontrado")
    return dup


# --- Endpoints de Generación de CV por Vacante ---
@app.post("/api/vacancies/{id_vacante}/cv/preview")
async def preview_tailored_cv(id_vacante: int, payload: CVRenderRequest = Body(default_factory=CVRenderRequest)):
    vacancy = await run_in_threadpool(db_manager.get_vacancy_details, id_vacante)
    if not vacancy:
        raise HTTPException(status_code=404, detail="Vacante no encontrada")

    profile = await run_in_threadpool(_resolve_profile, payload.profile_id)
    if not profile:
        raise HTTPException(status_code=400, detail="Primero crea un perfil de CV en 'Mi Perfil / CVs'.")

    context = await run_in_threadpool(
        cv_generator.build_tailored_context,
        profile,
        vacancy,
        payload.custom_summary,
        payload.extra_keywords,
    )
    html = await run_in_threadpool(cv_generator.render_html, context, payload.template_style)
    return {
        "html": html,
        "tailored_summary": context["tailored_summary"],
        "match": context["match"],
        "ordered_skills": context["ordered_skills"],
    }


@app.post("/api/vacancies/{id_vacante}/cv/generate")
async def generate_tailored_cv_pdf(id_vacante: int, payload: CVRenderRequest = Body(default_factory=CVRenderRequest)):
    vacancy = await run_in_threadpool(db_manager.get_vacancy_details, id_vacante)
    if not vacancy:
        raise HTTPException(status_code=404, detail="Vacante no encontrada")

    profile = await run_in_threadpool(_resolve_profile, payload.profile_id)
    if not profile:
        raise HTTPException(status_code=400, detail="Primero crea un perfil de CV en 'Mi Perfil / CVs'.")

    generated_meta = await run_in_threadpool(
        cv_generator.generate_pdf,
        profile,
        vacancy,
        payload.template_style,
        payload.custom_summary,
        payload.extra_keywords,
    )
    saved = await run_in_threadpool(db_manager.save_generated_cv, generated_meta)
    saved.pop("html_content", None)
    return saved


@app.get("/api/vacancies/{id_vacante}/cvs")
async def list_vacancy_cvs(id_vacante: int):
    return await run_in_threadpool(db_manager.list_generated_cvs_for_vacancy, id_vacante)


@app.get("/api/cvs/{id_cv}/download")
async def download_generated_cv(id_cv: int):
    cv_record = await run_in_threadpool(db_manager.get_generated_cv, id_cv)
    if not cv_record:
        raise HTTPException(status_code=404, detail="CV generado no encontrado")
    file_path = cv_record["file_path"]
    if not os.path.isfile(file_path):
        raise HTTPException(status_code=404, detail="Archivo PDF no encontrado en disco")
    return FileResponse(path=file_path, media_type="application/pdf", filename=cv_record["file_name"])


@app.get("/api/cvs/{id_cv}/preview")
async def preview_saved_cv(id_cv: int):
    cv_record = await run_in_threadpool(db_manager.get_generated_cv, id_cv)
    if not cv_record:
        raise HTTPException(status_code=404, detail="CV generado no encontrado")
    return HTMLResponse(content=cv_record.get("html_content") or "")


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8090)
