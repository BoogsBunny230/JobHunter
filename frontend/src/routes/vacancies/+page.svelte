<script>
    // @ts-check
    import { onMount } from 'svelte';
    import { API_BASE_URL } from '$lib/config.js';
    import VacancyTable from '$lib/components/VacancyTable.svelte';
    import VacancyDetailModal from '$lib/components/VacancyDetailModal.svelte';
    import Pagination from '$lib/components/Pagination.svelte';
    import Filters from '$lib/components/Filters.svelte';
    import ContextMenu from '$lib/components/ContextMenu.svelte';

    /** @returns {import('$lib/types').FiltersState} */
    function createInitialFilters() {
        return {
            puesto: '', sitio_web: [], empresas: [], empresas_excluidas: [], ubicacion: [],
            modalidades: [], niveles_experiencia: [], exp_min: null, exp_max: null,
            salario_min: null, salario_max: null, habilidades: [], areas_especializacion: [],
            idiomas: [], educacion: [], fecha_inicio: '', fecha_fin: ''
        };
    }

    /** @type {import('$lib/types').Vacancy[]} */
    let vacancies = [];
    /** @type {import('$lib/types').CVProfile[]} */
    let profiles = [];
    /** @type {number | null} */
    let selectedProfileId = null;
    let sortBy = 'fecha';

    let isLoading = true;

    /** @type {number | null} */
    let selectedVacancyId = null;

    let currentPage = 1;
    let itemsPerPage = 10;
    let totalItems = 0;

    /** @type {import('$lib/types').FilterOptions} */
    let filterOptions = {
        sitios_web: [],
        empresas: [],
        modalidades: [],
        niveles_experiencia: [],
        habilidades: [],
        ubicaciones: [],
        idiomas: [],
        niveles_educacion: []
    };

    /** @type {import('$lib/types').FiltersState} */
    let filters = createInitialFilters();

    /** @type {Set<string>} */
    let postulatedCompanies = new Set();

    /** @type {{ visible: boolean; x: number; y: number; vacancyId: number | null; }} */
    let contextMenu = {
        visible: false,
        x: 0,
        y: 0,
        vacancyId: null
    };
    const contextMenuItems = [
        { label: 'Ocultar Vacante', action: 'hide' }
    ];

    async function fetchProfiles() {
        try {
            const response = await fetch(`${API_BASE_URL}/profiles`);
            if (response.ok) {
                profiles = await response.json();
                if (profiles.length > 0 && !selectedProfileId) {
                    const def = profiles.find(p => p.is_default) || profiles[0];
                    selectedProfileId = def.id_profile ?? null;
                }
            }
        } catch (e) { console.error("Failed to fetch profiles", e); }
    }

    async function fetchPostulatedCompanies() {
        try {
            const response = await fetch(`${API_BASE_URL}/companies/postulated`);
            if (response.ok) {
                const companies = await response.json();
                postulatedCompanies = new Set(companies);
            }
        } catch (e) { console.error("Failed to fetch postulated companies", e); }
    }

    async function fetchVacancies() {
        isLoading = true;
        const apiPayload = {
            ...filters,
            fecha_inicio: filters.fecha_inicio ? Math.floor(new Date(`${filters.fecha_inicio}T00:00:00`).getTime() / 1000) : undefined,
            fecha_fin: filters.fecha_fin ? Math.floor(new Date(`${filters.fecha_fin}T23:59:59`).getTime() / 1000) : undefined,
        };
        try {
            const response = await fetch(`${API_BASE_URL}/vacancies`, {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({
                    limit: itemsPerPage,
                    offset: (currentPage - 1) * itemsPerPage,
                    status: 'activa',
                    profile_id: selectedProfileId,
                    sort_by: sortBy,
                    ...apiPayload
                })
            });
            if (response.ok) {
                const data = await response.json();
                vacancies = data.items;
                totalItems = data.total;
            }
        } finally { isLoading = false; }
    }

    async function fetchFilterOptions() {
        try {
            const response = await fetch(`${API_BASE_URL}/filters/options`);
            if (response.ok) { filterOptions = await response.json(); }
        } catch (e) { console.error("Failed to fetch filter options", e); }
    }

    onMount(async () => {
        await Promise.all([fetchFilterOptions(), fetchPostulatedCompanies(), fetchProfiles()]);
        fetchVacancies();
    });

    function handleApplyFilters() {
        currentPage = 1;
        fetchVacancies();
    }

    function handleClearFilters() {
        filters = createInitialFilters();
        currentPage = 1;
        fetchVacancies();
    }

    /** @param {CustomEvent<number>} event */
    function handlePageChange(event) {
        currentPage = event.detail;
        fetchVacancies();
    }

    /** @param {CustomEvent<number>} event */
    function handleRowClick(event) {
        selectedVacancyId = event.detail;
    }

    /** @param {CustomEvent<{x: number, y: number, vacancyId: number}>} event */
    function handleContextMenu(event) {
        contextMenu = { visible: true, x: event.detail.x, y: event.detail.y, vacancyId: event.detail.vacancyId };
    }

    /** @param {CustomEvent<string>} event */
    function handleContextMenuSelect(event) {
        const action = event.detail;
        if (action === 'hide' && contextMenu.vacancyId) {
            handleHideVacancy(contextMenu.vacancyId);
        }
    }

    /** @param {number} vacancyIdToHide */
    async function handleHideVacancy(vacancyIdToHide) {
        try {
            await fetch(`${API_BASE_URL}/vacancies/${vacancyIdToHide}/hide`, { method: 'POST' });
            fetchVacancies();
        } catch (error) {
            console.error("Error hiding vacancy:", error);
            alert("No se pudo ocultar la vacante.");
        }
    }

    function handleModalClose() {
        selectedVacancyId = null;
    }

    function handleDataChanged() {
        fetchPostulatedCompanies();
        fetchVacancies();
    }
</script>

<div class="max-w-7xl mx-auto space-y-6">
    <div class="flex flex-wrap items-center justify-between gap-4">
        <h1 class="text-3xl font-bold text-white">Vacantes Encontradas</h1>
        {#if profiles.length === 0}
            <a href="/profiles" class="text-xs bg-blue-600/20 border border-blue-500/40 text-blue-300 hover:bg-blue-600/30 px-3 py-2 rounded-md">
                + Crea un Perfil de CV para activar el Match % y generar PDFs
            </a>
        {/if}
    </div>

    <Filters bind:filters options={filterOptions} on:apply={handleApplyFilters} on:clear={handleClearFilters} />

    <!-- Controles de Match, Orden y Paginación -->
    <div class="flex flex-wrap justify-between items-center gap-4 text-sm bg-gray-800/70 border border-gray-700/70 rounded-lg p-3">
        <div class="flex flex-wrap items-center gap-4">
            <div class="flex items-center gap-2">
                <label for="matchProfile" class="text-gray-400">Perfil para Match:</label>
                {#if profiles.length > 0}
                    <select id="matchProfile" bind:value={selectedProfileId} on:change={handleApplyFilters} class="bg-gray-700 border border-gray-600 rounded-md text-white p-1.5">
                        {#each profiles as prof}
                            <option value={prof.id_profile}>{prof.name}</option>
                        {/each}
                    </select>
                {:else}
                    <a href="/profiles" class="text-blue-400 hover:underline">Configurar perfil</a>
                {/if}
            </div>
            <div class="flex items-center gap-2">
                <label for="sortBy" class="text-gray-400">Ordenar por:</label>
                <select id="sortBy" bind:value={sortBy} on:change={handleApplyFilters} class="bg-gray-700 border border-gray-600 rounded-md text-white p-1.5">
                    <option value="fecha">Más recientes</option>
                    <option value="match" disabled={!selectedProfileId}>Mayor Match %</option>
                    <option value="salario">Mayor Salario</option>
                </select>
            </div>
        </div>

        <div class="flex items-center gap-2">
            <label for="itemsPerPage" class="text-gray-400">Filas por página:</label>
            <select id="itemsPerPage" bind:value={itemsPerPage} on:change={handleApplyFilters} class="bg-gray-700 border border-gray-600 rounded-md text-white p-1.5 focus:ring-blue-500 focus:border-blue-500">
                <option value={10}>10</option>
                <option value={25}>25</option>
                <option value={50}>50</option>
            </select>
        </div>
    </div>

    {#if isLoading}
        <div class="text-center py-10 text-gray-500">Cargando vacantes...</div>
    {:else}
        <VacancyTable
            {vacancies}
            {postulatedCompanies}
            on:rowclick={handleRowClick}
            on:contextmenu={handleContextMenu}
        />
        {#if totalItems > 0}
        <Pagination {currentPage} {totalItems} {itemsPerPage} on:pagechange={handlePageChange} />
        {/if}
    {/if}
</div>

{#if selectedVacancyId}
    <VacancyDetailModal
        vacancyId={selectedVacancyId}
        profileId={selectedProfileId}
        on:close={handleModalClose}
        on:datachanged={handleDataChanged}
    />
{/if}

{#if contextMenu.visible}
    <ContextMenu
        x={contextMenu.x}
        y={contextMenu.y}
        items={contextMenuItems}
        on:select={handleContextMenuSelect}
        on:close={() => contextMenu.visible = false}
    />
{/if}
