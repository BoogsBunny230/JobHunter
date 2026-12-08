-- =================================================================
-- MIGRACIÓN INICIAL DE DATOS PARA LAS TABLAS CATÁLOGO
-- Este script puebla la base de datos con los valores iniciales.
-- Las categorías en `cat_habilidades` coinciden EXACTAMENTE con
-- las claves del JSON de origen.
-- =================================================================

BEGIN TRANSACTION;

-- -----------------------------------------------------------------
-- 1. Catálogos Simples (no relacionados con habilidades)
-- -----------------------------------------------------------------

-- De: ubicacion -> estado
INSERT OR IGNORE INTO cat_estados (nombre) VALUES
('Aguascalientes'), ('Baja California'), ('Baja California Sur'), ('Campeche'), ('Chiapas'), ('Chihuahua'), ('Ciudad de México'), ('Coahuila'), ('Colima'), ('Durango'), ('Estado de México'), ('Guanajuato'), ('Guerrero'), ('Hidalgo'), ('Jalisco'), ('Michoacán'), ('Morelos'), ('Nayarit'), ('Nuevo León'), ('Oaxaca'), ('Puebla'), ('Querétaro'), ('Quintana Roo'), ('San Luis Potosí'), ('Sinaloa'), ('Sonora'), ('Tabasco'), ('Tamaulipas'), ('Tlaxcala'), ('Veracruz'), ('Yucatán'), ('Zacatecas');

-- De: modalidad_trabajo
INSERT OR IGNORE INTO cat_modalidades_trabajo (nombre) VALUES
('Remoto'), ('Híbrido'), ('Presencial');

-- De: tipo_contrato
INSERT OR IGNORE INTO cat_tipos_contrato (nombre) VALUES
('Tiempo Completo'), ('Medio Tiempo'), ('Por Proyecto'), ('Temporal'), ('Prácticas'), ('Indefinido');

-- De: nivel_experiencia
INSERT OR IGNORE INTO cat_niveles_experiencia (nombre) VALUES
('Sin Experiencia'), ('Junior'), ('Semi-Senior'), ('Senior'), ('Líder / Manager');

-- De: salario_ofrecido -> periodicidad
INSERT OR IGNORE INTO cat_salario_periodicidades (nombre) VALUES
('por hora'), ('mensual'), ('anual');

-- De: educacion_requerida -> nivel
INSERT OR IGNORE INTO cat_niveles_educacion (nombre) VALUES
('Técnico'), ('Licenciatura'), ('Ingeniería'), ('Maestría'), ('Doctorado'), ('Bachillerato');

-- De: educacion_requerida -> area
INSERT OR IGNORE INTO cat_areas_educacion (nombre) VALUES
('Informática'), ('Ciencias de la Computación'), ('Sistemas'), ('Estadística'), ('Matemáticas'), ('Mecatrónica'), ('Electrónica'), ('Actuaría'), ('Física'), ('Diseño Gráfico');

-- De: idiomas -> nivel
INSERT OR IGNORE INTO cat_niveles_idioma (nombre) VALUES
('Básico'), ('Conversacional'), ('Intermedio'), ('Avanzado'), ('Fluido'), ('Nativo');

-- -----------------------------------------------------------------
-- 2. Catálogo Unificado: cat_habilidades
-- -----------------------------------------------------------------

-- Categoria: lenguajes_programacion
INSERT OR IGNORE INTO cat_habilidades (nombre, categoria) VALUES
('Python', 'lenguajes_programacion'), ('Java', 'lenguajes_programacion'), ('JavaScript', 'lenguajes_programacion'), ('TypeScript', 'lenguajes_programacion'), ('C#', 'lenguajes_programacion'), ('C++', 'lenguajes_programacion'), ('PHP', 'lenguajes_programacion'), ('Go', 'lenguajes_programacion'), ('Ruby', 'lenguajes_programacion'), ('Swift', 'lenguajes_programacion'), ('Kotlin', 'lenguajes_programacion'), ('Rust', 'lenguajes_programacion'), ('SQL', 'lenguajes_programacion'), ('Scala', 'lenguajes_programacion'), ('Dart', 'lenguajes_programacion'), ('HTML5', 'lenguajes_programacion'), ('CSS3', 'lenguajes_programacion');

-- Categoria: frameworks_librerias
INSERT OR IGNORE INTO cat_habilidades (nombre, categoria) VALUES
('React', 'frameworks_librerias'), ('Angular', 'frameworks_librerias'), ('AngularJS', 'frameworks_librerias'), ('Vue.js', 'frameworks_librerias'), ('Node.js', 'frameworks_librerias'), ('Next.js', 'frameworks_librerias'), ('Express.js', 'frameworks_librerias'), ('NestJS', 'frameworks_librerias'), ('Spring', 'frameworks_librerias'), ('Spring Boot', 'frameworks_librerias'), ('Spring Framework', 'frameworks_librerias'), ('Hibernate', 'frameworks_librerias'), ('.NET', 'frameworks_librerias'), ('ASP.NET', 'frameworks_librerias'), ('ASP.NET MVC', 'frameworks_librerias'), ('Entity Framework', 'frameworks_librerias'), ('MikroORM', 'frameworks_librerias'), ('Django', 'frameworks_librerias'), ('Flask', 'frameworks_librerias'), ('Laravel', 'frameworks_librerias'), ('Ruby on Rails', 'frameworks_librerias'), ('Pandas', 'frameworks_librerias'), ('NumPy', 'frameworks_librerias'), ('Scikit-learn', 'frameworks_librerias'), ('TensorFlow', 'frameworks_librerias'), ('PyTorch', 'frameworks_librerias'), ('Keras', 'frameworks_librerias'), ('Flutter', 'frameworks_librerias'), ('React Native', 'frameworks_librerias'), ('Xamarin', 'frameworks_librerias'), ('FastAPI', 'frameworks_librerias');

-- Categoria: sql (de habilidades_tecnicas -> bases_de_datos)
INSERT OR IGNORE INTO cat_habilidades (nombre, categoria) VALUES
('MySQL', 'sql'), ('PostgreSQL', 'sql'), ('Microsoft SQL Server', 'sql'), ('SQL Server', 'sql'), ('Oracle', 'sql'), ('SQLite', 'sql'), ('MariaDB', 'sql'), ('Amazon RDS', 'sql');

-- Categoria: nosql (de habilidades_tecnicas -> bases_de_datos)
INSERT OR IGNORE INTO cat_habilidades (nombre, categoria) VALUES
('MongoDB', 'nosql'), ('Redis', 'nosql'), ('Cassandra', 'nosql'), ('DynamoDB', 'nosql'), ('Elasticsearch', 'nosql'), ('Firebase', 'nosql'), ('Couchbase', 'nosql');

-- Categoria: plataformas_nube
INSERT OR IGNORE INTO cat_habilidades (nombre, categoria) VALUES
('aws', 'plataformas_nube'), ('azure', 'plataformas_nube'), ('google_cloud', 'plataformas_nube'), ('oracle_cloud', 'plataformas_nube'), ('cloudflare', 'plataformas_nube');

-- Categoria: sistemas_operativos
INSERT OR IGNORE INTO cat_habilidades (nombre, categoria) VALUES
('Linux', 'sistemas_operativos'), ('Ubuntu', 'sistemas_operativos'), ('CentOS', 'sistemas_operativos'), ('Debian', 'sistemas_operativos'), ('Windows', 'sistemas_operativos'), ('Windows Server', 'sistemas_operativos'), ('macOS', 'sistemas_operativos'), ('Unix', 'sistemas_operativos'), ('Android', 'sistemas_operativos'), ('iOS', 'sistemas_operativos');

-- Categoria: version_control (de habilidades_tecnicas -> herramientas_software)
INSERT OR IGNORE INTO cat_habilidades (nombre, categoria) VALUES
('Git', 'version_control'), ('GitHub', 'version_control'), ('GitLab', 'version_control'), ('Bitbucket', 'version_control'), ('SVN', 'version_control');

-- Categoria: contenedores_orquestacion (de habilidades_tecnicas -> herramientas_software)
INSERT OR IGNORE INTO cat_habilidades (nombre, categoria) VALUES
('Docker', 'contenedores_orquestacion'), ('Kubernetes', 'contenedores_orquestacion'), ('Podman', 'contenedores_orquestacion'), ('Docker Swarm', 'contenedores_orquestacion'), ('OpenShift', 'contenedores_orquestacion');

-- Categoria: ci_cd (de habilidades_tecnicas -> herramientas_software)
INSERT OR IGNORE INTO cat_habilidades (nombre, categoria) VALUES
('Jenkins', 'ci_cd'), ('GitHub Actions', 'ci_cd'), ('GitLab CI', 'ci_cd'), ('CircleCI', 'ci_cd'), ('Travis CI', 'ci_cd'), ('Azure DevOps', 'ci_cd');

-- Categoria: infraestructura_como_codigo (de habilidades_tecnicas -> herramientas_software)
INSERT OR IGNORE INTO cat_habilidades (nombre, categoria) VALUES
('Terraform', 'infraestructura_como_codigo'), ('Ansible', 'infraestructura_como_codigo'), ('Pulumi', 'infraestructura_como_codigo'), ('Chef', 'infraestructura_como_codigo'), ('Puppet', 'infraestructura_como_codigo'), ('CloudFormation', 'infraestructura_como_codigo');

-- Categoria: gestion_proyectos_colaboracion (de habilidades_tecnicas -> herramientas_software)
INSERT OR IGNORE INTO cat_habilidades (nombre, categoria) VALUES
('Jira', 'gestion_proyectos_colaboracion'), ('Confluence', 'gestion_proyectos_colaboracion'), ('Trello', 'gestion_proyectos_colaboracion'), ('Asana', 'gestion_proyectos_colaboracion'), ('Slack', 'gestion_proyectos_colaboracion'), ('Notion', 'gestion_proyectos_colaboracion'), ('Miro', 'gestion_proyectos_colaboracion');

-- Categoria: monitoreo_observabilidad (de habilidades_tecnicas -> herramientas_software)
INSERT OR IGNORE INTO cat_habilidades (nombre, categoria) VALUES
('Prometheus', 'monitoreo_observabilidad'), ('Grafana', 'monitoreo_observabilidad'), ('Datadog', 'monitoreo_observabilidad'), ('New Relic', 'monitoreo_observabilidad'), ('Splunk', 'monitoreo_observabilidad'), ('ELK Stack', 'monitoreo_observabilidad');

-- Categoria: testing_automatizacion_api (de habilidades_tecnicas -> herramientas_software)
INSERT OR IGNORE INTO cat_habilidades (nombre, categoria) VALUES
('Postman', 'testing_automatizacion_api'), ('Swagger', 'testing_automatizacion_api'), ('Selenium', 'testing_automatizacion_api'), ('Cypress', 'testing_automatizacion_api'), ('Jest', 'testing_automatizacion_api'), ('PyTest', 'testing_automatizacion_api'), ('JUnit', 'testing_automatizacion_api'), ('n8n', 'testing_automatizacion_api'), ('Zapier', 'testing_automatizacion_api');

-- Categoria: ia_ml_tooling (de habilidades_tecnicas -> herramientas_software)
INSERT OR IGNORE INTO cat_habilidades (nombre, categoria) VALUES
('MLflow', 'ia_ml_tooling'), ('Kubeflow', 'ia_ml_tooling'), ('Weights & Biases', 'ia_ml_tooling'), ('Hugging Face', 'ia_ml_tooling'), ('ComfyUI', 'ia_ml_tooling'), ('llama.cpp', 'ia_ml_tooling');

-- Categoria: ides_editores_texto (de habilidades_tecnicas -> herramientas_software)
INSERT OR IGNORE INTO cat_habilidades (nombre, categoria) VALUES
('Visual Studio Code', 'ides_editores_texto'), ('IntelliJ IDEA', 'ides_editores_texto'), ('PyCharm', 'ides_editores_texto'), ('WebStorm', 'ides_editores_texto'), ('Visual Studio', 'ides_editores_texto'), ('Eclipse', 'ides_editores_texto'), ('NetBeans', 'ides_editores_texto'), ('Android Studio', 'ides_editores_texto'), ('Xcode', 'ides_editores_texto'), ('Jupyter Notebook', 'ides_editores_texto'), ('Vim', 'ides_editores_texto'), ('Neovim', 'ides_editores_texto');

-- Categoria: diseno_prototipado (de habilidades_tecnicas -> herramientas_software)
INSERT OR IGNORE INTO cat_habilidades (nombre, categoria) VALUES
('Figma', 'diseno_prototipado'), ('Sketch', 'diseno_prototipado'), ('Adobe XD', 'diseno_prototipado'), ('InVision', 'diseno_prototipado'), ('Zeplin', 'diseno_prototipado');

-- Categoria: metodologias
INSERT OR IGNORE INTO cat_habilidades (nombre, categoria) VALUES
('Agile', 'metodologias'), ('Scrum', 'metodologias'), ('Kanban', 'metodologias'), ('Lean', 'metodologias'), ('XP (Extreme Programming)', 'metodologias'), ('DevOps', 'metodologias'), ('CI/CD', 'metodologias');

-- Categoria: modelos_llm
INSERT OR IGNORE INTO cat_habilidades (nombre, categoria) VALUES
('GPT-3', 'modelos_llm'), ('GPT-4', 'modelos_llm'), ('OpenAI API', 'modelos_llm'), ('Gemini', 'modelos_llm'), ('Llama', 'modelos_llm'), ('Claude', 'modelos_llm'), ('Mistral', 'modelos_llm'), ('Qwen', 'modelos_llm'), ('DeepSeek', 'modelos_llm'), ('ChatGPT', 'modelos_llm'), ('MidJourney', 'modelos_llm'), ('DALL-E', 'modelos_llm');

-- Categoria: mecatronica
INSERT OR IGNORE INTO cat_habilidades (nombre, categoria) VALUES
('PLC', 'mecatronica'), ('HMI', 'mecatronica'), ('Sensores', 'mecatronica'), ('Actuadores', 'mecatronica'), ('Microcontroladores', 'mecatronica'), ('Arduino', 'mecatronica'), ('STM32', 'mecatronica');

-- Categoria: areas_de_especializacion
INSERT OR IGNORE INTO cat_habilidades (nombre, categoria) VALUES
('Desarrollo Backend', 'areas_de_especializacion'), ('Desarrollo Frontend', 'areas_de_especializacion'), ('Desarrollo Full-Stack', 'areas_de_especializacion'), ('Desarrollo Móvil', 'areas_de_especializacion'), ('Desarrollo de APIs', 'areas_de_especializacion'), ('REST APIs', 'areas_de_especializacion'), ('Integración de APIs', 'areas_de_especializacion'), ('Machine Learning', 'areas_de_especializacion'), ('Desarrollador en Inteligencia Artificial', 'areas_de_especializacion'), ('Data Science', 'areas_de_especializacion'), ('Data Engineering', 'areas_de_especializacion'), ('DevOps', 'areas_de_especializacion'), ('Arquitectura de Software', 'areas_de_especializacion'), ('Seguridad Informática', 'areas_de_especializacion'), ('Testing / QA', 'areas_de_especializacion'), ('Diseño de UI/UX', 'areas_de_especializacion');

COMMIT;