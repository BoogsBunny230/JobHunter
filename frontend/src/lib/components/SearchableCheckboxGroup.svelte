<script>
    // @ts-check
    import { Search } from 'lucide-svelte';
    
    export let title = '';
    /** @type {string[]} */
    export let options = [];
    /** @type {string[]} */
    export let selected = []; // Two-way bindable

    let searchTerm = '';
    $: filteredOptions = options.filter(opt => opt.toLowerCase().includes(searchTerm.toLowerCase()));
</script>

<fieldset>
    <legend class="block mb-2 font-medium text-gray-300">{title}</legend>
    <div class="relative mb-2">
        <input 
            type="search" 
            bind:value={searchTerm} 
            placeholder="Buscar..."
            class="w-full bg-gray-600 border border-gray-500 rounded-md text-white p-2 pl-8 focus:ring-blue-500 focus:border-blue-500"
        />
        <Search class="w-4 h-4 absolute left-2.5 top-1/2 -translate-y-1/2 text-gray-400" />
    </div>
    <div class="space-y-2 max-h-48 overflow-y-auto pr-2 custom-scrollbar">
        {#each filteredOptions as option (option)}
            <label class="flex items-center gap-2 p-2 rounded-md hover:bg-gray-700 cursor-pointer">
                <input 
                    type="checkbox" 
                    bind:group={selected} 
                    value={option}
                    class="w-4 h-4 text-blue-600 bg-gray-600 border-gray-500 rounded focus:ring-blue-500"
                />
                <span class="text-gray-200">{option}</span>
            </label>
        {/each}
    </div>
</fieldset>