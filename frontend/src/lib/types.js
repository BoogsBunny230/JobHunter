/**
 * @typedef {Object} AgentSearchConfig
 * @property {string} keywords
 * @property {string[]} states
 * @property {number} days_ago
 * @property {number} max_pages
 */

/**
 * @typedef {Object} AgentStats
 * @property {number} found
 * @property {number} saved
 * @property {number} skipped
 * @property {string} current_state
 * @property {number} current_page
 */

/**
 * @typedef {Object} AgentLogEntry
 * @property {string} timestamp
 * @property {string} level
 * @property {string} message
 */

/**
 * Define el estado y la configuración de un agente de scraping.
 * @typedef {Object} Agent
 * @property {string} name
 * @property {string} display_name
 * @property {boolean} requires_cookies
 * @property {string} cookie_status
 * @property {'running' | 'stopped' | 'error'} status
 * @property {string | null} [last_error]
 * @property {AgentSearchConfig} [default_config]
 * @property {AgentStats} [stats]
 * @property {AgentLogEntry[]} [recent_logs]
 */

/**
 * Define la estructura de los mensajes enviados por el WebSocket del backend.
 * @typedef {Object} WebsocketMessage
 * @property {'status_update' | 'agent_log'} type
 * @property {any} payload
 */

/**
 * @typedef {Object} SkillOption
 * @property {string} label
 * @property {string} group
 */

/**
 * @typedef {Object} FilterOptions
 * @property {string[]} sitios_web
 * @property {string[]} empresas
 * @property {string[]} modalidades
 * @property {string[]} niveles_experiencia
 * @property {SkillOption[]} habilidades
 * @property {string[]} ubicaciones
 * @property {string[]} idiomas
 * @property {string[]} niveles_educacion
 */

/**
 * @typedef {Object} FiltersState
 * @property {string} puesto
 * @property {string[]} sitio_web
 * @property {string[]} empresas
 * @property {string[]} empresas_excluidas
 * @property {string[]} ubicacion
 * @property {string[]} modalidades
 * @property {string[]} niveles_experiencia
 * @property {number | null} exp_min
 * @property {number | null} exp_max
 * @property {number | null} salario_min
 * @property {number | null} salario_max
 * @property {string[]} habilidades
 * @property {string[]} areas_especializacion
 * @property {string[]} idiomas
 * @property {string[]} educacion
 * @property {string} fecha_inicio
 * @property {string} fecha_fin
 */

/**
 * @typedef {Object} GeneratedCV
 * @property {number} id_cv
 * @property {number} id_vacante
 * @property {number | null} id_profile
 * @property {string} template_style
 * @property {number | null} match_score
 * @property {string[]} matched_skills
 * @property {string[]} missing_skills
 * @property {string} tailored_summary
 * @property {string} file_name
 * @property {string} file_path
 * @property {number} created_at
 */

/**
 * @typedef {Object} MatchBreakdown
 * @property {number} skills
 * @property {number} experience
 * @property {number} modality
 * @property {number} salary
 */

/**
 * @typedef {Object} MatchResult
 * @property {number} score
 * @property {string[]} matched_skills
 * @property {string[]} missing_skills
 * @property {MatchBreakdown} breakdown
 */

/**
 * @typedef {Object} Vacancy
 * @property {number} id_vacante
 * @property {string} puesto
 * @property {string | null} sitio_web
 * @property {string | null} empresa
 * @property {string | null} estado
 * @property {string | null} ciudad
 * @property {string | null} modalidad_trabajo
 * @property {number | null} salario_min
 * @property {number | null} salario_max
 * @property {string | null} salario_moneda
 * @property {string | null} salario_periodicidad
 * @property {number | null} anios_exp_min
 * @property {number | null} anios_exp_max
 * @property {number | null} fecha_publicacion
 * @property {string | null} habilidades
 * @property {number | null} [match_score]
 * @property {string[]} [matched_skills]
 * @property {string[]} [missing_skills]
 * @property {GeneratedCV | null} [latest_cv]
 */

/**
 * @typedef {Object} IdiomaDetail
 * @property {string} idioma
 * @property {string | null} nivel
 */

/**
 * @typedef {Object.<string, string[]>} HabilidadesDetail
 */

/**
 * @typedef {Object} VacancyDetail
 * @property {number} id_vacante
 * @property {string} puesto
 * @property {string | null} empresa
 * @property {string | null} descripcion_cruda
 * @property {string | null} sitio_web
 * @property {string | null} job_id
 * @property {string | null} job_url
 * @property {number | null} fecha_publicacion
 * @property {number} fecha_scraping
 * @property {'activa' | 'expirada' | 'eliminada' | 'postulado'} estado_vacante
 * @property {string | null} pais
 * @property {string | null} ciudad
 * @property {string | null} estado_nombre
 * @property {string | null} modalidad_trabajo_nombre
 * @property {string | null} tipo_contrato_nombre
 * @property {string | null} nivel_experiencia_nombre
 * @property {string | null} nivel_educacion_nombre
 * @property {number | null} salario_min
 * @property {number | null} salario_max
 * @property {string | null} salario_moneda
 * @property {string | null} salario_periodicidad_nombre
 * @property {number | null} anios_exp_min
 * @property {number | null} anios_exp_max
 * @property {HabilidadesDetail} habilidades
 * @property {string[]} habilidades_blandas
 * @property {string[]} prestaciones_beneficios
 * @property {string[]} areas_educacion
 * @property {IdiomaDetail[]} idiomas
 * @property {MatchResult | null} [match]
 * @property {number | null} [active_profile_id]
 * @property {GeneratedCV[]} [generated_cvs]
 */

/**
 * @typedef {Object} CVExperience
 * @property {string} company
 * @property {string} role
 * @property {string} period
 * @property {string} description
 * @property {string[]} highlights
 * @property {string[]} tags
 */

/**
 * @typedef {Object} CVProject
 * @property {string} name
 * @property {string} url
 * @property {string} description
 * @property {string[]} tags
 */

/**
 * @typedef {Object} CVEducation
 * @property {string} institution
 * @property {string} degree
 * @property {string} period
 */

/**
 * @typedef {Object} CVProfile
 * @property {number} [id_profile]
 * @property {string} name
 * @property {boolean} is_default
 * @property {string} full_name
 * @property {string} headline
 * @property {string} email
 * @property {string} phone
 * @property {string} location
 * @property {string} linkedin_url
 * @property {string} github_url
 * @property {string} portfolio_url
 * @property {string} summary
 * @property {number} years_experience
 * @property {string[]} preferred_modalities
 * @property {number | null} min_salary
 * @property {string[]} skills
 * @property {CVExperience[]} experience
 * @property {CVProject[]} projects
 * @property {CVEducation[]} education
 * @property {IdiomaDetail[]} languages
 * @property {string[]} certifications
 * @property {number} [updated_at]
 */

export {};
