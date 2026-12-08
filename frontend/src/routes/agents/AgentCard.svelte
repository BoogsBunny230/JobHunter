<script>
    // @ts-check
    import { API_BASE_URL } from '$lib/config.js';
    import { Settings, Terminal } from 'lucide-svelte';

    /** @type {import('$lib/types').Agent} */
    export let agent;
    /** @type {string[]} */
    export let availableStates = [];

    let actionError = '';
    let isSubmitting = false;

    let keywords = agent.default_config?.keywords ?? '';
    let daysAgo = agent.default_config?.days_ago ?? 3;
    let maxPages = agent.default_config?.max_pages ?? 5;
    /** @type {string[]} */
    let selectedStates = [...(agent.default_config?.states || [])];
    let stateFilter = '';

    $: filteredStates = availableStates.filter(s =>
        !stateFilter.trim() || s.toLowerCase().includes(stateFilter.toLowerCase())
    );

    /** @param {boolean} headless */
    async function startAgent(headless = false) {
        actionError = '';
        isSubmitting = true;
        try {
            const res = await fetch(`${API_BASE_URL}/agents/${agent.name}/start`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    headless,
                    keywords: keywords.trim(),
                    states: selectedStates,
                    days_ago: Number(daysAgo) || 3,
                    max_pages: Number(maxPages) >= 0 ? Number(maxPages) : 5,
                })
            });
            if (!res.ok) {
                const body = await res.json().catch(() => ({}));
                throw new Error(body.detail || body.message || `Error HTTP ${res.status}`);
            }
        } catch (error) {
            console.error("Error starting agent:", error);
            actionError = error instanceof Error ? error.message : `No se pudo iniciar ${agent.display_name}`;
        } finally {
            isSubmitting = false;
        }
    }

    async function stopAgent() {
        actionError = '';
        isSubmitting = true;
        try {
            const res = await fetch(`${API_BASE_URL}/agents/${agent.name}/stop`, {
                method: 'POST'
            });
            if (!res.ok) {
                const body = await res.json().catch(() => ({}));
                throw new Error(body.detail || body.message || `Error HTTP ${res.status}`);
            }
        } catch (error) {
            console.error("Error stopping agent:", error);
            actionError = error instanceof Error ? error.message : `No se pudo detener ${agent.display_name}`;
        } finally {
            isSubmitting = false;
        }
    }

    /** @param {string} state */
    function toggleState(state) {
        if (selectedStates.includes(state)) {
            selectedStates = selectedStates.filter(s => s !== state);
        } else {
            selectedStates = [...selectedStates, state];
        }
    }

    $: statusBadgeClass = {
        running: 'bg-green-500/20 text-green-400',
        stopped: 'bg-gray-500/20 text-gray-300',
        error: 'bg-red-500/20 text-red-400'
    }[agent.status] || 'bg-gray-500/20 text-gray-300';

    $: needsCookies = agent.requires_cookies;
    $: cookiesUnavailable = agent.cookie_status === 'No disponibles';
    $: startDisabled = isSubmitting || agent.status === 'running' || (needsCookies && cookiesUnavailable);
    $: stats = agent.stats || { found: 0, saved: 0, skipped: 0, current_state: '', current_page: 0 };
    $: logs = agent.recent_logs || [];
</script>

<div class="bg-gray-800 border border-gray-700/50 rounded-lg p-5 flex flex-col gap-4 transition-all duration-300 hover:border-blue-500/50 hover:shadow-lg hover:shadow-blue-900/20">
    <!-- Header -->
    <div class="flex justify-between items-start">
        <div>
            <h2 class="text-xl font-bold text-white">{agent.display_name}</h2>
            <p class="text-xs text-gray-400 mt-0.5">Cookies: {agent.cookie_status}</p>
        </div>
        <div class:glow={agent.status === 'running'} class="flex items-center gap-2 px-2.5 py-1 text-xs font-semibold uppercase rounded-full {statusBadgeClass}">
            {agent.status}
        </div>
    </div>

    <!-- Métricas en vivo -->
    <div class="grid grid-cols-3 gap-2 text-center bg-gray-900/50 border border-gray-700/60 rounded-md p-2.5 text-xs">
        <div>
            <div class="text-gray-400">Encontradas</div>
            <div class="text-base font-bold text-white">{stats.found}</div>
        </div>
        <div>
            <div class="text-gray-400">Guardadas</div>
            <div class="text-base font-bold text-emerald-400">{stats.saved}</div>
        </div>
        <div>
            <div class="text-gray-400">Existentes</div>
            <div class="text-base font-bold text-gray-300">{stats.skipped}</div>
        </div>
    </div>
    {#if stats.current_state}
        <p class="text-xs text-blue-300 truncate">
            Explorando: <strong>{stats.current_state}</strong>{stats.current_page ? ` (pág. ${stats.current_page})` : ''}
        </p>
    {/if}

    {#if needsCookies && cookiesUnavailable}
        <p class="text-xs text-red-400">Acción bloqueada: Se requieren cookies.</p>
    {/if}
    {#if agent.last_error}
        <p class="text-xs text-red-400 bg-red-950/40 border border-red-800/50 rounded p-2 break-words">
            <strong>Último error:</strong> {agent.last_error}
        </p>
    {/if}
    {#if actionError}
        <p class="text-xs text-amber-300 bg-amber-950/40 border border-amber-800/50 rounded p-2 break-words">
            {actionError}
        </p>
    {/if}

    <!-- Configurador de Búsqueda -->
    <details class="border border-gray-700 rounded-md text-xs">
        <summary class="px-3 py-2 cursor-pointer flex items-center gap-2 text-gray-200 font-medium hover:bg-gray-700/40">
            <Settings class="w-3.5 h-3.5 text-blue-400" /> Configurar Búsqueda
            {#if keywords.trim() || selectedStates.length > 0}
                <span class="ml-auto text-[11px] text-blue-300">Personalizada</span>
            {/if}
        </summary>
        <div class="p-3 border-t border-gray-700 space-y-3 bg-gray-900/30">
            <div>
                <label for="kw-{agent.name}" class="block text-gray-400 mb-1">Puesto / Palabras clave (vacío = default TI)</label>
                <input id="kw-{agent.name}" type="text" bind:value={keywords} placeholder="Ej. Python Backend, React..." class="w-full bg-gray-700 border border-gray-600 rounded p-1.5 text-white" />
            </div>
            <div class="grid grid-cols-2 gap-2">
                <div>
                    <label for="days-{agent.name}" class="block text-gray-400 mb-1">Antigüedad</label>
                    <select id="days-{agent.name}" bind:value={daysAgo} class="w-full bg-gray-700 border border-gray-600 rounded p-1.5 text-white">
                        <option value={1}>Últimas 24h</option>
                        <option value={3}>Últimos 3 días</option>
                        <option value={7}>Últimos 7 días</option>
                        <option value={15}>Últimos 15 días</option>
                        <option value={30}>Último mes</option>
                    </select>
                </div>
                <div>
                    <label for="pages-{agent.name}" class="block text-gray-400 mb-1">Máx. páginas/estado</label>
                    <input id="pages-{agent.name}" type="number" min="0" max="50" bind:value={maxPages} class="w-full bg-gray-700 border border-gray-600 rounded p-1.5 text-white" />
                </div>
            </div>
            <div>
                <div class="flex items-center justify-between mb-1">
                    <span class="text-gray-400">Estados ({selectedStates.length || 'Todos por defecto'})</span>
                    {#if selectedStates.length > 0}
                        <button type="button" on:click={() => { selectedStates = []; }} class="text-blue-400 hover:underline">Limpiar</button>
                    {/if}
                </div>
                <input type="search" bind:value={stateFilter} placeholder="Buscar estado..." class="w-full bg-gray-700 border border-gray-600 rounded p-1 text-white mb-1.5" />
                <div class="max-h-28 overflow-y-auto space-y-1 pr-1 custom-scrollbar">
                    {#each filteredStates as st}
                        <label class="flex items-center gap-1.5 cursor-pointer hover:text-white text-gray-300">
                            <input type="checkbox" checked={selectedStates.includes(st)} on:change={() => toggleState(st)} class="rounded bg-gray-600 border-gray-500 text-blue-600" />
                            <span>{st}</span>
                        </label>
                    {/each}
                </div>
            </div>
        </div>
    </details>

    <!-- Actions -->
    <div class="grid grid-cols-2 gap-2.5 text-sm">
        <button
            class="col-span-2 bg-blue-600 hover:bg-blue-700 disabled:bg-gray-600 disabled:text-gray-400 disabled:cursor-not-allowed text-white font-bold py-2 px-4 rounded-md transition-colors"
            disabled={startDisabled}
            on:click={() => startAgent(false)}>
            Iniciar (Visible)
        </button>
        <button
            class="bg-gray-700 hover:bg-gray-600 disabled:bg-gray-600 disabled:text-gray-400 disabled:cursor-not-allowed text-white font-bold py-2 px-4 rounded-md transition-colors"
            disabled={startDisabled}
            on:click={() => startAgent(true)}>
            Oculto
        </button>
        <button
            class="bg-red-600/80 hover:bg-red-600 disabled:bg-gray-600 disabled:text-gray-400 disabled:cursor-not-allowed text-white font-bold py-2 px-4 rounded-md transition-colors"
            disabled={isSubmitting || agent.status !== 'running'}
            on:click={stopAgent}>
            Detener
        </button>
    </div>

    <!-- Logs en tiempo real -->
    <details class="border border-gray-700 rounded-md text-xs">
        <summary class="px-3 py-2 cursor-pointer flex items-center gap-2 text-gray-300 hover:bg-gray-700/40">
            <Terminal class="w-3.5 h-3.5 text-emerald-400" /> Logs en tiempo real ({logs.length})
        </summary>
        <div class="max-h-40 overflow-y-auto bg-gray-950 p-2 font-mono text-[11px] space-y-1 custom-scrollbar border-t border-gray-700">
            {#if logs.length === 0}
                <p class="text-gray-500">Sin actividad registrada aún.</p>
            {:else}
                {#each logs as log}
                    <div class="{log.level === 'error' ? 'text-red-400' : log.level === 'warning' ? 'text-amber-300' : 'text-gray-300'}">
                        <span class="text-gray-500">[{log.timestamp}]</span> {log.message}
                    </div>
                {/each}
            {/if}
        </div>
    </details>
</div>

<style>
    .glow {
        animation: pulse 2s infinite;
    }
    @keyframes pulse {
        0%, 100% { box-shadow: 0 0 0 0 rgba(34, 197, 94, 0.4); }
        70% { box-shadow: 0 0 0 7px rgba(34, 197, 94, 0); }
    }
</style>
