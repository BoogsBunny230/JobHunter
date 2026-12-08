<script>
    // @ts-check
    import { createEventDispatcher, onMount, onDestroy } from 'svelte';
    import { fade } from 'svelte/transition';
    import { X, ExternalLink, ThumbsUp, XCircle, RotateCcw, FileText, Download, Eye, Sparkles } from 'lucide-svelte';
    import { API_BASE_URL } from '$lib/config.js';

    export let vacancyId = 0;
    /** @type {number | null} */
    export let profileId = null;

    const dispatch = createEventDispatcher();

    /** @type {import('$lib/types').VacancyDetail | null} */
    let details = null;
    /** @type {import('$lib/types').CVProfile[]} */
    let profiles = [];
    /** @type {number | null} */
    let selectedCvProfileId = profileId;

    let activeTab = /** @type {'details' | 'cv'} */ ('details');
    let templateStyle = 'ats_classic';
    let customSummary = '';
    let extraKeywordsText = '';
    let previewHtml = '';
    let isPreviewLoading = false;
    let isGeneratingPdf = false;
    let cvError = '';

    let isLoading = true;
    let error = '';

    /** @param {number | null | undefined} unixTimestamp */
    function formatDate(unixTimestamp) {
        if (!unixTimestamp) return 'No especificado';
        return new Date(unixTimestamp * 1000).toLocaleString('es-MX', {
            year: 'numeric', month: 'long', day: 'numeric', hour: '2-digit', minute: '2-digit'
        });
    }

    /** @param {number | null | undefined} value @param {string | null | undefined} currency */
    function formatCurrency(value, currency = 'MXN') {
        if (value === null || value === undefined) return null;
        return new Intl.NumberFormat('es-MX', { style: 'currency', currency: currency || 'MXN' }).format(value);
    }

    /** @param {import('$lib/types').VacancyDetail} item */
    function formatSalary(item) {
        const min = formatCurrency(item.salario_min, item.salario_moneda);
        const max = formatCurrency(item.salario_max, item.salario_moneda);
        if (!min && !max) return 'No especificado';
        const range = min && max && min !== max ? `${min} - ${max}` : (min || max);
        return item.salario_periodicidad_nombre ? `${range} (${item.salario_periodicidad_nombre})` : range;
    }

    /** @param {import('$lib/types').VacancyDetail} item */
    function formatExperience(item) {
        if (item.anios_exp_min == null && item.anios_exp_max == null) return 'No especificado';
        if (item.anios_exp_min != null && item.anios_exp_max != null) {
            return `${item.anios_exp_min} a ${item.anios_exp_max} años`;
        }
        if (item.anios_exp_min != null) return `${item.anios_exp_min}+ años`;
        return `Hasta ${item.anios_exp_max} años`;
    }

    async function fetchDetails() {
        if (!vacancyId) return;
        isLoading = true;
        error = '';
        try {
            const q = selectedCvProfileId ? `?profile_id=${selectedCvProfileId}` : '';
            const [detailRes, profRes] = await Promise.all([
                fetch(`${API_BASE_URL}/vacancies/${vacancyId}${q}`),
                fetch(`${API_BASE_URL}/profiles`),
            ]);
            if (!detailRes.ok) throw new Error(`Error ${detailRes.status}: ${await detailRes.text()}`);
            details = await detailRes.json();
            if (profRes.ok) {
                profiles = await profRes.json();
                if (!selectedCvProfileId) {
                    selectedCvProfileId = details?.active_profile_id ?? profiles.find(p => p.is_default)?.id_profile ?? profiles[0]?.id_profile ?? null;
                }
            }
        } catch (e) {
            console.error(e);
            error = e instanceof Error ? e.message : 'Ocurrió un error desconocido.';
        } finally {
            isLoading = false;
        }
    }

    function parseExtraKeywords() {
        return extraKeywordsText.split(',').map(k => k.trim()).filter(Boolean);
    }

    async function loadPreview(preserveSummary = false) {
        if (!selectedCvProfileId) return;
        cvError = '';
        isPreviewLoading = true;
        try {
            const res = await fetch(`${API_BASE_URL}/vacancies/${vacancyId}/cv/preview`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    profile_id: selectedCvProfileId,
                    template_style: templateStyle,
                    custom_summary: preserveSummary ? customSummary : null,
                    extra_keywords: parseExtraKeywords(),
                }),
            });
            if (!res.ok) {
                const body = await res.json().catch(() => ({}));
                throw new Error(body.detail || `Error HTTP ${res.status}`);
            }
            const data = await res.json();
            previewHtml = data.html;
            if (!preserveSummary || !customSummary.trim()) {
                customSummary = data.tailored_summary || '';
            }
        } catch (e) {
            cvError = e instanceof Error ? e.message : 'No se pudo generar la vista previa.';
        } finally {
            isPreviewLoading = false;
        }
    }

    async function generateAndDownloadPdf() {
        if (!selectedCvProfileId) return;
        cvError = '';
        isGeneratingPdf = true;
        try {
            const res = await fetch(`${API_BASE_URL}/vacancies/${vacancyId}/cv/generate`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    profile_id: selectedCvProfileId,
                    template_style: templateStyle,
                    custom_summary: customSummary.trim() || null,
                    extra_keywords: parseExtraKeywords(),
                }),
            });
            if (!res.ok) {
                const body = await res.json().catch(() => ({}));
                throw new Error(body.detail || `Error HTTP ${res.status}`);
            }
            const created = await res.json();
            if (details) {
                details.generated_cvs = [created, ...(details.generated_cvs || [])];
            }
            dispatch('datachanged');
            window.open(`${API_BASE_URL}/cvs/${created.id_cv}/download`, '_blank');
        } catch (e) {
            cvError = e instanceof Error ? e.message : 'Error generando el archivo PDF.';
        } finally {
            isGeneratingPdf = false;
        }
    }

    function openCvTab() {
        activeTab = 'cv';
        if (!previewHtml && selectedCvProfileId) {
            loadPreview(false);
        }
    }

    onMount(() => {
        fetchDetails();
        window.addEventListener('keydown', handleKeydown);
    });

    onDestroy(() => {
        window.removeEventListener('keydown', handleKeydown);
    });

    /** @param {KeyboardEvent} event */
    function handleKeydown(event) {
        if (event.key === 'Escape') {
            close();
        }
    }

    function close() {
        dispatch('close');
    }

    /** @param {'activa' | 'postulado'} newStatus */
    async function updateStatus(newStatus) {
        try {
            const res = await fetch(`${API_BASE_URL}/vacancies/${vacancyId}/status`, {
                method: 'PATCH',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ status: newStatus })
            });
            if (!res.ok) throw new Error(`Error ${res.status}: ${await res.text()}`);
            dispatch('datachanged');
            close();
        } catch (err) {
            console.error(err);
            alert('Error al actualizar el estado de la vacante.');
        }
    }

    async function blockCompany() {
        if (!details?.empresa) return;
        if (!confirm(`¿Seguro que quieres bloquear todas las vacantes de "${details.empresa}"? Esta acción no se puede deshacer.`)) {
            return;
        }
        try {
            const res = await fetch(`${API_BASE_URL}/empresas/bloquear`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ nombre: details.empresa })
            });
            if (!res.ok) throw new Error(`Error ${res.status}: ${await res.text()}`);
            dispatch('datachanged');
            close();
        } catch (err) {
            console.error(err);
            alert('Error al bloquear la empresa.');
        }
    }
</script>

<!-- svelte-ignore a11y_no_noninteractive_element_interactions -->
<div transition:fade={{ duration: 150 }}
     class="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-2"
     role="dialog"
     aria-modal="true"
     tabindex="-1"
     on:click={close}
     on:keydown={handleKeydown}>

    <!-- svelte-ignore a11y-no-static-element-interactions a11y_click_events_have_key_events -->
    <div class="relative w-full max-w-5xl max-h-[92vh] bg-gray-800 rounded-lg shadow-xl flex flex-col"
         role="document"
         aria-labelledby="modal-title"
         on:click|stopPropagation>

        <header class="flex items-start justify-between p-4 border-b border-gray-700 sticky top-0 bg-gray-800 rounded-t-lg">
            {#if isLoading}
                <div class="h-8 w-3/4 bg-gray-700 rounded animate-pulse"></div>
            {:else if details}
                <div class="flex-1">
                    <div class="flex flex-wrap items-center gap-3">
                        <h2 id="modal-title" class="text-xl font-bold text-white">{details.puesto}</h2>
                        {#if details.match}
                            <span class="px-2.5 py-0.5 text-xs font-bold rounded-full {details.match.score >= 75 ? 'bg-emerald-500/20 text-emerald-300' : details.match.score >= 50 ? 'bg-blue-500/20 text-blue-300' : 'bg-amber-500/20 text-amber-300'}">
                                Match {details.match.score}%
                            </span>
                        {/if}
                    </div>
                    {#if details.job_url}
                    <a href={details.job_url} target="_blank" rel="noopener noreferrer" class="text-sm text-blue-400 hover:underline inline-flex items-center gap-1 mt-1">
                        {details.empresa || 'Empresa no especificada'} <ExternalLink class="w-3 h-3"/>
                    </a>
                    {:else}
                    <p class="text-sm text-gray-400 mt-1">{details.empresa || 'Empresa no especificada'}</p>
                    {/if}
                </div>
            {/if}
            <button on:click={close} aria-label="Cerrar modal" class="p-1 rounded-full text-gray-400 hover:bg-gray-700">
                <X class="w-6 h-6"/>
            </button>
        </header>

        <!-- Pestañas -->
        {#if !isLoading && details}
            <div class="flex border-b border-gray-700 bg-gray-800/90 px-4 gap-2 text-sm">
                <button
                    type="button"
                    on:click={() => { activeTab = 'details'; }}
                    class="px-4 py-2.5 font-medium border-b-2 transition-colors {activeTab === 'details' ? 'border-blue-500 text-white' : 'border-transparent text-gray-400 hover:text-white'}">
                    Detalles de la Vacante
                </button>
                <button
                    type="button"
                    on:click={openCvTab}
                    class="px-4 py-2.5 font-medium border-b-2 transition-colors inline-flex items-center gap-2 {activeTab === 'cv' ? 'border-blue-500 text-white' : 'border-transparent text-gray-400 hover:text-white'}">
                    <FileText class="w-4 h-4 text-blue-400" />
                    Generar CV Específico (PDF)
                    {#if details.generated_cvs && details.generated_cvs.length > 0}
                        <span class="px-1.5 py-0.5 text-[11px] rounded-full bg-emerald-600/30 text-emerald-300">{details.generated_cvs.length}</span>
                    {/if}
                </button>
            </div>
        {/if}

        <main class="flex-1 p-6 overflow-y-auto space-y-6">
            {#if isLoading}
                <p class="text-center text-gray-400">Cargando detalles...</p>
            {:else if error}
                <p class="text-center text-red-400">Error al cargar: {error}</p>
            {:else if details && activeTab === 'details'}
                <!-- RESUMEN DE MATCH -->
                {#if details.match}
                    <div class="bg-gray-900/60 border border-gray-700 rounded-lg p-4 space-y-3">
                        <div class="flex flex-wrap items-center justify-between gap-2">
                            <div class="flex items-center gap-2 font-semibold text-white">
                                <Sparkles class="w-4 h-4 text-blue-400" /> Compatibilidad con tu Perfil: <span class="text-blue-300">{details.match.score}%</span>
                            </div>
                            <div class="text-xs text-gray-400 flex flex-wrap gap-3">
                                <span>Skills: <strong class="text-white">{details.match.breakdown.skills}%</strong></span>
                                <span>Experiencia: <strong class="text-white">{details.match.breakdown.experience}%</strong></span>
                                <span>Modalidad: <strong class="text-white">{details.match.breakdown.modality}%</strong></span>
                                <span>Salario: <strong class="text-white">{details.match.breakdown.salary}%</strong></span>
                            </div>
                        </div>
                        <div class="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
                            <div>
                                <span class="text-emerald-400 font-medium">Coincidencias ({details.match.matched_skills.length}):</span>
                                <div class="flex flex-wrap gap-1.5 mt-1">
                                    {#if details.match.matched_skills.length === 0}
                                        <span class="text-gray-500">Sin coincidencias directas</span>
                                    {:else}
                                        {#each details.match.matched_skills as ms}
                                            <span class="px-2 py-0.5 rounded-full bg-emerald-900/50 border border-emerald-700/60 text-emerald-200">{ms}</span>
                                        {/each}
                                    {/if}
                                </div>
                            </div>
                            <div>
                                <span class="text-amber-300 font-medium">Faltantes en tu perfil ({details.match.missing_skills.length}):</span>
                                <div class="flex flex-wrap gap-1.5 mt-1">
                                    {#if details.match.missing_skills.length === 0}
                                        <span class="text-gray-500">Cubres todas las habilidades detectadas</span>
                                    {:else}
                                        {#each details.match.missing_skills as miss}
                                            <span class="px-2 py-0.5 rounded-full bg-amber-900/40 border border-amber-700/50 text-amber-200">{miss}</span>
                                        {/each}
                                    {/if}
                                </div>
                            </div>
                        </div>
                    </div>
                {/if}

                <!-- DETALLES PRINCIPALES -->
                <dl class="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-x-4 gap-y-6 text-sm">
                    {#each [
                        {label: 'Salario', value: formatSalary(details)},
                        {label: 'Años Experiencia', value: formatExperience(details)},
                        {label: 'Modalidad', value: details.modalidad_trabajo_nombre},
                        {label: 'Tipo de Contrato', value: details.tipo_contrato_nombre},
                        {label: 'Nivel Experiencia', value: details.nivel_experiencia_nombre},
                        {label: 'Nivel Educación', value: details.nivel_educacion_nombre},
                        {label: 'Ubicación', value: `${details.ciudad || ''}, ${details.estado_nombre || ''}`.replace(/^,|,$/g, '').trim() || 'No especificada'},
                        {label: 'País', value: details.pais},
                        {label: 'Job ID (Portal)', value: details.job_id},
                        {label: 'Estado', value: details.estado_vacante},
                    ] as item}
                        <div>
                            <dt class="text-gray-400">{item.label}</dt>
                            <dd class="font-semibold text-white capitalize">{item.value || 'No especificado'}</dd>
                        </div>
                    {/each}
                </dl>
                <hr class="border-gray-700"/>

                <!-- HABILIDADES TÉCNICAS -->
                {#if details.habilidades && Object.keys(details.habilidades).length > 0}
                <div>
                    <h3 class="font-semibold text-white mb-3">Habilidades Requeridas</h3>
                    <div class="space-y-3">
                        {#each Object.entries(details.habilidades) as [categoria, skills]}
                        <div>
                            <p class="text-sm text-gray-400 font-medium mb-2 capitalize">{categoria.replace(/_/g, ' ')}</p>
                            <div class="flex flex-wrap gap-2">
                                {#each skills as skill}
                                    <span class="px-3 py-1 text-xs font-medium rounded-full bg-gray-700 text-gray-300">{skill}</span>
                                {/each}
                            </div>
                        </div>
                        {/each}
                    </div>
                </div>
                <hr class="border-gray-700"/>
                {/if}

                <!-- HABILIDADES BLANDAS Y PRESTACIONES -->
                {#if (details.habilidades_blandas && details.habilidades_blandas.length > 0) || (details.prestaciones_beneficios && details.prestaciones_beneficios.length > 0)}
                <div class="grid grid-cols-1 md:grid-cols-2 gap-6">
                    {#if details.habilidades_blandas && details.habilidades_blandas.length > 0}
                    <div>
                        <h3 class="font-semibold text-white mb-2">Habilidades Blandas</h3>
                        <div class="flex flex-wrap gap-2">
                            {#each details.habilidades_blandas as soft}
                                <span class="px-3 py-1 text-xs font-medium rounded-full bg-indigo-950/60 border border-indigo-700/50 text-indigo-200">{soft}</span>
                            {/each}
                        </div>
                    </div>
                    {/if}
                    {#if details.prestaciones_beneficios && details.prestaciones_beneficios.length > 0}
                    <div>
                        <h3 class="font-semibold text-white mb-2">Prestaciones y Beneficios</h3>
                        <div class="flex flex-wrap gap-2">
                            {#each details.prestaciones_beneficios as benefit}
                                <span class="px-3 py-1 text-xs font-medium rounded-full bg-emerald-950/60 border border-emerald-700/50 text-emerald-200">{benefit}</span>
                            {/each}
                        </div>
                    </div>
                    {/if}
                </div>
                <hr class="border-gray-700"/>
                {/if}

                <!-- EDUCACIÓN E IDIOMAS -->
                {#if (details.areas_educacion && details.areas_educacion.length > 0) || (details.idiomas && details.idiomas.length > 0)}
                <div class="grid grid-cols-1 md:grid-cols-2 gap-6">
                    {#if details.areas_educacion && details.areas_educacion.length > 0}
                    <div>
                        <h3 class="font-semibold text-white mb-2">Áreas de Educación</h3>
                        <ul class="list-disc list-inside text-sm text-gray-300 space-y-1">
                            {#each details.areas_educacion as area}
                                <li>{area}</li>
                            {/each}
                        </ul>
                    </div>
                    {/if}
                    {#if details.idiomas && details.idiomas.length > 0}
                    <div>
                        <h3 class="font-semibold text-white mb-2">Idiomas Requeridos</h3>
                        <ul class="text-sm text-gray-300 space-y-1">
                            {#each details.idiomas as lang}
                                <li><strong>{lang.idioma}:</strong> {lang.nivel || 'No especificado'}</li>
                            {/each}
                        </ul>
                    </div>
                    {/if}
                </div>
                <hr class="border-gray-700"/>
                {/if}

                <!-- DESCRIPCIÓN -->
                <div>
                    <h3 class="font-semibold text-white mb-2">Descripción Completa</h3>
                    <pre class="text-gray-300 whitespace-pre-wrap font-sans text-sm bg-gray-900/50 p-4 rounded-md">{details.descripcion_cruda}</pre>
                </div>
                <hr class="border-gray-700"/>

                <!-- METADATA -->
                <div>
                    <h3 class="font-semibold text-white mb-2">Metadata</h3>
                    <dl class="text-xs text-gray-500 grid grid-cols-2 gap-2">
                        <div>
                            <dt>Fecha de Publicación:</dt>
                            <dd class="font-mono">{formatDate(details.fecha_publicacion)}</dd>
                        </div>
                        <div>
                            <dt>Fecha de Scraping:</dt>
                            <dd class="font-mono">{formatDate(details.fecha_scraping)}</dd>
                        </div>
                    </dl>
                </div>
            {:else if details && activeTab === 'cv'}
                {#if profiles.length === 0}
                    <div class="bg-gray-900/60 border border-gray-700 rounded-lg p-6 text-center space-y-3">
                        <p class="text-gray-300">Para generar un CV adaptado a esta vacante primero debes crear tu perfil maestro.</p>
                        <a href="/profiles" class="inline-block bg-blue-600 hover:bg-blue-700 text-white text-sm font-semibold px-4 py-2 rounded-md">
                            Ir a Mi Perfil / CVs
                        </a>
                    </div>
                {:else}
                    <div class="grid grid-cols-1 lg:grid-cols-12 gap-5">
                        <!-- Controles del CV -->
                        <div class="lg:col-span-5 space-y-4 text-sm">
                            <div>
                                <label for="cv-profile-select" class="block text-gray-300 mb-1 font-medium">Perfil base</label>
                                <select id="cv-profile-select" bind:value={selectedCvProfileId} on:change={() => loadPreview(false)} class="w-full bg-gray-700 border border-gray-600 rounded-md p-2 text-white">
                                    {#each profiles as prof}
                                        <option value={prof.id_profile}>{prof.name} ({prof.full_name})</option>
                                    {/each}
                                </select>
                            </div>
                            <div>
                                <label for="cv-template-select" class="block text-gray-300 mb-1 font-medium">Plantilla ATS</label>
                                <select id="cv-template-select" bind:value={templateStyle} on:change={() => loadPreview(true)} class="w-full bg-gray-700 border border-gray-600 rounded-md p-2 text-white">
                                    <option value="ats_classic">Clásico ATS (1 columna sobria)</option>
                                    <option value="modern_clean">Moderno Limpio (con acentos)</option>
                                </select>
                            </div>
                            <div>
                                <label for="cv-summary-edit" class="block text-gray-300 mb-1 font-medium">Resumen adaptado (editable)</label>
                                <textarea id="cv-summary-edit" rows="4" bind:value={customSummary} class="w-full bg-gray-700 border border-gray-600 rounded-md p-2 text-white text-xs"></textarea>
                            </div>
                            <div>
                                <label for="cv-extra-kw" class="block text-gray-300 mb-1 font-medium">Palabras clave adicionales (separadas por coma)</label>
                                <input id="cv-extra-kw" type="text" bind:value={extraKeywordsText} placeholder="Ej. Microservicios, REST APIs, Scrum" class="w-full bg-gray-700 border border-gray-600 rounded-md p-2 text-white text-xs" />
                            </div>

                            {#if cvError}
                                <p class="text-xs text-red-400 bg-red-950/40 border border-red-800/50 rounded p-2">{cvError}</p>
                            {/if}

                            <div class="flex flex-col gap-2">
                                <button
                                    type="button"
                                    disabled={isPreviewLoading}
                                    on:click={() => loadPreview(true)}
                                    class="flex items-center justify-center gap-2 bg-gray-700 hover:bg-gray-600 text-white font-medium py-2 px-4 rounded-md">
                                    <Eye class="w-4 h-4" />
                                    {isPreviewLoading ? 'Actualizando...' : 'Actualizar Vista Previa'}
                                </button>
                                <button
                                    type="button"
                                    disabled={isGeneratingPdf}
                                    on:click={generateAndDownloadPdf}
                                    class="flex items-center justify-center gap-2 bg-emerald-600 hover:bg-emerald-700 disabled:bg-gray-600 text-white font-semibold py-2.5 px-4 rounded-md">
                                    <Download class="w-4 h-4" />
                                    {isGeneratingPdf ? 'Generando PDF...' : 'Generar y Descargar PDF'}
                                </button>
                            </div>

                            {#if details.generated_cvs && details.generated_cvs.length > 0}
                                <div class="pt-3 border-t border-gray-700 space-y-2">
                                    <h4 class="text-xs font-semibold uppercase tracking-wider text-gray-400">Historial de CVs generados</h4>
                                    <div class="space-y-1.5 max-h-40 overflow-y-auto pr-1 custom-scrollbar">
                                        {#each details.generated_cvs as gcv}
                                            <div class="flex items-center justify-between gap-2 bg-gray-900/50 border border-gray-700 rounded p-2 text-xs">
                                                <div class="min-w-0">
                                                    <div class="text-gray-200 truncate">{gcv.file_name}</div>
                                                    <div class="text-gray-500">{formatDate(gcv.created_at)} · {gcv.template_style}</div>
                                                </div>
                                                <a
                                                    href={`${API_BASE_URL}/cvs/${gcv.id_cv}/download`}
                                                    target="_blank"
                                                    rel="noopener noreferrer"
                                                    class="shrink-0 px-2.5 py-1 rounded bg-blue-600 hover:bg-blue-700 text-white inline-flex items-center gap-1">
                                                    <Download class="w-3.5 h-3.5" /> PDF
                                                </a>
                                            </div>
                                        {/each}
                                    </div>
                                </div>
                            {/if}
                        </div>

                        <!-- Vista previa HTML -->
                        <div class="lg:col-span-7 bg-white rounded-md overflow-hidden border border-gray-600 min-h-[520px] flex flex-col">
                            {#if previewHtml}
                                <iframe title="Vista previa del CV" srcdoc={previewHtml} class="w-full flex-1 min-h-[520px] border-0"></iframe>
                            {:else}
                                <div class="flex-1 flex items-center justify-center text-gray-500 text-sm p-6">
                                    {isPreviewLoading ? 'Generando vista previa...' : 'Haz clic en "Actualizar Vista Previa" para visualizar tu CV adaptado.'}
                                </div>
                            {/if}
                        </div>
                    </div>
                {/if}
            {/if}
        </main>

        {#if !isLoading && details}
        <footer class="flex items-center justify-end p-4 border-t border-gray-700 space-x-3 sticky bottom-0 bg-gray-800 rounded-b-lg">
            {#if details.empresa}
            <button on:click={blockCompany} class="flex items-center gap-2 px-4 py-2 text-sm font-medium text-red-400 bg-gray-700 hover:bg-red-900/50 rounded-md">
                <XCircle class="w-4 h-4" /> Bloquear Empresa
            </button>
            {/if}
            {#if details.estado_vacante !== 'postulado'}
            <button on:click={() => updateStatus('postulado')} class="flex items-center gap-2 px-4 py-2 text-sm font-medium text-white bg-blue-600 hover:bg-blue-700 rounded-md">
                <ThumbsUp class="w-4 h-4" /> Marcar como Postulado
            </button>
            {:else}
            <button on:click={() => updateStatus('activa')} class="flex items-center gap-2 px-4 py-2 text-sm font-medium text-white bg-amber-600 hover:bg-amber-700 rounded-md">
                <RotateCcw class="w-4 h-4" /> Volver a Activa
            </button>
            {/if}
        </footer>
        {/if}
    </div>
</div>
