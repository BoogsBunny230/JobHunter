<script>
    // @ts-check
    import { createEventDispatcher } from 'svelte';
    import { ChevronLeft, ChevronRight } from 'lucide-svelte';

    export let currentPage = 1;
    export let totalItems = 0;
    export let itemsPerPage = 10;

    const dispatch = createEventDispatcher();

    $: totalPages = Math.ceil(totalItems / itemsPerPage);
    $: isFirstPage = currentPage === 1;
    $: isLastPage = currentPage === totalPages || totalPages === 0;

    /**
     * @param {number} page
     */
    function goToPage(page) {
        if (page >= 1 && page <= totalPages) {
            dispatch('pagechange', page);
        }
    }
</script>

<div class="flex items-center justify-between text-sm text-gray-400">
    <div>
        Mostrando <span class="font-bold text-white">{(currentPage - 1) * itemsPerPage + 1}</span> a 
        <span class="font-bold text-white">{Math.min(currentPage * itemsPerPage, totalItems)}</span> de 
        <span class="font-bold text-white">{totalItems}</span> resultados
    </div>
    <div class="flex items-center gap-2">
        <button on:click={() => goToPage(currentPage - 1)} disabled={isFirstPage}
            class="p-2 rounded-md hover:bg-gray-700 disabled:opacity-50 disabled:cursor-not-allowed">
            <ChevronLeft class="w-4 h-4" />
        </button>
        <span class="font-semibold text-white">{currentPage} / {totalPages || 1}</span>
        <button on:click={() => goToPage(currentPage + 1)} disabled={isLastPage}
            class="p-2 rounded-md hover:bg-gray-700 disabled:opacity-50 disabled:cursor-not-allowed">
            <ChevronRight class="w-4 h-4" />
        </button>
    </div>
</div>