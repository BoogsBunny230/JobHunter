# core/cv_generator.py
import logging
import os
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from jinja2 import Environment, select_autoescape

from core.matcher import VacancyMatcher, normalize_skill

logger = logging.getLogger(__name__)

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GENERATED_CVS_DIR = os.path.join(BASE_DIR, "generated_cvs")


ATS_CLASSIC_TEMPLATE = """<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8">
<title>{{ full_name }} - CV</title>
<style>
  @page { size: letter; margin: 14mm 15mm; }
  * { box-sizing: border-box; }
  body {
    font-family: "Segoe UI", Arial, Helvetica, sans-serif;
    color: #111827;
    font-size: 10.2pt;
    line-height: 1.42;
    margin: 0;
    padding: 0;
  }
  .header { border-bottom: 1.5px solid #111827; padding-bottom: 8px; margin-bottom: 12px; }
  .name { font-size: 19pt; font-weight: 700; letter-spacing: 0.2px; margin: 0; color: #0f172a; }
  .headline { font-size: 11pt; font-weight: 600; color: #374151; margin: 2px 0 6px 0; }
  .contact { font-size: 9pt; color: #374151; }
  .contact span + span::before { content: " • "; color: #9ca3af; }
  .section { margin-bottom: 11px; }
  .section-title {
    font-size: 10.5pt;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.7px;
    border-bottom: 1px solid #d1d5db;
    padding-bottom: 2px;
    margin: 0 0 6px 0;
    color: #111827;
  }
  p { margin: 0 0 5px 0; }
  .skills-line { font-size: 9.8pt; color: #1f2937; }
  .entry { margin-bottom: 8px; page-break-inside: avoid; }
  .entry-header { display: flex; justify-content: space-between; align-items: baseline; font-weight: 700; }
  .entry-sub { display: flex; justify-content: space-between; font-size: 9.4pt; color: #4b5563; margin-bottom: 3px; }
  ul { margin: 3px 0 0 18px; padding: 0; }
  li { margin-bottom: 2px; }
  .two-col { display: flex; justify-content: space-between; gap: 16px; }
  .two-col > div { flex: 1; }
</style>
</head>
<body>
  <header class="header">
    <h1 class="name">{{ full_name }}</h1>
    {% if target_headline %}<div class="headline">{{ target_headline }}</div>{% endif %}
    <div class="contact">
      {% if location %}<span>{{ location }}</span>{% endif %}
      {% if email %}<span>{{ email }}</span>{% endif %}
      {% if phone %}<span>{{ phone }}</span>{% endif %}
      {% if linkedin_url %}<span>{{ linkedin_url }}</span>{% endif %}
      {% if github_url %}<span>{{ github_url }}</span>{% endif %}
      {% if portfolio_url %}<span>{{ portfolio_url }}</span>{% endif %}
    </div>
  </header>

  {% if tailored_summary %}
  <section class="section">
    <h2 class="section-title">Perfil Profesional</h2>
    <p>{{ tailored_summary }}</p>
  </section>
  {% endif %}

  {% if ordered_skills %}
  <section class="section">
    <h2 class="section-title">Habilidades Técnicas</h2>
    <p class="skills-line"><strong>Competencias clave:</strong> {{ ordered_skills | join(', ') }}</p>
  </section>
  {% endif %}

  {% if experience %}
  <section class="section">
    <h2 class="section-title">Experiencia Profesional</h2>
    {% for exp in experience %}
    <div class="entry">
      <div class="entry-header">
        <span>{{ exp.role }}</span>
        <span>{{ exp.period }}</span>
      </div>
      <div class="entry-sub">
        <span>{{ exp.company }}</span>
        {% if exp.tags %}<span>{{ exp.tags | join(', ') }}</span>{% endif %}
      </div>
      {% if exp.description %}<p>{{ exp.description }}</p>{% endif %}
      {% if exp.highlights %}
      <ul>
        {% for item in exp.highlights %}<li>{{ item }}</li>{% endfor %}
      </ul>
      {% endif %}
    </div>
    {% endfor %}
  </section>
  {% endif %}

  {% if projects %}
  <section class="section">
    <h2 class="section-title">Proyectos Relevantes</h2>
    {% for proj in projects %}
    <div class="entry">
      <div class="entry-header">
        <span>{{ proj.name }}</span>
        {% if proj.url %}<span style="font-weight:400; font-size:9pt; color:#374151;">{{ proj.url }}</span>{% endif %}
      </div>
      {% if proj.tags %}<div class="entry-sub"><span>Tecnologías: {{ proj.tags | join(', ') }}</span></div>{% endif %}
      {% if proj.description %}<p>{{ proj.description }}</p>{% endif %}
    </div>
    {% endfor %}
  </section>
  {% endif %}

  {% if education %}
  <section class="section">
    <h2 class="section-title">Educación</h2>
    {% for edu in education %}
    <div class="entry">
      <div class="entry-header">
        <span>{{ edu.degree }}</span>
        <span>{{ edu.period }}</span>
      </div>
      <div class="entry-sub"><span>{{ edu.institution }}</span></div>
    </div>
    {% endfor %}
  </section>
  {% endif %}

  {% if languages or certifications %}
  <section class="section two-col">
    {% if languages %}
    <div>
      <h2 class="section-title">Idiomas</h2>
      <ul>
        {% for lang in languages %}<li><strong>{{ lang.idioma }}</strong>{% if lang.nivel %}: {{ lang.nivel }}{% endif %}</li>{% endfor %}
      </ul>
    </div>
    {% endif %}
    {% if certifications %}
    <div>
      <h2 class="section-title">Certificaciones</h2>
      <ul>
        {% for cert in certifications %}<li>{{ cert }}</li>{% endfor %}
      </ul>
    </div>
    {% endif %}
  </section>
  {% endif %}
</body>
</html>
"""


MODERN_CLEAN_TEMPLATE = """<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8">
<title>{{ full_name }} - CV</title>
<style>
  @page { size: letter; margin: 13mm 15mm; }
  * { box-sizing: border-box; }
  body {
    font-family: "Segoe UI", Roboto, Arial, sans-serif;
    color: #1e293b;
    font-size: 10pt;
    line-height: 1.44;
    margin: 0;
    padding: 0;
  }
  .header {
    border-left: 4px solid #2563eb;
    padding-left: 12px;
    margin-bottom: 14px;
  }
  .name { font-size: 20pt; font-weight: 700; margin: 0; color: #0f172a; }
  .headline { font-size: 11.2pt; font-weight: 600; color: #1d4ed8; margin: 2px 0 6px 0; }
  .contact { font-size: 8.8pt; color: #475569; display: flex; flex-wrap: wrap; gap: 6px 12px; }
  .section { margin-bottom: 12px; }
  .section-title {
    font-size: 10pt;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.9px;
    color: #1d4ed8;
    border-bottom: 1.5px solid #e2e8f0;
    padding-bottom: 3px;
    margin: 0 0 7px 0;
  }
  p { margin: 0 0 5px 0; }
  .chips { display: flex; flex-wrap: wrap; gap: 5px; }
  .chip {
    display: inline-block;
    padding: 2px 8px;
    border-radius: 4px;
    font-size: 8.8pt;
    background: #f1f5f9;
    border: 1px solid #cbd5e1;
    color: #0f172a;
  }
  .chip-match {
    background: #eff6ff;
    border-color: #93c5fd;
    color: #1e40af;
    font-weight: 600;
  }
  .entry { margin-bottom: 9px; page-break-inside: avoid; }
  .entry-header { display: flex; justify-content: space-between; align-items: baseline; }
  .entry-role { font-weight: 700; color: #0f172a; font-size: 10.4pt; }
  .entry-period { font-size: 9pt; color: #64748b; font-weight: 600; }
  .entry-company { font-size: 9.4pt; color: #334155; font-weight: 600; margin-bottom: 3px; }
  ul { margin: 3px 0 0 18px; padding: 0; }
  li { margin-bottom: 2.5px; }
  .two-col { display: flex; justify-content: space-between; gap: 18px; }
  .two-col > div { flex: 1; }
</style>
</head>
<body>
  <header class="header">
    <h1 class="name">{{ full_name }}</h1>
    {% if target_headline %}<div class="headline">{{ target_headline }}</div>{% endif %}
    <div class="contact">
      {% if location %}<span>{{ location }}</span>{% endif %}
      {% if email %}<span>{{ email }}</span>{% endif %}
      {% if phone %}<span>{{ phone }}</span>{% endif %}
      {% if linkedin_url %}<span>{{ linkedin_url }}</span>{% endif %}
      {% if github_url %}<span>{{ github_url }}</span>{% endif %}
      {% if portfolio_url %}<span>{{ portfolio_url }}</span>{% endif %}
    </div>
  </header>

  {% if tailored_summary %}
  <section class="section">
    <h2 class="section-title">Resumen Profesional</h2>
    <p>{{ tailored_summary }}</p>
  </section>
  {% endif %}

  {% if ordered_skills %}
  <section class="section">
    <h2 class="section-title">Stack y Competencias Clave</h2>
    <div class="chips">
      {% for skill in ordered_skills %}
      <span class="chip {% if skill in highlighted_skills %}chip-match{% endif %}">{{ skill }}</span>
      {% endfor %}
    </div>
  </section>
  {% endif %}

  {% if experience %}
  <section class="section">
    <h2 class="section-title">Experiencia Profesional</h2>
    {% for exp in experience %}
    <div class="entry">
      <div class="entry-header">
        <span class="entry-role">{{ exp.role }}</span>
        <span class="entry-period">{{ exp.period }}</span>
      </div>
      <div class="entry-company">{{ exp.company }}{% if exp.tags %} — <span style="font-weight:400; color:#64748b;">{{ exp.tags | join(', ') }}</span>{% endif %}</div>
      {% if exp.description %}<p>{{ exp.description }}</p>{% endif %}
      {% if exp.highlights %}
      <ul>
        {% for item in exp.highlights %}<li>{{ item }}</li>{% endfor %}
      </ul>
      {% endif %}
    </div>
    {% endfor %}
  </section>
  {% endif %}

  {% if projects %}
  <section class="section">
    <h2 class="section-title">Proyectos Destacados</h2>
    {% for proj in projects %}
    <div class="entry">
      <div class="entry-header">
        <span class="entry-role">{{ proj.name }}</span>
        {% if proj.url %}<span class="entry-period">{{ proj.url }}</span>{% endif %}
      </div>
      {% if proj.tags %}<div class="entry-company" style="font-weight:400; color:#475569;">{{ proj.tags | join(' · ') }}</div>{% endif %}
      {% if proj.description %}<p>{{ proj.description }}</p>{% endif %}
    </div>
    {% endfor %}
  </section>
  {% endif %}

  {% if education %}
  <section class="section">
    <h2 class="section-title">Formación Académica</h2>
    {% for edu in education %}
    <div class="entry">
      <div class="entry-header">
        <span class="entry-role">{{ edu.degree }}</span>
        <span class="entry-period">{{ edu.period }}</span>
      </div>
      <div class="entry-company" style="font-weight:400;">{{ edu.institution }}</div>
    </div>
    {% endfor %}
  </section>
  {% endif %}

  {% if languages or certifications %}
  <section class="section two-col">
    {% if languages %}
    <div>
      <h2 class="section-title">Idiomas</h2>
      <ul>
        {% for lang in languages %}<li><strong>{{ lang.idioma }}</strong>{% if lang.nivel %}: {{ lang.nivel }}{% endif %}</li>{% endfor %}
      </ul>
    </div>
    {% endif %}
    {% if certifications %}
    <div>
      <h2 class="section-title">Certificaciones</h2>
      <ul>
        {% for cert in certifications %}<li>{{ cert }}</li>{% endfor %}
      </ul>
    </div>
    {% endif %}
  </section>
  {% endif %}
</body>
</html>
"""


def _sanitize_filename(value: str, fallback: str = "item") -> str:
    cleaned = re.sub(r"[^\w\s-]", "", value or "", flags=re.UNICODE).strip()
    cleaned = re.sub(r"[-\s]+", "_", cleaned)
    return (cleaned[:40] or fallback).strip("_")


def _find_chrome_executable() -> Optional[str]:
    candidates = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        os.path.join(os.environ.get("LOCALAPPDATA", ""), r"Google\Chrome\Application\chrome.exe"),
        shutil.which("chrome"),
        shutil.which("chrome.exe"),
    ]
    for path in candidates:
        if path and os.path.isfile(path):
            return path
    return None


class CVGenerator:
    """Adapta un perfil maestro a una vacante concreta y genera HTML/PDF ATS-friendly."""

    def __init__(self):
        self.env = Environment(autoescape=select_autoescape(["html", "xml"]))
        self.templates = {
            "ats_classic": self.env.from_string(ATS_CLASSIC_TEMPLATE),
            "modern_clean": self.env.from_string(MODERN_CLEAN_TEMPLATE),
        }

    def build_tailored_context(
        self,
        profile: Dict[str, Any],
        vacancy_detail: Dict[str, Any],
        custom_summary: Optional[str] = None,
        extra_keywords: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        match = VacancyMatcher.calculate_match(profile, vacancy_detail)
        matched_norm = {normalize_skill(s) for s in match["matched_skills"]}
        vacancy_text_lower = f"{vacancy_detail.get('puesto') or ''} {vacancy_detail.get('descripcion_cruda') or ''}".lower()

        # Ordenar skills priorizando las coincidentes con la vacante y palabras clave extra
        ordered_skills: List[str] = []
        highlighted_skills: List[str] = []
        seen_norm = set()

        def _add_skill(s: str, highlight: bool = False):
            clean = str(s).strip()
            norm = normalize_skill(clean)
            if not clean or norm in seen_norm:
                return
            seen_norm.add(norm)
            ordered_skills.append(clean)
            if highlight:
                highlighted_skills.append(clean)

        for ms in match["matched_skills"]:
            _add_skill(ms, highlight=True)
        for kw in extra_keywords or []:
            _add_skill(kw, highlight=True)
        for ps in profile.get("skills") or []:
            is_hi = normalize_skill(str(ps)) in matched_norm
            _add_skill(str(ps), highlight=is_hi)

        def _relevance_score(tags: List[str], text: str) -> int:
            score = 0
            for t in tags:
                nt = normalize_skill(str(t))
                if nt in matched_norm or nt in vacancy_text_lower:
                    score += 3
            low = text.lower()
            for ms in match["matched_skills"]:
                if ms.lower() in low:
                    score += 2
            return score

        # Reordenar experiencia y sus bullets según afinidad con la vacante
        ranked_experience = []
        for idx, exp in enumerate(profile.get("experience") or []):
            exp_copy = dict(exp)
            tags = [str(t) for t in (exp_copy.get("tags") or [])]
            highlights = [str(h) for h in (exp_copy.get("highlights") or []) if str(h).strip()]
            highlights_sorted = sorted(
                highlights,
                key=lambda h: sum(1 for ms in match["matched_skills"] if ms.lower() in h.lower()),
                reverse=True,
            )
            exp_copy["highlights"] = highlights_sorted
            rel = _relevance_score(tags, f"{exp_copy.get('role', '')} {exp_copy.get('description', '')} {' '.join(highlights)}")
            ranked_experience.append((rel, -idx, exp_copy))
        ranked_experience.sort(key=lambda x: (x[0], x[1]), reverse=True)

        ranked_projects = []
        for idx, proj in enumerate(profile.get("projects") or []):
            proj_copy = dict(proj)
            tags = [str(t) for t in (proj_copy.get("tags") or [])]
            rel = _relevance_score(tags, f"{proj_copy.get('name', '')} {proj_copy.get('description', '')}")
            ranked_projects.append((rel, -idx, proj_copy))
        ranked_projects.sort(key=lambda x: (x[0], x[1]), reverse=True)

        base_summary = (profile.get("summary") or "").strip()
        puesto = (vacancy_detail.get("puesto") or "").strip()
        if custom_summary is not None and custom_summary.strip():
            tailored_summary = custom_summary.strip()
        else:
            top_skills = ", ".join(highlighted_skills[:6])
            if base_summary and top_skills and puesto:
                tailored_summary = f"{base_summary} Orientado a {puesto}, con experiencia práctica en {top_skills}."
            elif top_skills and puesto:
                tailored_summary = f"Profesional enfocado en {puesto}, con experiencia comprobada aplicando {top_skills}."
            else:
                tailored_summary = base_summary

        target_headline = (profile.get("headline") or "").strip() or puesto

        return {
            "full_name": profile.get("full_name") or "Candidato",
            "target_headline": target_headline,
            "email": profile.get("email") or "",
            "phone": profile.get("phone") or "",
            "location": profile.get("location") or "",
            "linkedin_url": profile.get("linkedin_url") or "",
            "github_url": profile.get("github_url") or "",
            "portfolio_url": profile.get("portfolio_url") or "",
            "tailored_summary": tailored_summary,
            "ordered_skills": ordered_skills,
            "highlighted_skills": set(highlighted_skills),
            "experience": [item[2] for item in ranked_experience],
            "projects": [item[2] for item in ranked_projects],
            "education": profile.get("education") or [],
            "languages": profile.get("languages") or [],
            "certifications": profile.get("certifications") or [],
            "match": match,
        }

    def render_html(self, context: Dict[str, Any], template_style: str = "ats_classic") -> str:
        tpl = self.templates.get(template_style) or self.templates["ats_classic"]
        return tpl.render(**context)

    def generate_pdf(
        self,
        profile: Dict[str, Any],
        vacancy_detail: Dict[str, Any],
        template_style: str = "ats_classic",
        custom_summary: Optional[str] = None,
        extra_keywords: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        chrome_exe = _find_chrome_executable()
        if not chrome_exe:
            raise RuntimeError("No se encontró Google Chrome instalado para renderizar el PDF.")

        os.makedirs(GENERATED_CVS_DIR, exist_ok=True)

        context = self.build_tailored_context(
            profile=profile,
            vacancy_detail=vacancy_detail,
            custom_summary=custom_summary,
            extra_keywords=extra_keywords,
        )
        html_content = self.render_html(context, template_style=template_style)

        safe_name = _sanitize_filename(profile.get("full_name", "CV"), "CV")
        safe_company = _sanitize_filename(vacancy_detail.get("empresa") or vacancy_detail.get("puesto") or "Vacante", "Vacante")
        timestamp = int(time.time())
        file_name = f"CV_{safe_name}_{safe_company}_{vacancy_detail['id_vacante']}_{timestamp}.pdf"
        pdf_path = os.path.join(GENERATED_CVS_DIR, file_name)

        with tempfile.TemporaryDirectory() as tmp_dir:
            html_path = os.path.join(tmp_dir, "cv.html")
            user_data_dir = os.path.join(tmp_dir, "chrome_profile")
            os.makedirs(user_data_dir, exist_ok=True)
            with open(html_path, "w", encoding="utf-8") as f:
                f.write(html_content)

            file_uri = Path(html_path).as_uri()
            cmd = [
                chrome_exe,
                "--headless=new",
                "--disable-gpu",
                "--no-first-run",
                "--no-default-browser-check",
                "--no-pdf-header-footer",
                f"--user-data-dir={user_data_dir}",
                f"--print-to-pdf={pdf_path}",
                file_uri,
            ]
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
            if proc.returncode != 0 or not os.path.isfile(pdf_path) or os.path.getsize(pdf_path) == 0:
                raise RuntimeError(
                    f"Chrome headless no pudo generar el PDF (code={proc.returncode}): {proc.stderr or proc.stdout}"
                )

        return {
            "id_vacante": vacancy_detail["id_vacante"],
            "id_profile": profile.get("id_profile"),
            "template_style": template_style,
            "match_score": context["match"]["score"],
            "matched_skills": context["match"]["matched_skills"],
            "missing_skills": context["match"]["missing_skills"],
            "tailored_summary": context["tailored_summary"],
            "file_name": file_name,
            "file_path": pdf_path,
            "html_content": html_content,
        }
