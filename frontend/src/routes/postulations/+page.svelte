<script>
    // @ts-check
    import { onMount } from 'svelte';
    import { API_BASE_URL } from '$lib/config.js';
    import VacancyTable from '$lib/components/VacancyTable.svelte';
    import VacancyDetailModal from '$lib/components/VacancyDetailModal.svelte';
    import Pagination from '$lib/components/Pagination.svelte';
    import ContextMenu from '$lib/components/ContextMenu.svelte';
    
    /** @type {import('$lib/types').Vacancy[]} */
    let vacancies = [];
    /** @type {number | null} */
    let selectedProfileId = null;
    let isLoading = true;

    /** @type {number | null} */
    let selectedVacancyId = null;
    
    // --- State for pagination ---
    let currentPage = 1;
    let itemsPerPage = 10;
    let totalItems = 0;

    /** @type {Set<string>} */
    let postulatedCompanies = new Set();
    
    // --- State for Context Menu ---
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

    async function fetchPostulatedCompanies() {
        try {
            const response = await fetch(`${API_BASE_URL}/companies/postulated`);
            if (response.ok) {
                const companies = await response.json();
                postulatedCompanies = new Set(companies);
            }
        } catch (e) {
            console.error("Failed to fetch postulated companies", e);
        }
    }

    async function fetchDefaultProfile() {
        try {
            const response = await fetch(`${API_BASE_URL}/profiles`);
            if (response.ok) {
                /** @type {import('$lib/types').CVProfile[]} */
                const list = await response.json();
                const def = list.find(p => p.is_default) || list[0];
                selectedProfileId = def?.id_profile ?? null;
            }
        } catch (e) {
            console.error("Failed to fetch profiles", e);
        }
    }

    async function fetchPostulations() {
        isLoading = true;
        try {
            const response = await fetch(`${API_BASE_URL}/vacancies`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    limit: itemsPerPage,
                    offset: (currentPage - 1) * itemsPerPage,
                    status: 'postulado',
                    profile_id: selectedProfileId
                })
            });
            if (response.ok) {
                const data = await response.json();
                vacancies = data.items;
                totalItems = data.total;
            } else {
                console.error("Failed to fetch postulations list from API");
                vacancies = [];
                totalItems = 0;
            }
        } catch (error) {
            console.error("Error connecting to backend API:", error);
            vacancies = [];
            totalItems = 0;
        } finally {
            isLoading = false;
        }
    }

    // Fetch initial data when the component mounts.
    onMount(async () => {
        await Promise.all([fetchPostulatedCompanies(), fetchDefaultProfile()]);
        fetchPostulations();
    });
    
    /** @param {CustomEvent<number>} event */
    function handleRowClick(event) {
        selectedVacancyId = event.detail;
    }

    /** @param {CustomEvent<{x: number, y: number, vacancyId: number}>} event */
    function handleContextMenu(event) {
        contextMenu = {
            visible: true,
            x: event.detail.x,
            y: event.detail.y,
            vacancyId: event.detail.vacancyId
        };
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
            fetchPostulations(); 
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
        fetchPostulations();
    }
    
    /** @param {CustomEvent<number>} event */
    function handlePageChange(event) {
        currentPage = event.detail;
        fetchPostulations();
    }

    function handleItemsPerPageChange() {
        currentPage = 1; // Reset to page 1
        fetchPostulations();
    }
</script>

<div class="max-w-7xl mx-auto space-y-6">
    <!-- Page Header -->
    <div class="flex flex-col md:flex-row md:justify-between md:items-center gap-4">
        <h1 class="text-3xl font-bold text-white">Mis Postulaciones</h1>
        <div class="flex items-center gap-2 text-sm">
            <label for="itemsPerPage" class="text-gray-400">Filas por página:</label>
            <select 
                id="itemsPerPage" 
                bind:value={itemsPerPage} 
                on:change={handleItemsPerPageChange}
                class="bg-gray-700 border-gray-600 rounded-md text-white p-1 focus:ring-blue-500 focus:border-blue-500">
                <option value={10}>10</option>
                <option value={25}>25</option>
                <option value={50}>50</option>
            </select>
        </div>
    </div>
    
    <!-- Content Area -->
    {#if isLoading && vacancies.length === 0}
        <div class="text-center py-10 text-gray-500">
            Cargando postulaciones...
        </div>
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

<!-- Modal Rendering -->
{#if selectedVacancyId}
    <VacancyDetailModal 
        vacancyId={selectedVacancyId}
        profileId={selectedProfileId}
        on:close={handleModalClose}
        on:datachanged={handleDataChanged}
    />
{/if}

<!-- Context Menu Rendering -->
{#if contextMenu.visible}
    <ContextMenu 
        x={contextMenu.x} 
        y={contextMenu.y} 
        items={contextMenuItems}
        on:select={handleContextMenuSelect}
        on:close={() => contextMenu.visible = false}
    />
{/if}