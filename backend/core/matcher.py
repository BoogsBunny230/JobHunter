# core/matcher.py
import re
from typing import Any, Dict, Iterable, List, Tuple

SKILL_ALIASES: Dict[str, str] = {
    "js": "javascript",
    "ts": "typescript",
    "node": "node.js",
    "nodejs": "node.js",
    "reactjs": "react",
    "react.js": "react",
    "vuejs": "vue.js",
    "nextjs": "next.js",
    "expressjs": "express.js",
    "postgres": "postgresql",
    "mssql": "microsoft sql server",
    "sql server": "microsoft sql server",
    "aws": "amazon web services",
    "amazon web services": "amazon web services",
    "gcp": "google cloud",
    "google_cloud": "google cloud",
    "google cloud platform": "google cloud",
    "oracle_cloud": "oracle cloud",
    "csharp": "c#",
    "dotnet": ".net",
    "asp.net": ".net",
    "k8s": "kubernetes",
    "py": "python",
    "golang": "go",
    "tailwind": "tailwindcss",
    "tailwind css": "tailwindcss",
    "ci cd": "ci/cd",
}


def normalize_skill(skill: str) -> str:
    cleaned = re.sub(r"\s+", " ", (skill or "").strip().lower())
    return SKILL_ALIASES.get(cleaned, cleaned)


def _extract_vacancy_skills(vacancy: Dict[str, Any]) -> List[str]:
    raw_skills = vacancy.get("habilidades")
    collected: List[str] = []
    if isinstance(raw_skills, str):
        collected = [s.strip() for s in raw_skills.split(",") if s.strip()]
    elif isinstance(raw_skills, dict):
        for items in raw_skills.values():
            if isinstance(items, list):
                collected.extend(str(s).strip() for s in items if str(s).strip())
    elif isinstance(raw_skills, list):
        collected = [str(s).strip() for s in raw_skills if str(s).strip()]

    # Deduplicar preservando orden y forma original legible
    seen = set()
    unique: List[str] = []
    for skill in collected:
        norm = normalize_skill(skill)
        if norm and norm not in seen:
            seen.add(norm)
            unique.append(skill)
    return unique


def _skill_in_text(skill: str, text_lower: str) -> bool:
    candidates = [skill.lower(), normalize_skill(skill)]
    for term in candidates:
        if not term:
            continue
        escaped = re.escape(term)
        if re.search(rf"(?<![a-z0-9_]){escaped}(?![a-z0-9_])", text_lower):
            return True
    return False


class VacancyMatcher:
    """Calcula compatibilidad porcentual entre un perfil de CV y una vacante."""

    @staticmethod
    def calculate_match(profile: Dict[str, Any], vacancy: Dict[str, Any]) -> Dict[str, Any]:
        profile_skills: List[str] = [str(s).strip() for s in (profile.get("skills") or []) if str(s).strip()]
        profile_norm_map: Dict[str, str] = {normalize_skill(s): s for s in profile_skills}

        # También considerar tags de experiencia y proyectos como parte del repertorio técnico
        for exp in profile.get("experience") or []:
            for tag in exp.get("tags") or []:
                t = str(tag).strip()
                if t and normalize_skill(t) not in profile_norm_map:
                    profile_norm_map[normalize_skill(t)] = t
        for proj in profile.get("projects") or []:
            for tag in proj.get("tags") or []:
                t = str(tag).strip()
                if t and normalize_skill(t) not in profile_norm_map:
                    profile_norm_map[normalize_skill(t)] = t

        vacancy_skills = _extract_vacancy_skills(vacancy)
        text_corpus = f"{vacancy.get('puesto') or ''}\n{vacancy.get('descripcion_cruda') or ''}".lower()

        matched_skills: List[str] = []
        missing_skills: List[str] = []

        if vacancy_skills:
            for v_skill in vacancy_skills:
                v_norm = normalize_skill(v_skill)
                if v_norm in profile_norm_map:
                    matched_skills.append(v_skill)
                else:
                    missing_skills.append(v_skill)
            skills_score = round((len(matched_skills) / len(vacancy_skills)) * 100)
        elif profile_skills and text_corpus.strip():
            # Fallback si la vacante no tiene skills catalogadas: buscar skills del perfil en título/descripción
            hits = [s for s in profile_skills if _skill_in_text(s, text_corpus)]
            matched_skills = hits
            # Si al menos coincide con algo del título o 2+ skills en descripción, puntúa bien
            denominator = max(1, min(len(profile_skills), 6))
            skills_score = min(100, round((len(hits) / denominator) * 100))
        else:
            skills_score = 50

        # 2. Experiencia (15%)
        prof_years = profile.get("years_experience")
        vac_exp_min = vacancy.get("anios_exp_min")
        if vac_exp_min is None or prof_years is None:
            exp_score = 85
        else:
            diff = vac_exp_min - prof_years
            if diff <= 0:
                exp_score = 100
            elif diff == 1:
                exp_score = 75
            elif diff == 2:
                exp_score = 45
            else:
                exp_score = 20

        # 3. Modalidad (15%)
        preferred_mods = [m.strip().lower() for m in (profile.get("preferred_modalities") or []) if str(m).strip()]
        vac_mod = (vacancy.get("modalidad_trabajo") or vacancy.get("modalidad_trabajo_nombre") or "").strip().lower()
        if not preferred_mods or not vac_mod:
            modality_score = 80
        elif vac_mod in preferred_mods:
            modality_score = 100
        else:
            modality_score = 35

        # 4. Salario (10%)
        min_salary = profile.get("min_salary")
        vac_sal_ref = vacancy.get("salario_max") if vacancy.get("salario_max") is not None else vacancy.get("salario_min")
        if not min_salary or not vac_sal_ref:
            salary_score = 80
        elif vac_sal_ref >= min_salary:
            salary_score = 100
        else:
            salary_score = max(20, round((vac_sal_ref / min_salary) * 100))

        total_score = round(
            skills_score * 0.60
            + exp_score * 0.15
            + modality_score * 0.15
            + salary_score * 0.10
        )

        return {
            "score": max(0, min(100, total_score)),
            "matched_skills": matched_skills,
            "missing_skills": missing_skills,
            "breakdown": {
                "skills": skills_score,
                "experience": exp_score,
                "modality": modality_score,
                "salary": salary_score,
            },
        }
