# core/extractor.py
import logging
import re
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)


def _build_boundary_pattern(term: str) -> re.Pattern:
    """Compila una regex segura para términos con símbolos (C#, C++, .NET, etc.)."""
    escaped = re.escape(term).replace(r"\_", r"[\s_]+")
    # Términos muy cortos y ambiguos como 'Go' se validan respetando mayúsculas
    if term == "Go":
        return re.compile(r"(?<![A-Za-z0-9_])(?:Go|Golang)(?![A-Za-z0-9_])")
    flags = 0 if len(term) <= 2 else re.IGNORECASE
    return re.compile(rf"(?<![A-Za-z0-9_]){escaped}(?![A-Za-z0-9_])", flags)


class LocalVacancyExtractor:
    """Extractor local basado en reglas y catálogo SQLite para enriquecer vacantes
    sin depender de servicios externos."""

    EXPERIENCE_LEVEL_PATTERNS: List[Tuple[str, re.Pattern]] = [
        ("Líder / Manager", re.compile(r"\b(tech\s*lead|team\s*lead|líder\s*técnico|lider\s*tecnico|engineering\s*manager|gerente\s*de\s*ti|head\s*of)\b", re.IGNORECASE)),
        ("Senior", re.compile(r"\b(senior|sr\.?|avanzado)\b", re.IGNORECASE)),
        ("Semi-Senior", re.compile(r"\b(semi[\s-]*senior|ssr\.?|mid[\s-]*level|intermedio)\b", re.IGNORECASE)),
        ("Junior", re.compile(r"\b(junior|jr\.?|entry[\s-]*level)\b", re.IGNORECASE)),
        ("Sin Experiencia", re.compile(r"\b(sin\s+experiencia|no\s+se\s+requiere\s+experiencia|primer\s+empleo|becario|trainee)\b", re.IGNORECASE)),
    ]

    MODALITY_PATTERNS: List[Tuple[str, re.Pattern]] = [
        ("Híbrido", re.compile(r"\b(h[ií]brido|h[ií]brida|hybrid|esquema\s+mixto|modalidad\s+mixta)\b", re.IGNORECASE)),
        ("Remoto", re.compile(r"\b(remoto|remota|remote|home\s*office|teletrabajo|100%\s*en\s*l[ií]nea|trabajo\s+desde\s+casa)\b", re.IGNORECASE)),
        ("Presencial", re.compile(r"\b(presencial|en\s+sitio|on[\s-]*site|oficina)\b", re.IGNORECASE)),
    ]

    CONTRACT_PATTERNS: List[Tuple[str, re.Pattern]] = [
        ("Prácticas", re.compile(r"\b(pr[aá]cticas|pasant[ií]a|becario|intern|internship|estad[ií]as)\b", re.IGNORECASE)),
        ("Medio Tiempo", re.compile(r"\b(medio\s+tiempo|part[\s-]*time)\b", re.IGNORECASE)),
        ("Por Proyecto", re.compile(r"\b(por\s+proyecto|freelance|por\s+obra|honorarios)\b", re.IGNORECASE)),
        ("Temporal", re.compile(r"\b(temporal|contrato\s+determinado|por\s+tiempo\s+determinado)\b", re.IGNORECASE)),
        ("Indefinido", re.compile(r"\b(indefinido|contrato\s+indeterminado|planta|permanente)\b", re.IGNORECASE)),
        ("Tiempo Completo", re.compile(r"\b(tiempo\s+completo|full[\s-]*time|jornada\s+completa)\b", re.IGNORECASE)),
    ]

    EDUCATION_LEVEL_PATTERNS: List[Tuple[str, re.Pattern]] = [
        ("Doctorado", re.compile(r"\b(doctorado|phd)\b", re.IGNORECASE)),
        ("Maestría", re.compile(r"\b(maestr[ií]a|posgrado|master|mba)\b", re.IGNORECASE)),
        ("Ingeniería", re.compile(r"\b(ingenier[ií]a|ingeniero|ing\.)\b", re.IGNORECASE)),
        ("Licenciatura", re.compile(r"\b(licenciatura|licenciado|carrera\s+universitaria|t[ií]tulo\s+universitario)\b", re.IGNORECASE)),
        ("Técnico", re.compile(r"\b(t[eé]cnico\s+superior|tsu|carrera\s+t[eé]cnica)\b", re.IGNORECASE)),
        ("Bachillerato", re.compile(r"\b(bachillerato|preparatoria)\b", re.IGNORECASE)),
    ]

    EDUCATION_AREA_PATTERNS: List[Tuple[str, re.Pattern]] = [
        ("Ciencias de la Computación", re.compile(r"\b(ciencias\s+de\s+la\s+computaci[oó]n|computer\s+science)\b", re.IGNORECASE)),
        ("Informática", re.compile(r"\b(inform[aá]tica)\b", re.IGNORECASE)),
        ("Sistemas", re.compile(r"\b(sistemas(\s+computacionales)?|tecnolog[ií]as\s+de\s+la\s+informaci[oó]n|tic)\b", re.IGNORECASE)),
        ("Estadística", re.compile(r"\b(estad[ií]stica)\b", re.IGNORECASE)),
        ("Matemáticas", re.compile(r"\b(matem[aá]ticas)\b", re.IGNORECASE)),
        ("Mecatrónica", re.compile(r"\b(mecatr[oó]nica)\b", re.IGNORECASE)),
        ("Electrónica", re.compile(r"\b(electr[oó]nica)\b", re.IGNORECASE)),
        ("Actuaría", re.compile(r"\b(actuar[ií]a)\b", re.IGNORECASE)),
        ("Física", re.compile(r"\b(f[ií]sica)\b", re.IGNORECASE)),
        ("Diseño Gráfico", re.compile(r"\b(dise[nñ]o\s+gr[aá]fico)\b", re.IGNORECASE)),
    ]

    LANGUAGES: List[Tuple[str, re.Pattern]] = [
        ("Inglés", re.compile(r"\b(ingl[eé]s|english)\b", re.IGNORECASE)),
        ("Francés", re.compile(r"\b(franc[eé]s|french)\b", re.IGNORECASE)),
        ("Alemán", re.compile(r"\b(alem[aá]n|german)\b", re.IGNORECASE)),
        ("Portugués", re.compile(r"\b(portugu[eé]s|portuguese)\b", re.IGNORECASE)),
    ]

    LANGUAGE_LEVEL_MAP: List[Tuple[str, re.Pattern]] = [
        ("Nativo", re.compile(r"\b(nativo|native)\b", re.IGNORECASE)),
        ("Fluido", re.compile(r"\b(c2|fluido|fluent|biling[uü]e|bilingual)\b", re.IGNORECASE)),
        ("Avanzado", re.compile(r"\b(c1|avanzado|advanced)\b", re.IGNORECASE)),
        ("Conversacional", re.compile(r"\b(b2|conversacional|conversational)\b", re.IGNORECASE)),
        ("Intermedio", re.compile(r"\b(b1|intermedio|intermediate)\b", re.IGNORECASE)),
        ("Básico", re.compile(r"\b(a1|a2|b[aá]sico|basic)\b", re.IGNORECASE)),
    ]

    SOFT_SKILLS: List[Tuple[str, re.Pattern]] = [
        ("Comunicación efectiva", re.compile(r"\b(comunicaci[oó]n(\s+efectiva|\s+asertiva)?)\b", re.IGNORECASE)),
        ("Trabajo en equipo", re.compile(r"\b(trabajo\s+en\s+equipo|colaboraci[oó]n)\b", re.IGNORECASE)),
        ("Resolución de problemas", re.compile(r"\b(resoluci[oó]n\s+de\s+problemas|soluci[oó]n\s+de\s+problemas)\b", re.IGNORECASE)),
        ("Liderazgo", re.compile(r"\b(liderazgo)\b", re.IGNORECASE)),
        ("Proactividad", re.compile(r"\b(proactiv[oa]|proactividad)\b", re.IGNORECASE)),
        ("Adaptabilidad", re.compile(r"\b(adaptabilidad|tolerancia\s+al\s+cambio)\b", re.IGNORECASE)),
        ("Pensamiento analítico", re.compile(r"\b(pensamiento\s+anal[ií]tico|capacidad\s+de\s+an[aá]lisis)\b", re.IGNORECASE)),
        ("Gestión del tiempo", re.compile(r"\b(gesti[oó]n\s+del\s+tiempo|organizaci[oó]n)\b", re.IGNORECASE)),
        ("Autodidacta", re.compile(r"\b(autodidacta|aprendizaje\s+continuo)\b", re.IGNORECASE)),
    ]

    BENEFITS: List[Tuple[str, re.Pattern]] = [
        ("Prestaciones de ley", re.compile(r"\b(prestaciones\s+de\s+ley)\b", re.IGNORECASE)),
        ("Prestaciones superiores", re.compile(r"\b(prestaciones\s+superiores)\b", re.IGNORECASE)),
        ("Seguro de gastos médicos mayores", re.compile(r"\b(seguro\s+de\s+gastos\s+m[eé]dicos(\s+mayores)?|sgmm)\b", re.IGNORECASE)),
        ("Vales de despensa", re.compile(r"\b(vales\s+de\s+despensa)\b", re.IGNORECASE)),
        ("Fondo de ahorro", re.compile(r"\b(fondo\s+de\s+ahorro)\b", re.IGNORECASE)),
        ("Aguinaldo superior", re.compile(r"\b(aguinaldo\s+(de\s+)?(30|20|15)\s+d[ií]as|aguinaldo\s+superior)\b", re.IGNORECASE)),
        ("Vacaciones superiores", re.compile(r"\b(vacaciones\s+superiores|d[ií]as\s+de\s+vacaciones\s+adicionales)\b", re.IGNORECASE)),
        ("Seguro de vida", re.compile(r"\b(seguro\s+de\s+vida)\b", re.IGNORECASE)),
        ("Bono de desempeño", re.compile(r"\b(bono(s)?\s+(de\s+desempe[nñ]o|anual|de\s+productividad))\b", re.IGNORECASE)),
        ("Capacitación continua", re.compile(r"\b(capacitaci[oó]n(\s+continua)?|plan\s+de\s+carrera)\b", re.IGNORECASE)),
        ("Horario flexible", re.compile(r"\b(horario\s+flexible|flexibilidad\s+de\s+horario)\b", re.IGNORECASE)),
        ("Home office", re.compile(r"\b(home\s*office|apoyo\s+para\s+home\s*office)\b", re.IGNORECASE)),
    ]

    def __init__(self, db_manager: Any):
        self.db_manager = db_manager
        self._skill_matchers: List[Tuple[str, str, re.Pattern]] = []
        self._load_catalog()

    def _load_catalog(self):
        try:
            skills = self.db_manager.get_catalog_skills()
            self._skill_matchers = [
                (row["nombre"], row["categoria"], _build_boundary_pattern(row["nombre"]))
                for row in skills
                if row.get("nombre") and row.get("categoria")
            ]
        except Exception as e:
            logger.warning(f"No se pudo cargar cat_habilidades para el extractor local: {e}")
            self._skill_matchers = []

    def _extract_experience_years(self, text: str) -> Dict[str, Optional[int]]:
        # Rango: "3 a 5 años", "de 2 a 4 años", "2-4 años", "2 - 5 years"
        range_match = re.search(
            r"(?:de\s+)?(\d{1,2})\s*(?:a|-|–)\s*(\d{1,2})\s*\+?\s*(?:a[nñ]os?|years?)\s*(?:de\s+experiencia|of\s+experience)?",
            text,
            re.IGNORECASE,
        )
        if range_match:
            min_y = int(range_match.group(1))
            max_y = int(range_match.group(2))
            if 0 <= min_y <= max_y <= 25:
                return {"minimo": min_y, "maximo": max_y}

        # Mínimo: "mínimo 3 años", "al menos 2 años", "3+ años", "+3 años"
        min_patterns = [
            re.compile(r"(?:m[ií]nimo|al\s+menos|desde|con)\s+(\d{1,2})\s*\+?\s*(?:a[nñ]os?|years?)", re.IGNORECASE),
            re.compile(r"(\d{1,2})\s*\+\s*(?:a[nñ]os?|years?)", re.IGNORECASE),
            re.compile(r"\+\s*(\d{1,2})\s*(?:a[nñ]os?|years?)", re.IGNORECASE),
            re.compile(r"experiencia\s+(?:de\s+)?(\d{1,2})\s*(?:a[nñ]os?|years?)", re.IGNORECASE),
        ]
        for pattern in min_patterns:
            match = pattern.search(text)
            if match:
                years = int(match.group(1))
                if 0 <= years <= 25:
                    return {"minimo": years, "maximo": None}

        return {"minimo": None, "maximo": None}

    def _extract_languages(self, text: str) -> List[Dict[str, Optional[str]]]:
        found: List[Dict[str, Optional[str]]] = []
        for lang_name, lang_pattern in self.LANGUAGES:
            match = lang_pattern.search(text)
            if not match:
                continue
            start = max(0, match.start() - 25)
            end = min(len(text), match.end() + 45)
            window = text[start:end]
            detected_level: Optional[str] = None
            for level_name, level_pattern in self.LANGUAGE_LEVEL_MAP:
                if level_pattern.search(window):
                    detected_level = level_name
                    break
            found.append({"idioma": lang_name, "nivel": detected_level})
        return found

    def extract(self, puesto: str = "", descripcion_cruda: str = "") -> Dict[str, Any]:
        """Extrae atributos estructurados a partir del título y descripción de una vacante."""
        if not self._skill_matchers:
            self._load_catalog()

        combined = f"{puesto or ''}\n{descripcion_cruda or ''}".strip()
        if not combined:
            return {}

        habilidades_tecnicas: Dict[str, List[str]] = {}
        for nombre, categoria, pattern in self._skill_matchers:
            if pattern.search(combined):
                habilidades_tecnicas.setdefault(categoria, []).append(nombre)

        nivel_experiencia = next(
            (label for label, pat in self.EXPERIENCE_LEVEL_PATTERNS if pat.search(combined)),
            None,
        )
        modalidad_trabajo = next(
            (label for label, pat in self.MODALITY_PATTERNS if pat.search(combined)),
            None,
        )
        tipo_contrato = next(
            (label for label, pat in self.CONTRACT_PATTERNS if pat.search(combined)),
            None,
        )
        edu_nivel = next(
            (label for label, pat in self.EDUCATION_LEVEL_PATTERNS if pat.search(combined)),
            None,
        )
        edu_areas = [
            label for label, pat in self.EDUCATION_AREA_PATTERNS if pat.search(combined)
        ]

        return {
            "habilidades_tecnicas": habilidades_tecnicas,
            "anios_experiencia_requeridos": self._extract_experience_years(combined),
            "nivel_experiencia": nivel_experiencia,
            "modalidad_trabajo": modalidad_trabajo,
            "tipo_contrato": tipo_contrato,
            "educacion_requerida": {"nivel": edu_nivel, "area": edu_areas},
            "idiomas": self._extract_languages(combined),
            "habilidades_blandas": [
                label for label, pat in self.SOFT_SKILLS if pat.search(combined)
            ],
            "prestaciones_beneficios": [
                label for label, pat in self.BENEFITS if pat.search(combined)
            ],
        }
