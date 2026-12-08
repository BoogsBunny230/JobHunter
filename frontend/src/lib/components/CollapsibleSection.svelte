<script>
    // @ts-check
    import { ChevronDown } from 'lucide-svelte';
    export let title = '';
    export let open = false;
</script>

<!-- Se añade la clase 'group' al elemento details -->
<details class="border border-gray-700 rounded-lg group" {open}>
    <summary class="p-3 cursor-pointer flex justify-between items-center text-white font-medium hover:bg-gray-700/50">
        {title}
        <!-- Se usa 'group-open:rotate-180' para la animación -->
        <ChevronDown class="w-5 h-5 transition-transform duration-200 group-open:rotate-180" />
    </summary>
    <div class="p-3 border-t border-gray-700">
        <slot />
    </div>
</details>