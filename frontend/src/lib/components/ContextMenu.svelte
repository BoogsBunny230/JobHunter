<script>
    // @ts-check
    import { createEventDispatcher } from 'svelte';
    import { fade } from 'svelte/transition';

    export let x = 0;
    export let y = 0;
    /** @type {{label: string, action: string}[]} */
    export let items = [];

    const dispatch = createEventDispatcher();

    // CORRECCIÓN: Tipar el parámetro 'event'.
    /** @param {MouseEvent} event */
    function handleClickOutside(event) {
        dispatch('close');
    }

    /** @param {string} action */
    function handleSelect(action) {
        dispatch('select', action);
        dispatch('close');
    }
</script>

<!-- CORRECCIÓN: Ignorar las advertencias de accesibilidad para el overlay, ya que su comportamiento es intencional. -->
<!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_static_element_interactions -->
<div class="fixed inset-0 z-50" on:click={handleClickOutside} on:contextmenu|preventDefault={handleClickOutside}>
    <!-- Contenedor del Menú -->
    <div
        class="absolute bg-gray-700 border border-gray-600 rounded-md shadow-lg py-1 min-w-[150px] z-50"
        style="left: {x}px; top: {y}px;"
        transition:fade={{ duration: 100 }}
        role="menu"
    >
        {#each items as item}
            <button
                class="w-full text-left px-4 py-2 text-sm text-gray-200 hover:bg-blue-600 hover:text-white flex items-center gap-2"
                role="menuitem"
                on:click={() => handleSelect(item.action)}
            >
                {item.label}
            </button>
        {/each}
    </div>
</div>