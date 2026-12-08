<script>
    // @ts-check
    import { onMount, onDestroy } from 'svelte';
    import { socket } from '$lib/websocketStore.js';
    import { API_BASE_URL } from '$lib/config.js';
    import AgentCard from './AgentCard.svelte';

    /** @typedef {import('$lib/types').Agent} Agent */

    /** @type {Agent[]} */
    let agents = [];
    /** @type {string[]} */
    let availableStates = [];
    let isLoading = true;
    let loadError = '';

    /** @type {(() => void) | undefined} */
    let unsubscribeSocket;

    async function loadAgents() {
        isLoading = true;
        loadError = '';
        try {
            const [agentsRes, statesRes] = await Promise.all([
                fetch(`${API_BASE_URL}/agents`),
                fetch(`${API_BASE_URL}/agents/states`),
            ]);
            if (!agentsRes.ok) {
                throw new Error(`Error HTTP ${agentsRes.status} al consultar agentes.`);
            }
            agents = await agentsRes.json();
            if (statesRes.ok) {
                const stData = await statesRes.json();
                availableStates = stData.states || [];
            }
        } catch (error) {
            console.error("Error connecting to backend API:", error);
            loadError = error instanceof Error
                ? `No se pudo conectar con el backend (${error.message}). Verifica que el servidor Python esté ejecutándose en el puerto 8090.`
                : 'No se pudo conectar con el backend.';
        } finally {
            isLoading = false;
        }
    }

    onMount(async () => {
        unsubscribeSocket = socket.subscribe(message => {
            if (!message) return;

            if (message.type === 'status_update') {
                const { agent_name, status, error, stats } = message.payload;
                const agentIndex = agents.findIndex(a => a.name === agent_name);
                if (agentIndex !== -1) {
                    agents[agentIndex].status = status;
                    agents[agentIndex].last_error = status === 'error' ? (error || 'Error inesperado en el agente.') : null;
                    if (stats) agents[agentIndex].stats = stats;
                    agents = [...agents];
                }
            } else if (message.type === 'agent_log') {
                const { agent_name, timestamp, level, message: text, stats } = message.payload;
                const agentIndex = agents.findIndex(a => a.name === agent_name);
                if (agentIndex !== -1) {
                    if (stats) agents[agentIndex].stats = stats;
                    if (text) {
                        const existing = agents[agentIndex].recent_logs || [];
                        agents[agentIndex].recent_logs = [...existing, { timestamp, level, message: text }].slice(-60);
                    }
                    agents = [...agents];
                }
            }
        });

        await loadAgents();
    });

    onDestroy(() => {
        unsubscribeSocket?.();
    });
</script>

<main class="bg-gray-900 min-h-screen text-gray-200 p-4 md:p-8">
    <div class="max-w-7xl mx-auto">
        <div class="flex flex-wrap items-center justify-between gap-4 mb-8">
            <h1 class="text-3xl font-bold text-white">Panel de Control de Agentes</h1>
            <button
                on:click={loadAgents}
                class="bg-gray-800 hover:bg-gray-700 border border-gray-700 text-sm text-gray-200 px-4 py-2 rounded-md transition-colors">
                Actualizar Estado
            </button>
        </div>

        {#if isLoading}
            <div class="text-center bg-gray-800 p-10 rounded-lg text-gray-400">
                Conectando al servidor...
            </div>
        {:else if loadError}
            <div class="text-center bg-red-950/40 border border-red-800/60 p-8 rounded-lg space-y-4">
                <p class="text-red-300">{loadError}</p>
                <button
                    on:click={loadAgents}
                    class="bg-blue-600 hover:bg-blue-700 text-white font-semibold px-4 py-2 rounded-md text-sm">
                    Reintentar
                </button>
            </div>
        {:else if agents.length > 0}
            <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
                {#each agents as agent (agent.name)}
                    <AgentCard {agent} {availableStates} />
                {/each}
            </div>
        {:else}
            <div class="text-center bg-gray-800 p-10 rounded-lg text-gray-400">
                No hay agentes configurados en el servidor.
            </div>
        {/if}
    </div>
</main>
