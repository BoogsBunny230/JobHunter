<script>
    // @ts-check
    import { createEventDispatcher } from 'svelte';
    import { API_BASE_URL } from '$lib/config.js';
    import { Download } from 'lucide-svelte';

    /** @typedef {import('$lib/types').Vacancy} Vacancy */

    /** @type {Vacancy[]} */
    export let vacancies = [];
    /** @type {Set<string>} */
    export let postulatedCompanies = new Set();

    const dispatch = createEventDispatcher();

    /** @param {number | null | undefined} value @param {string | null | undefined} currency */
    function formatCurrency(value, currency = 'MXN') {
        if (value === null || value === undefined) return 'N/A';
        return new Intl.NumberFormat('es-MX', { style: 'currency', currency: currency || 'MXN' }).format(value);
    }

    /** @param {number | null | undefined} unixTimestamp */
    function formatDate(unixTimestamp) {
        if (!unixTimestamp) return 'N/A';
        return new Date(unixTimestamp * 1000).toLocaleDateString('es-MX', { year: 'numeric', month: 'short', day: 'numeric' });
    }

    /** @param {number | null | undefined} score */
    function matchBadgeClass(score) {
        if (score === null || score === undefined) return 'bg-gray-700 text-gray-400';
        if (score >= 75) return 'bg-emerald-500/20 text-emerald-300 border border-emerald-600/40';
        if (score >= 50) return 'bg-blue-500/20 text-blue-300 border border-blue-600/40';
        return 'bg-amber-500/20 text-amber-300 border border-amber-600/40';
    }

    /**
     * @param {Vacancy} vacancy
     * @param {string} skill
     */
    function isSkillMatched(vacancy, skill) {
        const matched = vacancy.matched_skills || [];
        return matched.some(m => m.toLowerCase() === skill.trim().toLowerCase());
    }

    /**
     * @param {MouseEvent} event
     * @param {number} vacancyId
     */
    function handleRightClick(event, vacancyId) {
        event.preventDefault();
        dispatch('contextmenu', {
            x: event.clientX,
            y: event.clientY,
            vacancyId: vacancyId
        });
    }
</script>

<div class="bg-gray-800 border border-gray-700 rounded-lg overflow-x-auto">
    <table class="w-full text-sm text-left text-gray-300">
        <thead class="text-xs text-gray-400 uppercase bg-gray-700/50">
            <tr>
                <th class="px-4 py-3 text-center">Match</th>
                <th class="px-5 py-3">Puesto</th>
                <th class="px-5 py-3">Empresa</th>
                <th class="px-4 py-3">Ubicación</th>
                <th class="px-4 py-3">Modalidad</th>
                <th class="px-4 py-3">Salario</th>
                <th class="px-3 py-3 text-center">Exp.</th>
                <th class="px-4 py-3">Publicado</th>
                <th class="px-3 py-3 text-center">CV</th>
            </tr>
        </thead>
        <tbody>
            {#if vacancies.length === 0}
                <tr>
                    <td colspan="9" class="text-center py-10 text-gray-500">No se encontraron vacantes con los filtros actuales.</td>
                </tr>
            {/if}
            {#each vacancies as vacancy, i (vacancy.id_vacante)}
            {@const isEven = i % 2 === 0}

            <!-- Fila Principal de Datos -->
            <tr
                class="cursor-pointer transition-colors duration-150 {isEven ? 'bg-gray-800' : 'bg-gray-900/40'} hover:bg-gray-700/50"
                on:click={() => dispatch('rowclick', vacancy.id_vacante)}
                on:contextmenu={(e) => handleRightClick(e, vacancy.id_vacante)}
            >
                <td class="px-4 py-4 text-center align-top">
                    {#if vacancy.match_score !== null && vacancy.match_score !== undefined}
                        <span class="inline-block px-2.5 py-1 text-xs font-bold rounded-full {matchBadgeClass(vacancy.match_score)}">
                            {vacancy.match_score}%
                        </span>
                    {:else}
                        <span class="text-xs text-gray-500">—</span>
                    {/if}
                </td>
                <td class="px-5 py-4 font-medium text-white align-top">
                    {vacancy.puesto}
                    <span class="block text-xs text-gray-500">{vacancy.sitio_web}</span>
                </td>
                <td class="px-5 py-4 align-top">
                    <span class:text-cyan-400={vacancy.empresa && postulatedCompanies.has(vacancy.empresa)}
                          class:font-semibold={vacancy.empresa && postulatedCompanies.has(vacancy.empresa)}>
                        {vacancy.empresa || 'No especificado'}
                    </span>
                </td>
                <td class="px-4 py-4 align-top">{vacancy.ciudad || 'N/A'}, {vacancy.estado || 'N/A'}</td>
                <td class="px-4 py-4 align-top">
                    <span class="px-2 py-1 text-xs font-medium rounded-full bg-blue-900 text-blue-300">
                        {vacancy.modalidad_trabajo || 'N/A'}
                    </span>
                </td>
                <td class="px-4 py-4 align-top">
                    {formatCurrency(vacancy.salario_min, vacancy.salario_moneda)} - {formatCurrency(vacancy.salario_max, vacancy.salario_moneda)}
                    <span class="text-gray-400 block text-xs">{vacancy.salario_periodicidad || ''}</span>
                </td>
                <td class="px-3 py-4 text-center align-top">{vacancy.anios_exp_min ?? '?'} - {vacancy.anios_exp_max ?? '?'}</td>
                <td class="px-4 py-4 align-top">{formatDate(vacancy.fecha_publicacion)}</td>
                <td class="px-3 py-4 text-center align-top">
                    {#if vacancy.latest_cv}
                        <a
                            href={`${API_BASE_URL}/cvs/${vacancy.latest_cv.id_cv}/download`}
                            target="_blank"
                            rel="noopener noreferrer"
                            on:click|stopPropagation
                            title="Descargar último CV PDF generado"
                            class="inline-flex items-center gap-1 px-2 py-1 text-xs rounded bg-emerald-600/20 text-emerald-300 border border-emerald-600/40 hover:bg-emerald-600/30">
                            <Download class="w-3.5 h-3.5" /> PDF
                        </a>
                    {:else}
                        <span class="text-xs text-gray-600">—</span>
                    {/if}
                </td>
            </tr>

            <!-- Fila Secundaria para Habilidades (si existen) -->
            {#if vacancy.habilidades}
            <tr
                class="cursor-pointer transition-colors duration-150 border-b border-gray-700 {isEven ? 'bg-gray-800' : 'bg-gray-900/40'} hover:bg-gray-700/50"
                on:click={() => dispatch('rowclick', vacancy.id_vacante)}
                on:contextmenu={(e) => handleRightClick(e, vacancy.id_vacante)}
            >
                <td colspan="9" class="px-6 pb-4 pt-2 border-t border-gray-700/50">
                    <div class="flex flex-wrap gap-2">
                        {#each vacancy.habilidades.split(',') as skill}
                            {@const matched = isSkillMatched(vacancy, skill)}
                            <span class="px-2 py-1 text-xs font-medium rounded-full {matched ? 'bg-emerald-900/60 text-emerald-200 border border-emerald-700/60' : 'bg-gray-700 text-gray-300'}">
                                {skill}
                            </span>
                        {/each}
                    </div>
                </td>
            </tr>
            {:else}
            <tr class="h-0"><td colspan="9" class="p-0 border-b border-gray-700"></td></tr>
            {/if}
            {/each}
        </tbody>
    </table>
</div>
