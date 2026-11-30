<script setup lang="ts">
import { computed } from 'vue'

import { useAuth } from '../stores/auth'
import LegalNotice from './LegalNotice.vue'
import UsersPanel from './UsersPanel.vue'

const { state, logout } = useAuth()

const roleLabel = computed(() => (state.user?.role === 'ADMIN' ? 'Administrador' : 'Colaborador'))
</script>

<template>
  <div class="min-h-screen bg-slate-950 text-slate-100">
    <header class="border-b border-slate-800 bg-slate-900/60">
      <div class="mx-auto flex max-w-5xl flex-wrap items-center justify-between gap-4 px-6 py-4">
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

    <main class="mx-auto max-w-5xl space-y-6 px-6 py-10">
      <section v-if="state.user?.role === 'ADMIN'" class="space-y-4">
        <div>
          <h2 class="text-2xl font-semibold">Painel de usuários</h2>
          <p class="mt-1 text-slate-300">
            Gerencie os usuários da sua empresa e seus perfis de acesso.
          </p>
        </div>
        <UsersPanel />
      </section>

      <section
        v-else
        class="rounded-2xl border border-slate-800 bg-slate-900/60 p-6 sm:p-8"
      >
        <h2 class="text-2xl font-semibold">Perfil somente leitura</h2>
        <p class="mt-2 max-w-2xl text-slate-300">
          Seu acesso é de colaborador. Em breve você poderá consultar sua escala por aqui; este
          portal entra na próxima etapa do projeto.
        </p>
      </section>

      <LegalNotice />
    </main>
  </div>
</template>
