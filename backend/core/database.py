# core/database.py
import json
import os
import sqlite3
import logging
import threading
import time
from typing import Dict, List, Any, Optional

logger = logging.getLogger(__name__)

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_DB_PATH = os.path.join(BASE_DIR, 'job_hunter.db')


class DatabaseManager:
    def __init__(self, db_path: str = DEFAULT_DB_PATH):
        self.db_path = db_path
        # Gestor de conexiones por hilo: cada hilo (servidor, agentes de scraping)
        # usa su propia conexión, aislando las transacciones entre sí.
        self._local = threading.local()
        self._connect()

    def _connect(self):
        """Establece la conexión con la base de datos para el hilo actual."""
        try:
            conn = sqlite3.connect(self.db_path, timeout=30)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA busy_timeout = 30000")
            # WAL permite lecturas concurrentes mientras otro hilo escribe.
            conn.execute("PRAGMA journal_mode=WAL")
            # foreign_keys es una configuración por conexión: debe habilitarse en cada una.
            conn.execute("PRAGMA foreign_keys=ON")
            self._local.conn = conn
            logger.info(f"Conectado a la base de datos: {self.db_path} (hilo: {threading.get_ident()})")
        except sqlite3.Error as e:
            logger.critical(f"Error al conectar con la base de datos: {e}")
            raise

    @property
    def conn(self) -> sqlite3.Connection:
        """Devuelve la conexión del hilo actual, creándola si no existe."""
        conn = getattr(self._local, 'conn', None)
        if conn is None:
            self._connect()
            conn = self._local.conn
        return conn

    def _execute_script(self, script: str):
        """Ejecuta un script SQL que puede contener múltiples sentencias."""
        try:
            cursor = self.conn.cursor()
            cursor.executescript(script)
            self.conn.commit()
            logger.info("Script ejecutado exitosamente.")
        except sqlite3.Error as e:
            logger.error(f"Error al ejecutar script SQL: {e}")
            self.conn.rollback()

    def setup_database(self, schema_sql: str, migration_sql: str):
        """Asegura que todas las tablas existan y ejecuta la migración inicial si cat_habilidades está vacía."""
        cursor = self.conn.cursor()
        self._execute_script(schema_sql)

        cursor.execute("SELECT COUNT(*) FROM cat_habilidades")
        skills_count = cursor.fetchone()[0]
        if skills_count == 0:
            logger.info("Catálogo de habilidades vacío. Ejecutando migración inicial...")
            self._execute_script(migration_sql)
        else:
            logger.info("La base de datos ya existe y contiene catálogos.")

        cursor.execute("PRAGMA foreign_keys = ON;")

    def get_catalog_skills(self) -> List[Dict[str, str]]:
        """Devuelve todas las habilidades técnicas del catálogo con su categoría."""
        cursor = self.conn.cursor()
        cursor.execute("SELECT nombre, categoria FROM cat_habilidades ORDER BY categoria, nombre")
        return [{"nombre": row["nombre"], "categoria": row["categoria"]} for row in cursor.fetchall()]

    def count_all_vacancies(self) -> int:
        """Devuelve el total de vacantes registradas en la base de datos."""
        cursor = self.conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM vacantes")
        row = cursor.fetchone()
        return row[0] if row else 0

    def job_exists(self, job_id: str, sitio_web: str, job_url: Optional[str] = None) -> bool:
        """Verifica si una vacante ya existe en la base de datos por ID/sitio o URL."""
        cursor = self.conn.cursor()
        if job_url:
            cursor.execute(
                "SELECT 1 FROM vacantes WHERE (job_id = ? AND sitio_web = ?) OR job_url = ?",
                (job_id, sitio_web, job_url),
            )
        else:
            cursor.execute("SELECT 1 FROM vacantes WHERE job_id = ? AND sitio_web = ?", (job_id, sitio_web))
        return cursor.fetchone() is not None

    def get_or_create_id(self, cursor: sqlite3.Cursor, table: str, id_column: str, value_column: str, value: Any, extra_cols: Dict = None) -> Optional[int]:
        """Obtiene el ID de un valor en una tabla catálogo. Si no existe, lo crea."""
        if value is None:
            return None
        
        query = f"SELECT {id_column} FROM {table} WHERE {value_column} = ?"
        params = [value]
        
        if extra_cols:
            for col, val in extra_cols.items():
                query += f" AND {col} = ?"
                params.append(val)
        
        cursor.execute(query, tuple(params))
        result = cursor.fetchone()

        if result:
            return result[0]
        else:
            cols_to_insert = [value_column]
            vals_to_insert = [value]
            placeholders = ['?']
            if extra_cols:
                cols_to_insert.extend(extra_cols.keys())
                vals_to_insert.extend(extra_cols.values())
                placeholders.extend(['?'] * len(extra_cols))
                
            insert_query = f"INSERT INTO {table} ({', '.join(cols_to_insert)}) VALUES ({', '.join(placeholders)})"
            cursor.execute(insert_query, tuple(vals_to_insert))
            return cursor.lastrowid

    def insert_vacancy(self, data: Dict) -> bool:
        """Inserta una vacante completa y sus relaciones en una transacción."""
        cursor = self.conn.cursor()
        try:
            cursor.execute("BEGIN TRANSACTION")

            # 1. Obtener IDs de catálogos (ahora explícitamente)
            id_estado = self.get_or_create_id(cursor, 'cat_estados', 'id_estado', 'nombre', data.get('estado'))
            id_modalidad = self.get_or_create_id(cursor, 'cat_modalidades_trabajo', 'id_modalidad_trabajo', 'nombre', data.get('modalidad_trabajo'))
            id_contrato = self.get_or_create_id(cursor, 'cat_tipos_contrato', 'id_tipo_contrato', 'nombre', data.get('tipo_contrato'))
            id_experiencia = self.get_or_create_id(cursor, 'cat_niveles_experiencia', 'id_nivel_experiencia', 'nombre', data.get('nivel_experiencia'))
            id_periodicidad = self.get_or_create_id(cursor, 'cat_salario_periodicidades', 'id_salario_periodicidad', 'nombre', data.get('salario_periodicidad'))
            id_educacion = self.get_or_create_id(cursor, 'cat_niveles_educacion', 'id_nivel_educacion', 'nombre', data.get('nivel_educacion'))

            # 2. Insertar en la tabla principal 'vacantes'
            cursor.execute("""
                INSERT INTO vacantes (
                    puesto, empresa, descripcion_cruda, sitio_web, job_id, job_url,
                    fecha_publicacion, fecha_scraping, pais, id_estado, ciudad,
                    id_modalidad_trabajo, id_tipo_contrato, id_nivel_experiencia,
                    anios_exp_min, anios_exp_max, salario_min, salario_max, salario_moneda,
                    id_salario_periodicidad, id_nivel_educacion
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                data.get('puesto'), data.get('empresa'), data.get('descripcion_cruda'), data.get('sitio_web'),
                data.get('job_id'), data.get('job_url'), data.get('fecha_publicacion'), int(time.time()),
                data.get('pais'), id_estado, data.get('ciudad'), id_modalidad, id_contrato, id_experiencia,
                data.get('anios_exp_min'), data.get('anios_exp_max'), data.get('salario_min'),
                data.get('salario_max'), data.get('salario_moneda'), id_periodicidad, id_educacion
            ))
            id_vacante = cursor.lastrowid
            
            # 3. Insertar en tablas de unión (Muchos a Muchos)
            for habilidad in data.get('habilidades_blandas', []):
                cursor.execute("INSERT OR IGNORE INTO habilidades_blandas (id_vacante, habilidad) VALUES (?, ?)", (id_vacante, habilidad))

            for beneficio in data.get('prestaciones_beneficios', []):
                cursor.execute("INSERT OR IGNORE INTO prestaciones_beneficios (id_vacante, beneficio) VALUES (?, ?)", (id_vacante, beneficio))

            for idioma_info in data.get('idiomas', []):
                id_nivel_idioma = self.get_or_create_id(cursor, 'cat_niveles_idioma', 'id_nivel_idioma', 'nombre', idioma_info.get('nivel'))
                cursor.execute("INSERT OR IGNORE INTO vacante_idiomas (id_vacante, idioma, id_nivel_idioma) VALUES (?, ?, ?)",
                               (id_vacante, idioma_info.get('idioma'), id_nivel_idioma))

            for area in data.get('areas_educacion', []):
                id_area_educacion = self.get_or_create_id(cursor, 'cat_areas_educacion', 'id_area_educacion', 'nombre', area)
                if id_area_educacion:
                    cursor.execute("INSERT OR IGNORE INTO vacante_areas_educacion (id_vacante, id_area_educacion) VALUES (?, ?)", (id_vacante, id_area_educacion))

            for categoria, habilidades in data.get('habilidades_tecnicas', {}).items():
                for habilidad in habilidades:
                    id_habilidad = self.get_or_create_id(cursor, 'cat_habilidades', 'id_habilidad', 'nombre', habilidad, {'categoria': categoria})
                    if id_habilidad:
                        cursor.execute("INSERT OR IGNORE INTO vacante_habilidades (id_vacante, id_habilidad) VALUES (?, ?)", (id_vacante, id_habilidad))

            self.conn.commit()
            logger.info(f"Vacante '{data.get('puesto')}' (ID: {data.get('job_id')}) insertada correctamente.")
            return True

        except sqlite3.IntegrityError:
            self.conn.rollback()
            logger.info(f"Vacante duplicada omitida (ID: {data.get('job_id')}, URL: {data.get('job_url')}).")
            return False
        except Exception as e:
            self.conn.rollback()
            logger.error(f"Error en la transacción para la vacante '{data.get('puesto')}'. Se revirtieron los cambios. Error: {e}")
            return False

    def get_filter_options(self) -> Dict:
        """Obtiene valores únicos de las tablas catálogo para poblar los filtros de la UI."""
        cursor = self.conn.cursor()
        options = {}
        
        catalog_queries = {
            'sitios_web': ("SELECT DISTINCT sitio_web FROM vacantes WHERE sitio_web IS NOT NULL ORDER BY sitio_web", False),
            'empresas': ("SELECT DISTINCT empresa FROM vacantes WHERE empresa IS NOT NULL ORDER BY empresa", False),
            'modalidades': ("SELECT nombre FROM cat_modalidades_trabajo ORDER BY nombre", False),
            'niveles_experiencia': ("SELECT nombre FROM cat_niveles_experiencia ORDER BY id_nivel_experiencia", False),
            'habilidades': ("SELECT nombre, categoria FROM cat_habilidades ORDER BY categoria, nombre", True),
            'ubicaciones': ("SELECT DISTINCT ciudad as nombre FROM vacantes WHERE ciudad IS NOT NULL UNION SELECT DISTINCT ce.nombre as nombre FROM vacantes v JOIN cat_estados ce ON v.id_estado = ce.id_estado WHERE ce.nombre IS NOT NULL ORDER BY nombre", False),
            'idiomas': ("SELECT DISTINCT idioma FROM vacante_idiomas ORDER BY idioma", False),
            'niveles_educacion': ("SELECT nombre FROM cat_niveles_educacion ORDER BY nombre", False)
        }
        
        for key, (query, is_special) in catalog_queries.items():
            cursor.execute(query)
            if is_special and key == 'habilidades':
                # Esto es seguro porque sabemos que 'habilidades' devuelve 'nombre' y 'categoria'
                options[key] = [{'label': row['nombre'], 'group': row['categoria']} for row in cursor.fetchall()]
            else:
                # CORRECCIÓN: Acceder al resultado por índice [0] es seguro para todas las consultas de una sola columna,
                # sin importar cómo se llame esa columna.
                options[key] = [row[0] for row in cursor.fetchall() if row[0] is not None]

        return options

    def _build_dynamic_query(self, filters: Dict, status: str, for_counting: bool = False, include_description: bool = False):
        """Helper para construir la consulta de vacantes y el conteo de forma dinámica y segura."""
        
        if for_counting:
            select_clause = "SELECT COUNT(DISTINCT v.id_vacante)"
        else:
            extra_desc = ", v.descripcion_cruda" if include_description else ""
            select_clause = f"""
            SELECT DISTINCT
                v.id_vacante, v.puesto, v.sitio_web, v.empresa, v.fecha_publicacion,
                v.salario_min, v.salario_max, v.salario_moneda,
                v.anios_exp_min, v.anios_exp_max,
                ce.nombre AS estado, v.ciudad, cmt.nombre AS modalidad_trabajo,
                csp.nombre AS salario_periodicidad,
                GROUP_CONCAT(DISTINCT ch.nombre) as habilidades{extra_desc}
            """
        
        base_query = f"""
            {select_clause}
            FROM vacantes v
            LEFT JOIN cat_estados ce ON v.id_estado = ce.id_estado
            LEFT JOIN cat_modalidades_trabajo cmt ON v.id_modalidad_trabajo = cmt.id_modalidad_trabajo
            LEFT JOIN cat_salario_periodicidades csp ON v.id_salario_periodicidad = csp.id_salario_periodicidad
            LEFT JOIN vacante_habilidades vh_skills ON v.id_vacante = vh_skills.id_vacante
            LEFT JOIN cat_habilidades ch ON vh_skills.id_habilidad = ch.id_habilidad
        """
        
        joins = set()
        where_clauses = [
            "v.estado_vacante = ?",
            "(v.empresa NOT IN (SELECT nombre FROM empresas_bloqueadas) OR v.empresa IS NULL)",
            "v.id_vacante NOT IN (SELECT id_vacante FROM vacantes_ocultas)"
        ]
        params = [status]

        # --- Construcción Dinámica de Cláusulas WHERE y JOINs ---

        if filters.get("puesto"):
            where_clauses.append("v.puesto LIKE ?")
            params.append(f"%{filters['puesto']}%")
        
        if filters.get("sitio_web"):
            placeholders = ', '.join('?' for _ in filters['sitio_web'])
            where_clauses.append(f"v.sitio_web IN ({placeholders})")
            params.extend(filters['sitio_web'])

        if filters.get("empresas"):
            placeholders = ', '.join('?' for _ in filters['empresas'])
            where_clauses.append(f"v.empresa IN ({placeholders})")
            params.extend(filters['empresas'])
            
        if filters.get("empresas_excluidas"):
            placeholders = ', '.join('?' for _ in filters['empresas_excluidas'])
            where_clauses.append(f"v.empresa NOT IN ({placeholders})")
            params.extend(filters['empresas_excluidas'])
            
        if filters.get("ubicacion"):
            location_clauses = []
            for loc in filters['ubicacion']:
                like_val = f"%{loc}%"
                location_clauses.append("(v.pais LIKE ? OR ce.nombre LIKE ? OR v.ciudad LIKE ?)")
                params.extend([like_val, like_val, like_val])
            if location_clauses:
                where_clauses.append(f"({' OR '.join(location_clauses)})")

        if filters.get("modalidades"):
            placeholders = ', '.join('?' for _ in filters['modalidades'])
            where_clauses.append(f"cmt.nombre IN ({placeholders})")
            params.extend(filters['modalidades'])
            
        if filters.get("niveles_experiencia"):
            joins.add("LEFT JOIN cat_niveles_experiencia cne ON v.id_nivel_experiencia = cne.id_nivel_experiencia")
            placeholders = ', '.join('?' for _ in filters['niveles_experiencia'])
            where_clauses.append(f"cne.nombre IN ({placeholders})")
            params.extend(filters['niveles_experiencia'])
        
        if filters.get("exp_min") is not None:
            where_clauses.append("v.anios_exp_min >= ?")
            params.append(filters["exp_min"])
        if filters.get("exp_max") is not None:
            # Usamos anios_exp_min para el máximo también, asumiendo que si una vacante pide 5 años, un candidato con 8 es válido
            where_clauses.append("(v.anios_exp_min <= ? OR v.anios_exp_min IS NULL)")
            params.append(filters["exp_max"])
            
        if filters.get("salario_min") is not None:
            # Solo muestra vacantes que explicitamente superen el salario mínimo o no tengan salario especificado
            where_clauses.append("(v.salario_min >= ? OR v.salario_min IS NULL)")
            params.append(filters["salario_min"])
        if filters.get("salario_max") is not None:
            where_clauses.append("(v.salario_max <= ? OR v.salario_max IS NULL)")
            params.append(filters["salario_max"])

        # Habilidades y Áreas de especialización se combinan
        all_skills = filters.get("habilidades", []) + filters.get("areas_especializacion", [])
        if all_skills:
            # Ahora buscamos vacantes que tengan CUALQUIERA de las habilidades seleccionadas.
            placeholders = ', '.join('?' for _ in all_skills)
            # Usamos una subconsulta para encontrar los IDs de las vacantes que coinciden.
            where_clauses.append(f"""
                v.id_vacante IN (
                    SELECT vh.id_vacante 
                    FROM vacante_habilidades vh
                    JOIN cat_habilidades ch ON vh.id_habilidad = ch.id_habilidad
                    WHERE ch.nombre IN ({placeholders})
                )
            """)
            params.extend(all_skills)

        if filters.get("idiomas"):
            # Aplicamos la misma lógica OR para los idiomas.
            placeholders = ', '.join('?' for _ in filters['idiomas'])
            where_clauses.append(f"""
                v.id_vacante IN (
                    SELECT vi.id_vacante 
                    FROM vacante_idiomas vi
                    WHERE vi.idioma IN ({placeholders})
                )
            """)
            params.extend(filters['idiomas'])
            
        if filters.get("educacion"):
            joins.add("LEFT JOIN cat_niveles_educacion cned ON v.id_nivel_educacion = cned.id_nivel_educacion")
            placeholders = ', '.join('?' for _ in filters['educacion'])
            where_clauses.append(f"cned.nombre IN ({placeholders})")
            params.extend(filters['educacion'])

        if filters.get("fecha_inicio"):
            where_clauses.append("v.fecha_publicacion >= ?")
            params.append(filters["fecha_inicio"])
        if filters.get("fecha_fin"):
            where_clauses.append("v.fecha_publicacion <= ?")
            params.append(filters["fecha_fin"])

        # Unir todas las partes de la query
        final_query = base_query + " " + " ".join(list(joins)) + " WHERE " + " AND ".join(where_clauses)
        
        if not for_counting:
            # GROUP BY es ahora OBLIGATORIO por el GROUP_CONCAT y para evitar duplicados por JOINs
            final_query += " GROUP BY v.id_vacante"
            
        return final_query, params

    def count_vacancies(self, filters: Dict, status: str = 'activa') -> int:
        query, params = self._build_dynamic_query(filters, status, for_counting=True)
        cursor = self.conn.cursor()
        cursor.execute(query, params)
        count = cursor.fetchone()[0]
        return count if count is not None else 0

    def get_vacancies(self, filters: Dict, status: str = 'activa', limit: int = 10, offset: int = 0, sort_by: str = 'fecha', fetch_all: bool = False) -> List[Dict]:
        query, params = self._build_dynamic_query(filters, status, for_counting=False, include_description=fetch_all)

        if sort_by == 'salario':
            query += " ORDER BY COALESCE(v.salario_max, v.salario_min, 0) DESC, v.fecha_publicacion DESC, v.id_vacante DESC"
        else:
            query += " ORDER BY v.fecha_publicacion DESC, v.id_vacante DESC"

        if not fetch_all:
            query += " LIMIT ? OFFSET ?"
            params.extend([limit, offset])

        cursor = self.conn.cursor()
        cursor.execute(query, params)
        return [dict(row) for row in cursor.fetchall()]

    def get_vacancy_details(self, id_vacante: int) -> Optional[Dict]:
        """Obtiene todos los detalles de una única vacante con datos relacionados estructurados."""
        cursor = self.conn.cursor()
        
        # 1. Obtener datos principales de la vacante
        main_query = """
            SELECT v.*,
                ce.nombre as estado_nombre, cmt.nombre as modalidad_trabajo_nombre,
                ctc.nombre as tipo_contrato_nombre, cne.nombre as nivel_experiencia_nombre,
                csp.nombre as salario_periodicidad_nombre, cned.nombre as nivel_educacion_nombre
            FROM vacantes v
            LEFT JOIN cat_estados ce ON v.id_estado = ce.id_estado
            LEFT JOIN cat_modalidades_trabajo cmt ON v.id_modalidad_trabajo = cmt.id_modalidad_trabajo
            LEFT JOIN cat_tipos_contrato ctc ON v.id_tipo_contrato = ctc.id_tipo_contrato
            LEFT JOIN cat_niveles_experiencia cne ON v.id_nivel_experiencia = cne.id_nivel_experiencia
            LEFT JOIN cat_salario_periodicidades csp ON v.id_salario_periodicidad = csp.id_salario_periodicidad
            LEFT JOIN cat_niveles_educacion cned ON v.id_nivel_educacion = cned.id_nivel_educacion
            WHERE v.id_vacante = ?
        """
        cursor.execute(main_query, [id_vacante])
        details = cursor.fetchone()
        if not details:
            return None
        
        details_dict = dict(details)

        # 2. Obtener habilidades agrupadas por categoría
        skills_query = """
            SELECT ch.nombre, ch.categoria
            FROM vacante_habilidades vh
            JOIN cat_habilidades ch ON vh.id_habilidad = ch.id_habilidad
            WHERE vh.id_vacante = ?
        """
        cursor.execute(skills_query, [id_vacante])
        habilidades_agrupadas = {}
        for row in cursor.fetchall():
            categoria = row['categoria']
            if categoria not in habilidades_agrupadas:
                habilidades_agrupadas[categoria] = []
            habilidades_agrupadas[categoria].append(row['nombre'])
        details_dict['habilidades'] = habilidades_agrupadas

        # 3. Obtener áreas de educación
        areas_query = "SELECT cae.nombre FROM vacante_areas_educacion vae JOIN cat_areas_educacion cae ON vae.id_area_educacion = cae.id_area_educacion WHERE vae.id_vacante = ?"
        cursor.execute(areas_query, [id_vacante])
        details_dict['areas_educacion'] = [row['nombre'] for row in cursor.fetchall()]
        
        # 4. Obtener idiomas
        idiomas_query = "SELECT vi.idioma, cni.nombre as nivel FROM vacante_idiomas vi LEFT JOIN cat_niveles_idioma cni ON vi.id_nivel_idioma = cni.id_nivel_idioma WHERE vi.id_vacante = ?"
        cursor.execute(idiomas_query, [id_vacante])
        details_dict['idiomas'] = [dict(row) for row in cursor.fetchall()]

        # 5. Obtener habilidades blandas y prestaciones/beneficios
        cursor.execute("SELECT habilidad FROM habilidades_blandas WHERE id_vacante = ? ORDER BY habilidad", [id_vacante])
        details_dict['habilidades_blandas'] = [row['habilidad'] for row in cursor.fetchall()]

        cursor.execute("SELECT beneficio FROM prestaciones_beneficios WHERE id_vacante = ? ORDER BY beneficio", [id_vacante])
        details_dict['prestaciones_beneficios'] = [row['beneficio'] for row in cursor.fetchall()]
        
        return details_dict

    def update_vacancy_status(self, id_vacante: int, new_status: str) -> bool:
        """Actualiza el estado de una vacante."""
        cursor = self.conn.cursor()
        cursor.execute("UPDATE vacantes SET estado_vacante = ? WHERE id_vacante = ?", (new_status, id_vacante))
        self.conn.commit()
        return cursor.rowcount > 0

    def block_company(self, company_name: str):
        """Añade una empresa a la lista de bloqueo."""
        cursor = self.conn.cursor()
        cursor.execute("INSERT OR IGNORE INTO empresas_bloqueadas (nombre) VALUES (?)", (company_name,))
        self.conn.commit()

    def hide_vacancy(self, id_vacante: int):
        """Añade una vacante a la lista de ocultas."""
        cursor = self.conn.cursor()
        cursor.execute("INSERT OR IGNORE INTO vacantes_ocultas (id_vacante) VALUES (?)", (id_vacante,))
        self.conn.commit()

    def get_postulated_companies(self) -> List[str]:
        """Obtiene una lista de nombres de empresas donde ya se ha postulado."""
        cursor = self.conn.cursor()
        cursor.execute("SELECT DISTINCT empresa FROM vacantes WHERE estado_vacante = 'postulado' AND empresa IS NOT NULL")
        return [row['empresa'] for row in cursor.fetchall()]

    # =================================================================
    # PERFILES DE CV
    # =================================================================

    @staticmethod
    def _safe_json_loads(raw: Optional[str], default: Any) -> Any:
        if not raw:
            return default
        try:
            return json.loads(raw)
        except (ValueError, TypeError):
            return default

    def _deserialize_profile(self, row: sqlite3.Row) -> Dict[str, Any]:
        d = dict(row)
        return {
            "id_profile": d["id_profile"],
            "name": d["name"],
            "is_default": bool(d["is_default"]),
            "full_name": d["full_name"],
            "headline": d.get("headline") or "",
            "email": d.get("email") or "",
            "phone": d.get("phone") or "",
            "location": d.get("location") or "",
            "linkedin_url": d.get("linkedin_url") or "",
            "github_url": d.get("github_url") or "",
            "portfolio_url": d.get("portfolio_url") or "",
            "summary": d.get("summary") or "",
            "years_experience": d.get("years_experience") or 0,
            "preferred_modalities": self._safe_json_loads(d.get("preferred_modalities_json"), []),
            "min_salary": d.get("min_salary"),
            "skills": self._safe_json_loads(d.get("skills_json"), []),
            "experience": self._safe_json_loads(d.get("experience_json"), []),
            "projects": self._safe_json_loads(d.get("projects_json"), []),
            "education": self._safe_json_loads(d.get("education_json"), []),
            "languages": self._safe_json_loads(d.get("languages_json"), []),
            "certifications": self._safe_json_loads(d.get("certifications_json"), []),
            "updated_at": d["updated_at"],
        }

    def list_profiles(self) -> List[Dict[str, Any]]:
        cursor = self.conn.cursor()
        cursor.execute("SELECT * FROM cv_profiles ORDER BY is_default DESC, updated_at DESC, id_profile DESC")
        return [self._deserialize_profile(row) for row in cursor.fetchall()]

    def get_profile(self, id_profile: int) -> Optional[Dict[str, Any]]:
        cursor = self.conn.cursor()
        cursor.execute("SELECT * FROM cv_profiles WHERE id_profile = ?", (id_profile,))
        row = cursor.fetchone()
        return self._deserialize_profile(row) if row else None

    def get_default_profile(self) -> Optional[Dict[str, Any]]:
        cursor = self.conn.cursor()
        cursor.execute("SELECT * FROM cv_profiles ORDER BY is_default DESC, updated_at DESC LIMIT 1")
        row = cursor.fetchone()
        return self._deserialize_profile(row) if row else None

    def create_profile(self, data: Dict[str, Any]) -> Dict[str, Any]:
        cursor = self.conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM cv_profiles")
        existing_count = cursor.fetchone()[0]
        is_default = bool(data.get("is_default")) or existing_count == 0
        now = int(time.time())

        if is_default:
            cursor.execute("UPDATE cv_profiles SET is_default = 0")

        cursor.execute(
            """
            INSERT INTO cv_profiles (
                name, is_default, full_name, headline, email, phone, location,
                linkedin_url, github_url, portfolio_url, summary, years_experience,
                preferred_modalities_json, min_salary, skills_json, experience_json,
                projects_json, education_json, languages_json, certifications_json, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                data.get("name", "Mi Perfil"),
                1 if is_default else 0,
                data.get("full_name", ""),
                data.get("headline"),
                data.get("email"),
                data.get("phone"),
                data.get("location"),
                data.get("linkedin_url"),
                data.get("github_url"),
                data.get("portfolio_url"),
                data.get("summary"),
                data.get("years_experience") or 0,
                json.dumps(data.get("preferred_modalities") or [], ensure_ascii=False),
                data.get("min_salary"),
                json.dumps(data.get("skills") or [], ensure_ascii=False),
                json.dumps(data.get("experience") or [], ensure_ascii=False),
                json.dumps(data.get("projects") or [], ensure_ascii=False),
                json.dumps(data.get("education") or [], ensure_ascii=False),
                json.dumps(data.get("languages") or [], ensure_ascii=False),
                json.dumps(data.get("certifications") or [], ensure_ascii=False),
                now,
            ),
        )
        new_id = cursor.lastrowid
        self.conn.commit()
        return self.get_profile(new_id)  # type: ignore[return-value]

    def update_profile(self, id_profile: int, data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        if not self.get_profile(id_profile):
            return None
        cursor = self.conn.cursor()
        is_default = bool(data.get("is_default"))
        if is_default:
            cursor.execute("UPDATE cv_profiles SET is_default = 0 WHERE id_profile != ?", (id_profile,))

        now = int(time.time())
        cursor.execute(
            """
            UPDATE cv_profiles SET
                name = ?, is_default = ?, full_name = ?, headline = ?, email = ?, phone = ?,
                location = ?, linkedin_url = ?, github_url = ?, portfolio_url = ?, summary = ?,
                years_experience = ?, preferred_modalities_json = ?, min_salary = ?,
                skills_json = ?, experience_json = ?, projects_json = ?, education_json = ?,
                languages_json = ?, certifications_json = ?, updated_at = ?
            WHERE id_profile = ?
            """,
            (
                data.get("name", "Mi Perfil"),
                1 if is_default else 0,
                data.get("full_name", ""),
                data.get("headline"),
                data.get("email"),
                data.get("phone"),
                data.get("location"),
                data.get("linkedin_url"),
                data.get("github_url"),
                data.get("portfolio_url"),
                data.get("summary"),
                data.get("years_experience") or 0,
                json.dumps(data.get("preferred_modalities") or [], ensure_ascii=False),
                data.get("min_salary"),
                json.dumps(data.get("skills") or [], ensure_ascii=False),
                json.dumps(data.get("experience") or [], ensure_ascii=False),
                json.dumps(data.get("projects") or [], ensure_ascii=False),
                json.dumps(data.get("education") or [], ensure_ascii=False),
                json.dumps(data.get("languages") or [], ensure_ascii=False),
                json.dumps(data.get("certifications") or [], ensure_ascii=False),
                now,
                id_profile,
            ),
        )
        self.conn.commit()
        return self.get_profile(id_profile)

    def delete_profile(self, id_profile: int) -> bool:
        profile = self.get_profile(id_profile)
        if not profile:
            return False
        cursor = self.conn.cursor()
        cursor.execute("DELETE FROM cv_profiles WHERE id_profile = ?", (id_profile,))
        deleted = cursor.rowcount > 0
        if deleted and profile["is_default"]:
            cursor.execute("SELECT id_profile FROM cv_profiles ORDER BY updated_at DESC, id_profile DESC LIMIT 1")
            nxt = cursor.fetchone()
            if nxt:
                cursor.execute("UPDATE cv_profiles SET is_default = 1 WHERE id_profile = ?", (nxt["id_profile"],))
        self.conn.commit()
        return deleted

    def set_default_profile(self, id_profile: int) -> bool:
        if not self.get_profile(id_profile):
            return False
        cursor = self.conn.cursor()
        cursor.execute("UPDATE cv_profiles SET is_default = 0")
        cursor.execute("UPDATE cv_profiles SET is_default = 1 WHERE id_profile = ?", (id_profile,))
        self.conn.commit()
        return True

    def duplicate_profile(self, id_profile: int) -> Optional[Dict[str, Any]]:
        profile = self.get_profile(id_profile)
        if not profile:
            return None
        copy_data = dict(profile)
        copy_data["name"] = f"{profile['name']} (Copia)"
        copy_data["is_default"] = False
        return self.create_profile(copy_data)

    # =================================================================
    # CVS GENERADOS
    # =================================================================

    def save_generated_cv(self, data: Dict[str, Any]) -> Dict[str, Any]:
        cursor = self.conn.cursor()
        now = int(time.time())
        cursor.execute(
            """
            INSERT INTO generated_cvs (
                id_vacante, id_profile, template_style, match_score,
                matched_skills_json, missing_skills_json, tailored_summary,
                file_name, file_path, html_content, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                data["id_vacante"],
                data.get("id_profile"),
                data.get("template_style", "ats_classic"),
                data.get("match_score"),
                json.dumps(data.get("matched_skills") or [], ensure_ascii=False),
                json.dumps(data.get("missing_skills") or [], ensure_ascii=False),
                data.get("tailored_summary"),
                data["file_name"],
                data["file_path"],
                data.get("html_content"),
                now,
            ),
        )
        new_id = cursor.lastrowid
        self.conn.commit()
        return self.get_generated_cv(new_id)  # type: ignore[return-value]

    def _deserialize_generated_cv(self, row: sqlite3.Row, include_html: bool = False) -> Dict[str, Any]:
        d = dict(row)
        res = {
            "id_cv": d["id_cv"],
            "id_vacante": d["id_vacante"],
            "id_profile": d.get("id_profile"),
            "template_style": d.get("template_style", "ats_classic"),
            "match_score": d.get("match_score"),
            "matched_skills": self._safe_json_loads(d.get("matched_skills_json"), []),
            "missing_skills": self._safe_json_loads(d.get("missing_skills_json"), []),
            "tailored_summary": d.get("tailored_summary") or "",
            "file_name": d["file_name"],
            "file_path": d["file_path"],
            "created_at": d["created_at"],
        }
        if include_html:
            res["html_content"] = d.get("html_content") or ""
        return res

    def list_generated_cvs_for_vacancy(self, id_vacante: int) -> List[Dict[str, Any]]:
        cursor = self.conn.cursor()
        cursor.execute(
            """
            SELECT id_cv, id_vacante, id_profile, template_style, match_score,
                   matched_skills_json, missing_skills_json, tailored_summary,
                   file_name, file_path, created_at
            FROM generated_cvs
            WHERE id_vacante = ?
            ORDER BY created_at DESC, id_cv DESC
            """,
            (id_vacante,),
        )
        return [self._deserialize_generated_cv(row, include_html=False) for row in cursor.fetchall()]

    def get_generated_cv(self, id_cv: int) -> Optional[Dict[str, Any]]:
        cursor = self.conn.cursor()
        cursor.execute("SELECT * FROM generated_cvs WHERE id_cv = ?", (id_cv,))
        row = cursor.fetchone()
        return self._deserialize_generated_cv(row, include_html=True) if row else None

    def get_latest_cvs_by_vacancy_ids(self, vacancy_ids: List[int]) -> Dict[int, Dict[str, Any]]:
        if not vacancy_ids:
            return {}
        placeholders = ", ".join("?" for _ in vacancy_ids)
        cursor = self.conn.cursor()
        cursor.execute(
            f"""
            SELECT id_cv, id_vacante, id_profile, template_style, match_score,
                   matched_skills_json, missing_skills_json, tailored_summary,
                   file_name, file_path, created_at
            FROM generated_cvs
            WHERE id_vacante IN ({placeholders})
            ORDER BY created_at DESC, id_cv DESC
            """,
            tuple(vacancy_ids),
        )
        latest: Dict[int, Dict[str, Any]] = {}
        for row in cursor.fetchall():
            vid = row["id_vacante"]
            if vid not in latest:
                latest[vid] = self._deserialize_generated_cv(row, include_html=False)
        return latest

    def close(self):
        """Cierra la conexión del hilo actual."""
        conn = getattr(self._local, 'conn', None)
        if conn:
            conn.close()
            self._local.conn = None
            logger.info("Conexión a la base de datos cerrada.")