<script>
    // @ts-check
    import { createEventDispatcher } from 'svelte';
    import { X } from 'lucide-svelte';
    import CollapsibleSection from './CollapsibleSection.svelte';
    import SearchableCheckboxGroup from './SearchableCheckboxGroup.svelte';

    /** @type {import('$lib/types').FilterOptions} */
    export let options;
    /** @type {import('$lib/types').FiltersState} */
    export let filters;

    const dispatch = createEventDispatcher();

    $: groupedSkills = (options.habilidades || []).reduce((acc, skill) => {
        const category = skill.group.replace(/_/g, ' ').replace(/\b\w/g, l => l.toUpperCase());
        if (!acc[category]) acc[category] = [];
        acc[category].push(skill.label);
        return acc;
    }, /** @type {{[key: string]: string[]}} */ ({}));

    /** @type {{[key: string]: string[]}} */
    let skillSelectionsByCategory = {};

    $: {
        let changed = false;
        for (const cat of Object.keys(groupedSkills)) {
            if (!Array.isArray(skillSelectionsByCategory[cat])) {
                skillSelectionsByCategory[cat] = [];
                changed = true;
            }
        }
        if (changed) {
            skillSelectionsByCategory = { ...skillSelectionsByCategory };
        }
    }

    $: {
        const allSelectedSkillsArrays = Object.values(skillSelectionsByCategory).filter(Array.isArray);
        filters.habilidades = [...new Set(allSelectedSkillsArrays.flat())];
    }

    function applyFilters() {
        dispatch('apply');
    }

    function clearFilters() {
        /** @type {{[key: string]: string[]}} */
        const reset = {};
        for (const cat of Object.keys(groupedSkills)) {
            reset[cat] = [];
        }
        skillSelectionsByCategory = reset;
        dispatch('clear');
    }
</script>

<details class="bg-gray-800 border border-gray-700 rounded-lg mb-6" open>
    <summary class="p-4 cursor-pointer font-semibold text-white flex justify-between items-center">
        Filtros de Búsqueda
        <span class="text-sm text-gray-400 font-light">Haz clic para expandir/colapsar</span>
    </summary>
    <div class="p-4 border-t border-gray-700 space-y-6 text-sm">
        <!-- Fila 1: Inputs de Texto -->
        <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
            <div class="md:col-span-2">
                <label for="puesto" class="block mb-1 font-medium text-gray-300">Puesto</label>
                <input type="text" id="puesto" bind:value={filters.puesto} class="w-full bg-gray-700 border border-gray-600 rounded-md text-white p-2 focus:ring-blue-500 focus:border-blue-500"/>
            </div>
            <div class="grid grid-cols-2 gap-2">
                <div>
                    <label for="salario_min" class="block mb-1 font-medium text-gray-300">Salario Mínimo</label>
                    <input type="number" id="salario_min" bind:value={filters.salario_min} class="w-full bg-gray-700 border border-gray-600 rounded-md text-white p-2 focus:ring-blue-500 focus:border-blue-500" placeholder="Ej. 30000"/>
                </div>
                <div>
                    <label for="exp_min" class="block mb-1 font-medium text-gray-300">Años Exp. Mín</label>
                    <input type="number" id="exp_min" bind:value={filters.exp_min} class="w-full bg-gray-700 border border-gray-600 rounded-md text-white p-2 focus:ring-blue-500 focus:border-blue-500" placeholder="Ej. 3" min="0"/>
                </div>
            </div>
            <div class="grid grid-cols-2 gap-2">
                <div>
                    <label for="fecha_inicio" class="block mb-1 font-medium text-gray-300">Publicado Desde</label>
                    <input type="date" id="fecha_inicio" bind:value={filters.fecha_inicio} class="w-full bg-gray-700 border border-gray-600 rounded-md text-white p-2 focus:ring-blue-500 focus:border-blue-500"/>
                </div>
                <div>
                    <label for="fecha_fin" class="block mb-1 font-medium text-gray-300">Publicado Hasta</label>
                    <input type="date" id="fecha_fin" bind:value={filters.fecha_fin} class="w-full bg-gray-700 border border-gray-600 rounded-md text-white p-2 focus:ring-blue-500 focus:border-blue-500"/>
                </div>
            </div>
        </div>

        <hr class="border-gray-700"/>

        <!-- Fila 2: Secciones Colapsables -->
        <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
            <CollapsibleSection title="Generales">
                <div class="space-y-4">
                    <SearchableCheckboxGroup title="Portal / Sitio Web" options={options.sitios_web || []} bind:selected={filters.sitio_web} />
                    <SearchableCheckboxGroup title="Modalidad" options={options.modalidades || []} bind:selected={filters.modalidades} />
                    <SearchableCheckboxGroup title="Nivel Experiencia" options={options.niveles_experiencia || []} bind:selected={filters.niveles_experiencia} />
                    <SearchableCheckboxGroup title="Nivel Educación" options={options.niveles_educacion || []} bind:selected={filters.educacion} />
                </div>
            </CollapsibleSection>

            <CollapsibleSection title="Empresa">
                <div class="space-y-4">
                    <SearchableCheckboxGroup title="Incluir Empresas" options={options.empresas || []} bind:selected={filters.empresas} />
                    <SearchableCheckboxGroup title="Excluir Empresas" options={options.empresas || []} bind:selected={filters.empresas_excluidas} />
                </div>
            </CollapsibleSection>

            <CollapsibleSection title="Ubicación e Idiomas">
                <div class="space-y-4">
                    <SearchableCheckboxGroup title="País, Estado o Ciudad" options={options.ubicaciones || []} bind:selected={filters.ubicacion} />
                    <SearchableCheckboxGroup title="Idiomas" options={options.idiomas || []} bind:selected={filters.idiomas} />
                </div>
            </CollapsibleSection>
        </div>

        <hr class="border-gray-700"/>

        <!-- Fila 3: Habilidades Técnicas -->
        <div>
            <h3 class="font-semibold text-white mb-2">Habilidades Técnicas</h3>
            <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
                {#each Object.entries(groupedSkills) as [category, skills]}
                    <CollapsibleSection title={category}>
                        <SearchableCheckboxGroup title="Seleccionar" options={skills} bind:selected={skillSelectionsByCategory[category]} />
                    </CollapsibleSection>
                {/each}
            </div>
        </div>

        <div class="pt-4 flex justify-end gap-3">
            <button on:click={clearFilters} class="bg-gray-600 hover:bg-gray-500 text-white font-bold py-2 px-4 rounded-md flex items-center justify-center gap-2">
                <X class="w-4 h-4" /> Limpiar Filtros
            </button>
            <button on:click={applyFilters} class="bg-blue-600 hover:bg-blue-700 text-white font-bold py-2 px-4 rounded-md">
                Aplicar Filtros
            </button>
        </div>
    </div>
</details>
