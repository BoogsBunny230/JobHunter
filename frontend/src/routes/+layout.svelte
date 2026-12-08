<script>
    import "../app.css";
    import { page } from "$app/stores";
    import { Briefcase, Cpu, CheckSquare, User } from "lucide-svelte";

    const navItems = [
        { href: "/agents", label: "Agentes", icon: Cpu },
        { href: "/vacancies", label: "Vacantes", icon: Briefcase },
        { href: "/postulations", label: "Postulaciones", icon: CheckSquare },
        { href: "/profiles", label: "Mi Perfil / CVs", icon: User },
    ];
</script>

<div class="flex h-screen bg-gray-900 text-gray-200">
    <!-- Sidebar -->
    <aside class="w-64 flex-shrink-0 bg-gray-800 border-r border-gray-700 flex flex-col">
        <div class="h-16 flex items-center justify-center text-2xl font-bold text-white border-b border-gray-700">
            Job<span class="text-blue-500">Hunter</span>
        </div>
        <nav class="flex-1 px-4 py-6 space-y-2">
            {#each navItems as item}
                {@const isActive = $page.url.pathname.startsWith(item.href)}
                <a href={item.href}
                   class="flex items-center px-4 py-2.5 rounded-lg transition-colors duration-200
                          {isActive ? 'bg-blue-600 text-white' : 'hover:bg-gray-700 hover:text-white'}">
                    <svelte:component this={item.icon} class="w-5 h-5 mr-3" />
                    <span class="font-medium">{item.label}</span>
                </a>
            {/each}
        </nav>
    </aside>

    <!-- Main Content -->
    <div class="flex-1 flex flex-col overflow-hidden">
        <main class="flex-1 overflow-x-hidden overflow-y-auto bg-gray-900 p-6 md:p-8">
            <slot />
        </main>
    </div>
</div>