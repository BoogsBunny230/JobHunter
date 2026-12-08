<script>
    // @ts-check
    import { onMount } from 'svelte';
    import { API_BASE_URL } from '$lib/config.js';
    import { Plus, Save, Trash2, Copy, Star, Sparkles, X } from 'lucide-svelte';

    /** @typedef {import('$lib/types').CVProfile} CVProfile */

    /** @returns {CVProfile} */
    function createEmptyProfile() {
        return {
            name: 'Perfil Principal',
            is_default: true,
            full_name: '',
            headline: '',
            email: '',
            phone: '',
            location: '',
            linkedin_url: '',
            github_url: '',
            portfolio_url: '',
            summary: '',
            years_experience: 2,
            preferred_modalities: ['Remoto', 'Híbrido'],
            min_salary: null,
            skills: [],
            experience: [],
            projects: [],
            education: [],
            languages: [{ idioma: 'Español', nivel: 'Nativo' }],
            certifications: [],
        };
    }

    /** @type {CVProfile[]} */
    let profiles = [];
    /** @type {number | null} */
    let selectedId = null;
    /** @type {CVProfile} */
    let form = createEmptyProfile();
    /** @type {string[]} */
    let catalogSkills = [];
    let skillQuery = '';
    let newSkillInput = '';
    let newCertInput = '';

    let isLoading = true;
    let isSaving = false;
    let statusMessage = '';
    let errorMessage = '';

    onMount(async () => {
        await Promise.all([loadProfiles(), loadSkillCatalog()]);
        isLoading = false;
    });

    async function loadSkillCatalog() {
        try {
            const res = await fetch(`${API_BASE_URL}/filters/options`);
            if (res.ok) {
                const data = await res.json();
                catalogSkills = (data.habilidades || []).map((/** @type {{label: string}} */ s) => s.label);
            }
        } catch (e) {
            console.error('Error cargando catálogo de habilidades', e);
        }
    }

    async function loadProfiles() {
        try {
            const res = await fetch(`${API_BASE_URL}/profiles`);
            if (!res.ok) throw new Error(`HTTP ${res.status}`);
            profiles = await res.json();
            if (profiles.length > 0) {
                const target = profiles.find(p => p.id_profile === selectedId)
                    || profiles.find(p => p.is_default)
                    || profiles[0];
                selectProfile(target);
            } else {
                selectedId = null;
                form = createEmptyProfile();
            }
        } catch (e) {
            errorMessage = 'No se pudieron cargar los perfiles.';
        }
    }

    /** @param {CVProfile} profile */
    function selectProfile(profile) {
        selectedId = profile.id_profile ?? null;
        form = JSON.parse(JSON.stringify(profile));
    }

    function startNewProfile() {
        selectedId = null;
        form = createEmptyProfile();
        form.name = `Perfil ${profiles.length + 1}`;
        form.is_default = profiles.length === 0;
        statusMessage = '';
        errorMessage = '';
    }

    function loadSampleProfile() {
        form = {
            ...form,
            name: form.name || 'Backend Python & APIs',
            full_name: form.full_name || 'Tu Nombre Completo',
            headline: 'Desarrollador Full-Stack / Backend Python & APIs',
            location: 'México (Remoto / Híbrido)',
            summary: 'Ingeniero de software enfocado en desarrollo backend, automatización, integración de APIs REST y aplicaciones web modernas escalables.',
            years_experience: 3,
            preferred_modalities: ['Remoto', 'Híbrido'],
            min_salary: 35000,
            skills: ['Python', 'FastAPI', 'SQL', 'PostgreSQL', 'JavaScript', 'TypeScript', 'React', 'Docker', 'Git'],
            experience: [
                {
                    company: 'Empresa Tecnológica',
                    role: 'Desarrollador Backend Python',
                    period: '2023 - Actualidad',
                    description: 'Diseño de microservicios REST y pipelines de extracción y procesamiento de datos.',
                    highlights: [
                        'Construcción de APIs de alto rendimiento con FastAPI y SQLite/PostgreSQL.',
                        'Automatización de procesos web y extracción estructurada con Python y Selenium.',
                    ],
                    tags: ['Python', 'FastAPI', 'PostgreSQL', 'Docker'],
                },
            ],
            projects: [
                {
                    name: 'JobHunter Crawler & CV Tailor',
                    url: 'github.com/usuario/jobhunter',
                    description: 'Plataforma local para scraping multiportal y generación de CVs adaptados a cada vacante.',
                    tags: ['Python', 'FastAPI', 'Svelte', 'SQLite'],
                },
            ],
            education: [
                {
                    institution: 'Instituto Tecnológico / Universidad',
                    degree: 'Ingeniería en Sistemas Computacionales',
                    period: '2018 - 2022',
                },
            ],
            languages: [
                { idioma: 'Español', nivel: 'Nativo' },
                { idioma: 'Inglés', nivel: 'Conversacional' },
            ],
            certifications: ['Docker & Kubernetes Fundamentals'],
        };
        statusMessage = 'Plantilla de ejemplo cargada. Ajusta tus datos reales y haz clic en Guardar Perfil.';
    }

    async function saveProfile() {
        errorMessage = '';
        statusMessage = '';
        if (!form.name.trim() || !form.full_name.trim()) {
            errorMessage = 'El nombre del perfil y tu nombre completo son obligatorios.';
            return;
        }
        isSaving = true;
        try {
            const isUpdate = Boolean(selectedId);
            const url = isUpdate ? `${API_BASE_URL}/profiles/${selectedId}` : `${API_BASE_URL}/profiles`;
            const method = isUpdate ? 'PUT' : 'POST';
            const res = await fetch(url, {
                method,
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(form),
            });
            if (!res.ok) {
                const err = await res.json().catch(() => ({}));
                throw new Error(err.detail || `Error HTTP ${res.status}`);
            }
            const saved = await res.json();
            selectedId = saved.id_profile;
            await loadProfiles();
            statusMessage = 'Perfil guardado correctamente.';
        } catch (e) {
            errorMessage = e instanceof Error ? e.message : 'Error al guardar el perfil.';
        } finally {
            isSaving = false;
        }
    }

    /** @param {number} id */
    async function setDefault(id) {
        await fetch(`${API_BASE_URL}/profiles/${id}/set-default`, { method: 'POST' });
        await loadProfiles();
    }

    /** @param {number} id */
    async function duplicate(id) {
        const res = await fetch(`${API_BASE_URL}/profiles/${id}/duplicate`, { method: 'POST' });
        if (res.ok) {
            const created = await res.json();
            selectedId = created.id_profile;
            await loadProfiles();
        }
    }

    /** @param {number} id */
    async function removeProfile(id) {
        if (!confirm('¿Eliminar este perfil de CV?')) return;
        await fetch(`${API_BASE_URL}/profiles/${id}`, { method: 'DELETE' });
        if (selectedId === id) selectedId = null;
        await loadProfiles();
    }

    /** @param {string} skill */
    function addSkill(skill) {
        const clean = skill.trim();
        if (!clean) return;
        if (!form.skills.some(s => s.toLowerCase() === clean.toLowerCase())) {
            form.skills = [...form.skills, clean];
        }
        newSkillInput = '';
    }

    /** @param {string} skill */
    function removeSkill(skill) {
        form.skills = form.skills.filter(s => s !== skill);
    }

    /** @param {string} mod */
    function toggleModality(mod) {
        if (form.preferred_modalities.includes(mod)) {
            form.preferred_modalities = form.preferred_modalities.filter(m => m !== mod);
        } else {
            form.preferred_modalities = [...form.preferred_modalities, mod];
        }
    }

    function addExperience() {
        form.experience = [...form.experience, { company: '', role: '', period: '', description: '', highlights: [], tags: [] }];
    }
    /** @param {number} idx */
    function removeExperience(idx) {
        form.experience = form.experience.filter((_, i) => i !== idx);
    }

    function addProject() {
        form.projects = [...form.projects, { name: '', url: '', description: '', tags: [] }];
    }
    /** @param {number} idx */
    function removeProject(idx) {
        form.projects = form.projects.filter((_, i) => i !== idx);
    }

    function addEducation() {
        form.education = [...form.education, { institution: '', degree: '', period: '' }];
    }
    /** @param {number} idx */
    function removeEducation(idx) {
        form.education = form.education.filter((_, i) => i !== idx);
    }

    function addLanguage() {
        form.languages = [...form.languages, { idioma: '', nivel: 'Intermedio' }];
    }
    /** @param {number} idx */
    function removeLanguage(idx) {
        form.languages = form.languages.filter((_, i) => i !== idx);
    }

    function addCertification() {
        const clean = newCertInput.trim();
        if (!clean) return;
        form.certifications = [...form.certifications, clean];
        newCertInput = '';
    }
    /** @param {number} idx */
    function removeCertification(idx) {
        form.certifications = form.certifications.filter((_, i) => i !== idx);
    }

    $: filteredSuggestions = catalogSkills
        .filter(s => !form.skills.some(existing => existing.toLowerCase() === s.toLowerCase()))
        .filter(s => !skillQuery.trim() || s.toLowerCase().includes(skillQuery.toLowerCase()))
        .slice(0, 24);
</script>

<div class="max-w-7xl mx-auto space-y-6">
    <div class="flex flex-wrap items-center justify-between gap-4">
        <div>
            <h1 class="text-3xl font-bold text-white">Mi Perfil / CVs Maestros</h1>
            <p class="text-sm text-gray-400 mt-1">
                Crea perfiles por especialidad (ej. Backend, Full-Stack, Datos) para calcular tu <strong>Match %</strong> y generar CVs PDF adaptados a cada vacante.
            </p>
        </div>
        <div class="flex gap-2">
            <button on:click={loadSampleProfile} class="flex items-center gap-2 bg-gray-700 hover:bg-gray-600 text-gray-100 text-sm font-medium px-3 py-2 rounded-md">
                <Sparkles class="w-4 h-4 text-amber-400" /> Cargar Ejemplo
            </button>
            <button on:click={startNewProfile} class="flex items-center gap-2 bg-blue-600 hover:bg-blue-700 text-white text-sm font-semibold px-4 py-2 rounded-md">
                <Plus class="w-4 h-4" /> Nuevo Perfil
            </button>
        </div>
    </div>

    {#if isLoading}
        <div class="bg-gray-800 p-8 rounded-lg text-center text-gray-400">Cargando perfiles...</div>
    {:else}
        <div class="grid grid-cols-1 lg:grid-cols-12 gap-6">
            <!-- Lista de Perfiles -->
            <aside class="lg:col-span-4 space-y-3">
                <h2 class="text-sm font-semibold uppercase tracking-wider text-gray-400">Perfiles Guardados ({profiles.length})</h2>
                {#if profiles.length === 0}
                    <div class="bg-gray-800 border border-gray-700 rounded-lg p-5 text-sm text-gray-400">
                        Aún no tienes perfiles. Llena el formulario de la derecha o haz clic en <strong>Cargar Ejemplo</strong> para empezar rápido.
                    </div>
                {:else}
                    {#each profiles as p (p.id_profile)}
                        <div class="bg-gray-800 border rounded-lg p-4 transition-colors {selectedId === p.id_profile ? 'border-blue-500 ring-1 ring-blue-500/40' : 'border-gray-700 hover:border-gray-600'}">
                            <button type="button" on:click={() => selectProfile(p)} class="w-full text-left">
                                <div class="flex items-center justify-between gap-2">
                                    <span class="font-semibold text-white">{p.name}</span>
                                    {#if p.is_default}
                                        <span class="px-2 py-0.5 text-xs rounded-full bg-amber-500/20 text-amber-300 font-medium">Predeterminado</span>
                                    {/if}
                                </div>
                                <p class="text-xs text-gray-400 mt-1 truncate">{p.headline || p.full_name}</p>
                                <p class="text-xs text-gray-500 mt-1">{p.skills.length} habilidades · {p.years_experience} años exp.</p>
                            </button>
                            <div class="flex items-center gap-2 mt-3 pt-2 border-t border-gray-700/70 text-xs">
                                {#if !p.is_default && p.id_profile}
                                    <button on:click={() => p.id_profile && setDefault(p.id_profile)} class="flex items-center gap-1 text-amber-400 hover:underline">
                                        <Star class="w-3.5 h-3.5" /> Hacer predeterminado
                                    </button>
                                {/if}
                                {#if p.id_profile}
                                    <button on:click={() => p.id_profile && duplicate(p.id_profile)} class="flex items-center gap-1 text-gray-300 hover:text-white ml-auto">
                                        <Copy class="w-3.5 h-3.5" /> Duplicar
                                    </button>
                                    <button on:click={() => p.id_profile && removeProfile(p.id_profile)} class="flex items-center gap-1 text-red-400 hover:text-red-300">
                                        <Trash2 class="w-3.5 h-3.5" />
                                    </button>
                                {/if}
                            </div>
                        </div>
                    {/each}
                {/if}
            </aside>

            <!-- Editor de Perfil -->
            <section class="lg:col-span-8 bg-gray-800 border border-gray-700 rounded-lg p-6 space-y-6">
                {#if statusMessage}
                    <div class="bg-emerald-950/60 border border-emerald-700 text-emerald-200 text-sm px-4 py-3 rounded-md">{statusMessage}</div>
                {/if}
                {#if errorMessage}
                    <div class="bg-red-950/60 border border-red-700 text-red-200 text-sm px-4 py-3 rounded-md">{errorMessage}</div>
                {/if}

                <!-- Datos Generales -->
                <div class="space-y-4">
                    <h3 class="text-lg font-semibold text-white border-b border-gray-700 pb-2">1. Identidad y Contacto</h3>
                    <div class="grid grid-cols-1 md:grid-cols-2 gap-4 text-sm">
                        <div>
                            <label for="prof-name" class="block text-gray-300 mb-1">Nombre del Perfil *</label>
                            <input id="prof-name" type="text" bind:value={form.name} placeholder="Ej. Backend Python" class="w-full bg-gray-700 border border-gray-600 rounded-md p-2 text-white" />
                        </div>
                        <div>
                            <label for="prof-fullname" class="block text-gray-300 mb-1">Nombre Completo en CV *</label>
                            <input id="prof-fullname" type="text" bind:value={form.full_name} placeholder="Tu nombre completo" class="w-full bg-gray-700 border border-gray-600 rounded-md p-2 text-white" />
                        </div>
                        <div class="md:col-span-2">
                            <label for="prof-headline" class="block text-gray-300 mb-1">Titular Profesional</label>
                            <input id="prof-headline" type="text" bind:value={form.headline} placeholder="Ej. Desarrollador Full-Stack | Python & React" class="w-full bg-gray-700 border border-gray-600 rounded-md p-2 text-white" />
                        </div>
                        <div>
                            <label for="prof-email" class="block text-gray-300 mb-1">Correo electrónico</label>
                            <input id="prof-email" type="email" bind:value={form.email} class="w-full bg-gray-700 border border-gray-600 rounded-md p-2 text-white" />
                        </div>
                        <div>
                            <label for="prof-phone" class="block text-gray-300 mb-1">Teléfono</label>
                            <input id="prof-phone" type="text" bind:value={form.phone} class="w-full bg-gray-700 border border-gray-600 rounded-md p-2 text-white" />
                        </div>
                        <div>
                            <label for="prof-loc" class="block text-gray-300 mb-1">Ubicación</label>
                            <input id="prof-loc" type="text" bind:value={form.location} placeholder="Ciudad, Estado, México" class="w-full bg-gray-700 border border-gray-600 rounded-md p-2 text-white" />
                        </div>
                        <div>
                            <label for="prof-linkedin" class="block text-gray-300 mb-1">LinkedIn URL</label>
                            <input id="prof-linkedin" type="text" bind:value={form.linkedin_url} class="w-full bg-gray-700 border border-gray-600 rounded-md p-2 text-white" />
                        </div>
                        <div>
                            <label for="prof-github" class="block text-gray-300 mb-1">GitHub URL</label>
                            <input id="prof-github" type="text" bind:value={form.github_url} class="w-full bg-gray-700 border border-gray-600 rounded-md p-2 text-white" />
                        </div>
                        <div>
                            <label for="prof-port" class="block text-gray-300 mb-1">Portafolio / Web</label>
                            <input id="prof-port" type="text" bind:value={form.portfolio_url} class="w-full bg-gray-700 border border-gray-600 rounded-md p-2 text-white" />
                        </div>
                        <div class="md:col-span-2">
                            <label for="prof-summary" class="block text-gray-300 mb-1">Resumen Profesional Base</label>
                            <textarea id="prof-summary" rows="3" bind:value={form.summary} class="w-full bg-gray-700 border border-gray-600 rounded-md p-2 text-white"></textarea>
                        </div>
                    </div>
                </div>

                <!-- Preferencias de Match -->
                <div class="space-y-4">
                    <h3 class="text-lg font-semibold text-white border-b border-gray-700 pb-2">2. Preferencias para Cálculo de Match</h3>
                    <div class="grid grid-cols-1 md:grid-cols-3 gap-4 text-sm">
                        <div>
                            <label for="prof-years" class="block text-gray-300 mb-1">Años de Experiencia</label>
                            <input id="prof-years" type="number" min="0" bind:value={form.years_experience} class="w-full bg-gray-700 border border-gray-600 rounded-md p-2 text-white" />
                        </div>
                        <div>
                            <label for="prof-salary" class="block text-gray-300 mb-1">Salario Mensual Esperado</label>
                            <input id="prof-salary" type="number" min="0" bind:value={form.min_salary} placeholder="Ej. 30000" class="w-full bg-gray-700 border border-gray-600 rounded-md p-2 text-white" />
                        </div>
                        <div>
                            <span class="block text-gray-300 mb-1">Modalidades Preferidas</span>
                            <div class="flex flex-wrap gap-2 pt-1">
                                {#each ['Remoto', 'Híbrido', 'Presencial'] as mod}
                                    <button
                                        type="button"
                                        on:click={() => toggleModality(mod)}
                                        class="px-3 py-1.5 rounded-md text-xs font-medium border transition-colors {form.preferred_modalities.includes(mod) ? 'bg-blue-600 border-blue-500 text-white' : 'bg-gray-700 border-gray-600 text-gray-300'}">
                                        {mod}
                                    </button>
                                {/each}
                            </div>
                        </div>
                    </div>
                </div>

                <!-- Habilidades -->
                <div class="space-y-3 text-sm">
                    <h3 class="text-lg font-semibold text-white border-b border-gray-700 pb-2">3. Habilidades Técnicas ({form.skills.length})</h3>
                    <div class="flex gap-2">
                        <input
                            type="text"
                            bind:value={newSkillInput}
                            on:keydown={(e) => { if (e.key === 'Enter') { e.preventDefault(); addSkill(newSkillInput); } }}
                            placeholder="Escribe una habilidad (ej. Python, React, SQL) y presiona Enter..."
                            class="flex-1 bg-gray-700 border border-gray-600 rounded-md p-2 text-white" />
                        <button type="button" on:click={() => addSkill(newSkillInput)} class="bg-blue-600 hover:bg-blue-700 text-white px-4 rounded-md font-medium">Agregar</button>
                    </div>
                    {#if form.skills.length > 0}
                        <div class="flex flex-wrap gap-2">
                            {#each form.skills as skill}
                                <span class="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-blue-900/50 border border-blue-700/60 text-blue-200 text-xs">
                                    {skill}
                                    <button type="button" on:click={() => removeSkill(skill)} class="hover:text-white"><X class="w-3 h-3" /></button>
                                </span>
                            {/each}
                        </div>
                    {/if}
                    <div class="bg-gray-900/50 border border-gray-700/80 rounded-md p-3 space-y-2">
                        <div class="flex items-center justify-between gap-2">
                            <span class="text-xs text-gray-400">Sugerencias del catálogo (clic para agregar):</span>
                            <input type="search" bind:value={skillQuery} placeholder="Filtrar catálogo..." class="bg-gray-700 border border-gray-600 rounded px-2 py-1 text-xs text-white" />
                        </div>
                        <div class="flex flex-wrap gap-1.5">
                            {#each filteredSuggestions as sug}
                                <button type="button" on:click={() => addSkill(sug)} class="px-2 py-1 rounded bg-gray-700 hover:bg-gray-600 text-gray-200 text-xs">+ {sug}</button>
                            {/each}
                        </div>
                    </div>
                </div>

                <!-- Experiencia -->
                <div class="space-y-3 text-sm">
                    <div class="flex items-center justify-between border-b border-gray-700 pb-2">
                        <h3 class="text-lg font-semibold text-white">4. Experiencia Profesional</h3>
                        <button type="button" on:click={addExperience} class="text-xs bg-gray-700 hover:bg-gray-600 text-white px-3 py-1.5 rounded-md">+ Agregar Puesto</button>
                    </div>
                    {#each form.experience as exp, idx}
                        <div class="bg-gray-900/40 border border-gray-700 rounded-md p-4 space-y-3">
                            <div class="flex justify-between items-center">
                                <span class="text-xs font-semibold text-gray-400">Experiencia #{idx + 1}</span>
                                <button type="button" on:click={() => removeExperience(idx)} class="text-xs text-red-400 hover:underline">Eliminar</button>
                            </div>
                            <div class="grid grid-cols-1 md:grid-cols-3 gap-3">
                                <input type="text" bind:value={exp.role} placeholder="Puesto" class="bg-gray-700 border border-gray-600 rounded p-2 text-white" />
                                <input type="text" bind:value={exp.company} placeholder="Empresa" class="bg-gray-700 border border-gray-600 rounded p-2 text-white" />
                                <input type="text" bind:value={exp.period} placeholder="Periodo (ej. 2022 - 2025)" class="bg-gray-700 border border-gray-600 rounded p-2 text-white" />
                            </div>
                            <textarea rows="2" bind:value={exp.description} placeholder="Descripción breve de responsabilidades..." class="w-full bg-gray-700 border border-gray-600 rounded p-2 text-white"></textarea>
                            <div class="grid grid-cols-1 md:grid-cols-2 gap-3">
                                <div>
                                    <label for="exp-hi-{idx}" class="block text-xs text-gray-400 mb-1">Logros (uno por línea)</label>
                                    <textarea
                                        id="exp-hi-{idx}"
                                        rows="3"
                                        value={(exp.highlights || []).join('\n')}
                                        on:input={(e) => { exp.highlights = e.currentTarget.value.split('\n').map(l => l.trim()).filter(Boolean); }}
                                        class="w-full bg-gray-700 border border-gray-600 rounded p-2 text-white text-xs"></textarea>
                                </div>
                                <div>
                                    <label for="exp-tags-{idx}" class="block text-xs text-gray-400 mb-1">Tecnologías / Tags (separados por coma)</label>
                                    <input
                                        id="exp-tags-{idx}"
                                        type="text"
                                        value={(exp.tags || []).join(', ')}
                                        on:input={(e) => { exp.tags = e.currentTarget.value.split(',').map(t => t.trim()).filter(Boolean); }}
                                        placeholder="Python, FastAPI, Docker"
                                        class="w-full bg-gray-700 border border-gray-600 rounded p-2 text-white text-xs" />
                                </div>
                            </div>
                        </div>
                    {/each}
                </div>

                <!-- Proyectos -->
                <div class="space-y-3 text-sm">
                    <div class="flex items-center justify-between border-b border-gray-700 pb-2">
                        <h3 class="text-lg font-semibold text-white">5. Proyectos Relevantes</h3>
                        <button type="button" on:click={addProject} class="text-xs bg-gray-700 hover:bg-gray-600 text-white px-3 py-1.5 rounded-md">+ Agregar Proyecto</button>
                    </div>
                    {#each form.projects as proj, idx}
                        <div class="bg-gray-900/40 border border-gray-700 rounded-md p-4 space-y-2">
                            <div class="flex justify-between items-center">
                                <span class="text-xs font-semibold text-gray-400">Proyecto #{idx + 1}</span>
                                <button type="button" on:click={() => removeProject(idx)} class="text-xs text-red-400 hover:underline">Eliminar</button>
                            </div>
                            <div class="grid grid-cols-1 md:grid-cols-2 gap-3">
                                <input type="text" bind:value={proj.name} placeholder="Nombre del proyecto" class="bg-gray-700 border border-gray-600 rounded p-2 text-white" />
                                <input type="text" bind:value={proj.url} placeholder="URL / Repositorio" class="bg-gray-700 border border-gray-600 rounded p-2 text-white" />
                            </div>
                            <textarea rows="2" bind:value={proj.description} placeholder="Descripción del impacto y solución..." class="w-full bg-gray-700 border border-gray-600 rounded p-2 text-white"></textarea>
                            <input
                                type="text"
                                value={(proj.tags || []).join(', ')}
                                on:input={(e) => { proj.tags = e.currentTarget.value.split(',').map(t => t.trim()).filter(Boolean); }}
                                placeholder="Tags separados por coma (ej. React, Node.js, PostgreSQL)"
                                class="w-full bg-gray-700 border border-gray-600 rounded p-2 text-white text-xs" />
                        </div>
                    {/each}
                </div>

                <!-- Educación, Idiomas y Certificaciones -->
                <div class="space-y-4 text-sm">
                    <div class="flex items-center justify-between border-b border-gray-700 pb-2">
                        <h3 class="text-lg font-semibold text-white">6. Educación, Idiomas y Certificaciones</h3>
                        <div class="flex gap-2">
                            <button type="button" on:click={addEducation} class="text-xs bg-gray-700 hover:bg-gray-600 text-white px-2.5 py-1.5 rounded-md">+ Educación</button>
                            <button type="button" on:click={addLanguage} class="text-xs bg-gray-700 hover:bg-gray-600 text-white px-2.5 py-1.5 rounded-md">+ Idioma</button>
                        </div>
                    </div>

                    {#each form.education as edu, idx}
                        <div class="grid grid-cols-1 md:grid-cols-7 gap-2 items-center">
                            <input type="text" bind:value={edu.degree} placeholder="Título / Carrera" class="md:col-span-3 bg-gray-700 border border-gray-600 rounded p-2 text-white" />
                            <input type="text" bind:value={edu.institution} placeholder="Institución" class="md:col-span-2 bg-gray-700 border border-gray-600 rounded p-2 text-white" />
                            <input type="text" bind:value={edu.period} placeholder="Periodo" class="bg-gray-700 border border-gray-600 rounded p-2 text-white" />
                            <button type="button" on:click={() => removeEducation(idx)} class="text-xs text-red-400 hover:underline">Quitar</button>
                        </div>
                    {/each}

                    {#each form.languages as lang, idx}
                        <div class="grid grid-cols-1 md:grid-cols-5 gap-2 items-center">
                            <input type="text" bind:value={lang.idioma} placeholder="Idioma" class="md:col-span-2 bg-gray-700 border border-gray-600 rounded p-2 text-white" />
                            <select bind:value={lang.nivel} class="md:col-span-2 bg-gray-700 border border-gray-600 rounded p-2 text-white">
                                <option value="Básico">Básico</option>
                                <option value="Intermedio">Intermedio</option>
                                <option value="Conversacional">Conversacional</option>
                                <option value="Avanzado">Avanzado</option>
                                <option value="Fluido">Fluido</option>
                                <option value="Nativo">Nativo</option>
                            </select>
                            <button type="button" on:click={() => removeLanguage(idx)} class="text-xs text-red-400 hover:underline">Quitar</button>
                        </div>
                    {/each}

                    <div class="space-y-2">
                        <div class="flex gap-2">
                            <input
                                type="text"
                                bind:value={newCertInput}
                                on:keydown={(e) => { if (e.key === 'Enter') { e.preventDefault(); addCertification(); } }}
                                placeholder="Agregar certificación o curso..."
                                class="flex-1 bg-gray-700 border border-gray-600 rounded p-2 text-white" />
                            <button type="button" on:click={addCertification} class="bg-gray-700 hover:bg-gray-600 text-white px-3 rounded">Agregar</button>
                        </div>
                        <div class="flex flex-wrap gap-2">
                            {#each form.certifications as cert, idx}
                                <span class="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-gray-700 text-gray-200 text-xs">
                                    {cert}
                                    <button type="button" on:click={() => removeCertification(idx)}><X class="w-3 h-3" /></button>
                                </span>
                            {/each}
                        </div>
                    </div>
                </div>

                <div class="pt-4 border-t border-gray-700 flex justify-end">
                    <button
                        type="button"
                        disabled={isSaving}
                        on:click={saveProfile}
                        class="flex items-center gap-2 bg-blue-600 hover:bg-blue-700 disabled:bg-gray-600 text-white font-semibold px-6 py-2.5 rounded-md transition-colors">
                        <Save class="w-4 h-4" />
                        {isSaving ? 'Guardando...' : 'Guardar Perfil'}
                    </button>
                </div>
            </section>
        </div>
    {/if}
</div>
