<script setup lang="ts">
import { computed, ref } from 'vue'

import { useAuth } from '../stores/auth'
import AuditLogsPanel from './AuditLogsPanel.vue'
import CatalogPanel from './CatalogPanel.vue'
import EmployeesPanel from './EmployeesPanel.vue'
import LegalNotice from './LegalNotice.vue'
import LegalReferencesPanel from './LegalReferencesPanel.vue'
import SchedulesPanel from './SchedulesPanel.vue'
import UsersPanel from './UsersPanel.vue'
import WorkRegimesPanel from './WorkRegimesPanel.vue'

interface Tab {
  id: string
  label: string
}

const { state, logout } = useAuth()

const isAdmin = computed(() => state.user?.role === 'ADMIN')
const roleLabel = computed(() => (isAdmin.value ? 'Administrador' : 'Colaborador'))

const adminTabs: Tab[] = [
  { id: 'employees', label: 'Colaboradores' },
  { id: 'catalog', label: 'Departamentos & Cargos' },
  { id: 'regimes', label: 'Regimes de Trabalho' },
  { id: 'schedules', label: 'Escalas' },
  { id: 'users', label: 'Usuários' },
  { id: 'audit', label: 'Auditoria' },
  { id: 'legal', label: 'Fontes Legais' },
]

const employeeTabs: Tab[] = [
  { id: 'readonly', label: 'Meu perfil' },
  { id: 'legal', label: 'Fontes Legais' },
]

const tabs = computed(() => (isAdmin.value ? adminTabs : employeeTabs))
const activeTab = ref('employees')
const currentTab = computed(() =>
  tabs.value.some((tab) => tab.id === activeTab.value) ? activeTab.value : tabs.value[0].id,
)
</script>

<template>
  <div class="min-h-screen bg-slate-950 text-slate-100">
    <header class="border-b border-slate-800 bg-slate-900/60">
      <div class="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-6 py-4">
        <div>
          <p class="text-xs font-medium tracking-[0.2em] text-sky-400 uppercase">Escala</p>
          <h1 class="text-lg font-semibold">Gestão de Escalas Trabalhistas</h1>
        </div>
        <div class="flex items-center gap-4">
          <div class="text-right">
            <p class="text-sm font-medium">{{ state.user?.name }}</p>
            <p class="text-xs text-slate-400">{{ roleLabel }}</p>
          </div>
          <button
            type="button"
            class="rounded-lg border border-slate-700 px-3 py-1.5 text-sm text-slate-200 transition hover:bg-slate-800"
            @click="logout"
          >
            Sair
          </button>
        </div>
      </div>
    </header>

    <main class="mx-auto max-w-6xl space-y-6 px-6 py-8">
      <nav
        class="flex flex-wrap gap-2 rounded-2xl border border-slate-800 bg-slate-900/40 p-2"
        aria-label="Seções do painel"
      >
        <button
          v-for="tab in tabs"
          :key="tab.id"
          type="button"
          class="rounded-xl px-4 py-2 text-sm font-medium transition"
          :class="
            currentTab === tab.id
              ? 'bg-sky-500 text-slate-950'
              : 'text-slate-300 hover:bg-slate-800 hover:text-slate-100'
          "
          :aria-current="currentTab === tab.id ? 'page' : undefined"
          @click="activeTab = tab.id"
        >
          {{ tab.label }}
        </button>
      </nav>

      <EmployeesPanel v-if="currentTab === 'employees'" />
      <CatalogPanel v-else-if="currentTab === 'catalog'" />
      <WorkRegimesPanel v-else-if="currentTab === 'regimes'" />
      <SchedulesPanel v-else-if="currentTab === 'schedules'" />
      <UsersPanel v-else-if="currentTab === 'users'" />
      <AuditLogsPanel v-else-if="currentTab === 'audit'" />
      <LegalReferencesPanel v-else-if="currentTab === 'legal'" />

      <section
        v-else-if="currentTab === 'readonly'"
        class="rounded-2xl border border-slate-800 bg-slate-900/60 p-6 sm:p-8"
      >
        <h2 class="text-2xl font-semibold">Perfil somente leitura</h2>
        <p class="mt-2 max-w-2xl text-slate-300">
          Seu acesso é de colaborador. Em breve você poderá consultar sua escala por aqui; este
          portal entra na próxima etapa do projeto. Enquanto isso, consulte a aba Fontes Legais.
        </p>
      </section>

      <LegalNotice />
    </main>
  </div>
</template>
