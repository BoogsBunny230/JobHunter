-- Habilitar el soporte de claves foráneas
PRAGMA foreign_keys = ON;

-- =================================================================
-- 1. TABLA CENTRAL
-- =================================================================
CREATE TABLE IF NOT EXISTS vacantes (
    id_vacante INTEGER PRIMARY KEY,
    puesto TEXT NOT NULL,
    empresa TEXT,
    descripcion_cruda TEXT,
    -- Campos de Metadata para el scraping
    sitio_web TEXT,
    job_id TEXT,
    job_url TEXT UNIQUE,
    fecha_publicacion INTEGER, -- formato unix
    fecha_scraping INTEGER NOT NULL, -- formato unix
    estado_vacante TEXT DEFAULT 'activa' CHECK(estado_vacante IN ('activa', 'expirada', 'eliminada', 'postulado')),
    -- Ubicación
    pais TEXT,
    id_estado INTEGER,
    ciudad TEXT,
    -- Características del Puesto
    id_modalidad_trabajo INTEGER,
    id_tipo_contrato INTEGER,
    id_nivel_experiencia INTEGER,
    anios_exp_min INTEGER,
    anios_exp_max INTEGER,
    -- Salario
    salario_min REAL,
    salario_max REAL,
    salario_moneda TEXT,
    id_salario_periodicidad INTEGER,
    -- Educación
    id_nivel_educacion INTEGER,
    -- Foreign Keys a Tablas Catálogo
    FOREIGN KEY (id_estado) REFERENCES cat_estados(id_estado),
    FOREIGN KEY (id_modalidad_trabajo) REFERENCES cat_modalidades_trabajo(id_modalidad_trabajo),
    FOREIGN KEY (id_tipo_contrato) REFERENCES cat_tipos_contrato(id_tipo_contrato),
    FOREIGN KEY (id_nivel_experiencia) REFERENCES cat_niveles_experiencia(id_nivel_experiencia),
    FOREIGN KEY (id_salario_periodicidad) REFERENCES cat_salario_periodicidades(id_salario_periodicidad),
    FOREIGN KEY (id_nivel_educacion) REFERENCES cat_niveles_educacion(id_nivel_educacion)
);

-- =================================================================
-- 2. TABLAS CATÁLOGO (LOOKUP TABLES)
-- =================================================================
CREATE TABLE IF NOT EXISTS cat_estados (id_estado INTEGER PRIMARY KEY, nombre TEXT NOT NULL UNIQUE);
CREATE TABLE IF NOT EXISTS cat_modalidades_trabajo (id_modalidad_trabajo INTEGER PRIMARY KEY, nombre TEXT NOT NULL UNIQUE);
CREATE TABLE IF NOT EXISTS cat_tipos_contrato (id_tipo_contrato INTEGER PRIMARY KEY, nombre TEXT NOT NULL UNIQUE);
CREATE TABLE IF NOT EXISTS cat_niveles_experiencia (id_nivel_experiencia INTEGER PRIMARY KEY, nombre TEXT NOT NULL UNIQUE);
CREATE TABLE IF NOT EXISTS cat_salario_periodicidades (id_salario_periodicidad INTEGER PRIMARY KEY, nombre TEXT NOT NULL UNIQUE);
CREATE TABLE IF NOT EXISTS cat_niveles_educacion (id_nivel_educacion INTEGER PRIMARY KEY, nombre TEXT NOT NULL UNIQUE);
CREATE TABLE IF NOT EXISTS cat_areas_educacion (id_area_educacion INTEGER PRIMARY KEY, nombre TEXT NOT NULL UNIQUE);
CREATE TABLE IF NOT EXISTS cat_niveles_idioma (id_nivel_idioma INTEGER PRIMARY KEY, nombre TEXT NOT NULL UNIQUE);
CREATE TABLE IF NOT EXISTS cat_habilidades (id_habilidad INTEGER PRIMARY KEY, nombre TEXT NOT NULL, categoria TEXT NOT NULL, UNIQUE(nombre, categoria));

-- =================================================================
-- 3. TABLAS DE UNIÓN (JUNCTION TABLES)
-- =================================================================
CREATE TABLE IF NOT EXISTS habilidades_blandas (id_vacante INTEGER, habilidad TEXT NOT NULL, PRIMARY KEY (id_vacante, habilidad), FOREIGN KEY (id_vacante) REFERENCES vacantes(id_vacante) ON DELETE CASCADE);
CREATE TABLE IF NOT EXISTS prestaciones_beneficios (id_vacante INTEGER, beneficio TEXT NOT NULL, PRIMARY KEY (id_vacante, beneficio), FOREIGN KEY (id_vacante) REFERENCES vacantes(id_vacante) ON DELETE CASCADE);
CREATE TABLE IF NOT EXISTS vacante_idiomas (id_vacante INTEGER, idioma TEXT NOT NULL, id_nivel_idioma INTEGER, PRIMARY KEY (id_vacante, idioma), FOREIGN KEY (id_vacante) REFERENCES vacantes(id_vacante) ON DELETE CASCADE, FOREIGN KEY (id_nivel_idioma) REFERENCES cat_niveles_idioma(id_nivel_idioma));
CREATE TABLE IF NOT EXISTS vacante_areas_educacion (id_vacante INTEGER, id_area_educacion INTEGER, PRIMARY KEY (id_vacante, id_area_educacion), FOREIGN KEY (id_vacante) REFERENCES vacantes(id_vacante) ON DELETE CASCADE, FOREIGN KEY (id_area_educacion) REFERENCES cat_areas_educacion(id_area_educacion));
CREATE TABLE IF NOT EXISTS vacante_habilidades (id_vacante INTEGER, id_habilidad INTEGER, PRIMARY KEY (id_vacante, id_habilidad), FOREIGN KEY (id_vacante) REFERENCES vacantes(id_vacante) ON DELETE CASCADE, FOREIGN KEY (id_habilidad) REFERENCES cat_habilidades(id_habilidad));

-- =================================================================
-- 4. ÍNDICES (OPCIONAL PERO RECOMENDADO)
-- =================================================================
CREATE INDEX IF NOT EXISTS idx_vacantes_puesto ON vacantes(puesto);
CREATE INDEX IF NOT EXISTS idx_vacantes_empresa ON vacantes(empresa);
CREATE INDEX IF NOT EXISTS idx_cat_habilidades_categoria ON cat_habilidades(categoria);

-- =================================================================
-- 5. TABLA DE CONFIGURACIÓN
-- =================================================================
CREATE TABLE IF NOT EXISTS empresas_bloqueadas (
    id INTEGER PRIMARY KEY,
    nombre TEXT NOT NULL UNIQUE
);

-- =================================================================
-- 6. TABLA DE ESTADO DE USUARIO
-- =================================================================
CREATE TABLE IF NOT EXISTS vacantes_ocultas (
    id_vacante INTEGER PRIMARY KEY,
    FOREIGN KEY (id_vacante) REFERENCES vacantes(id_vacante) ON DELETE CASCADE
);

-- =================================================================
-- 7. PERFILES DE CV DEL USUARIO
-- =================================================================
CREATE TABLE IF NOT EXISTS cv_profiles (
    id_profile INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    is_default INTEGER NOT NULL DEFAULT 0,
    full_name TEXT NOT NULL,
    headline TEXT,
    email TEXT,
    phone TEXT,
    location TEXT,
    linkedin_url TEXT,
    github_url TEXT,
    portfolio_url TEXT,
    summary TEXT,
    years_experience INTEGER DEFAULT 0,
    preferred_modalities_json TEXT NOT NULL DEFAULT '[]',
    min_salary REAL,
    skills_json TEXT NOT NULL DEFAULT '[]',
    experience_json TEXT NOT NULL DEFAULT '[]',
    projects_json TEXT NOT NULL DEFAULT '[]',
    education_json TEXT NOT NULL DEFAULT '[]',
    languages_json TEXT NOT NULL DEFAULT '[]',
    certifications_json TEXT NOT NULL DEFAULT '[]',
    updated_at INTEGER NOT NULL
);

-- =================================================================
-- 8. CVS GENERADOS POR VACANTE
-- =================================================================
CREATE TABLE IF NOT EXISTS generated_cvs (
    id_cv INTEGER PRIMARY KEY AUTOINCREMENT,
    id_vacante INTEGER NOT NULL,
    id_profile INTEGER,
    template_style TEXT NOT NULL DEFAULT 'ats_classic',
    match_score REAL,
    matched_skills_json TEXT NOT NULL DEFAULT '[]',
    missing_skills_json TEXT NOT NULL DEFAULT '[]',
    tailored_summary TEXT,
    file_name TEXT NOT NULL,
    file_path TEXT NOT NULL,
    html_content TEXT,
    created_at INTEGER NOT NULL,
    FOREIGN KEY (id_vacante) REFERENCES vacantes(id_vacante) ON DELETE CASCADE,
    FOREIGN KEY (id_profile) REFERENCES cv_profiles(id_profile) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS idx_generated_cvs_vacante ON generated_cvs(id_vacante);