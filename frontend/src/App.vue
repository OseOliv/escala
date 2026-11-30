<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'

import { fetchHealth } from './api/health'

type ApiStatus = 'checking' | 'online' | 'offline'

const apiStatus = ref<ApiStatus>('checking')

const statusColor = computed(
  () =>
    ({
      checking: 'bg-amber-400',
      online: 'bg-emerald-400',
      offline: 'bg-rose-500',
    })[apiStatus.value],
)

const statusLabel = computed(
  () =>
    ({
      checking: 'Verificando...',
      online: 'Online',
      offline: 'Offline',
    })[apiStatus.value],
)

onMounted(async () => {
  apiStatus.value = (await fetchHealth()) ? 'online' : 'offline'
})
</script>

<template>
  <main class="min-h-screen bg-slate-950 text-slate-100">
    <div class="mx-auto flex min-h-screen max-w-3xl flex-col justify-center gap-8 px-6 py-16">
      <header class="space-y-4">
        <p class="text-sm font-medium tracking-[0.2em] text-sky-400 uppercase">Escala</p>
        <h1 class="text-4xl font-bold tracking-tight sm:text-5xl">
          Escala — Gestão de Escalas Trabalhistas
        </h1>
        <p class="max-w-2xl text-lg text-slate-300">
          Centralize escalas, reduza conflitos de jornada e mantenha as equipes informadas.
        </p>
      </header>

      <section class="rounded-2xl border border-slate-800 bg-slate-900/60 p-6">
        <h2 class="text-sm font-semibold tracking-wide text-slate-400 uppercase">Status da API</h2>
        <p class="mt-2 flex items-center gap-3 text-lg">
          <span class="h-3 w-3 rounded-full" :class="statusColor" aria-hidden="true"></span>
          <span>{{ statusLabel }}</span>
        </p>
      </section>

      <footer class="rounded-xl border border-amber-500/30 bg-amber-500/10 p-4 text-sm text-amber-200">
        Esta plataforma é uma ferramenta de apoio à gestão de escalas e não substitui assessoria
        jurídica ou convenções coletivas.
      </footer>
    </div>
  </main>
</template>
