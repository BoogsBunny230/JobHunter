<script>
    // @ts-check
    export let title = '';
    /** @type {string[]} */
    export let options = [];
    /** @type {string[]} */
    export let selected = [];
</script>

<fieldset>
    <legend class="block mb-2 font-medium text-gray-300">{title}</legend>
    <!-- Se añade la clase 'custom-scrollbar' aquí -->
    <div class="space-y-2 max-h-48 overflow-y-auto pr-2 custom-scrollbar">
        {#each options as option (option)}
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