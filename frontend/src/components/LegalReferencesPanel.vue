<script setup lang="ts">
import { onMounted, ref } from 'vue'

import { listLegalReferences, type LegalReference } from '../api/legalReferences'
import { safeHttpUrl } from '../api/url'
import { useAuth } from '../stores/auth'

const { state } = useAuth()

const references = ref<LegalReference[]>([])
const loading = ref(true)
const error = ref('')

async function loadReferences(): Promise<void> {
  const token = state.token
  if (!token) {
    return
  }

  loading.value = true
  error.value = ''
  try {
    references.value = await listLegalReferences(token)
  } catch {
    error.value = 'Não foi possível carregar as fontes legais.'
  } finally {
    loading.value = false
  }
}

onMounted(loadReferences)
</script>

<template>
  <div class="space-y-6">
    <div>
      <h2 class="text-2xl font-semibold">Fontes Legais</h2>
      <p class="mt-1 max-w-3xl text-slate-300">
        Referências oficiais sobre jornada, intervalos e descanso. Consulte sempre a legislação
        atualizada e a convenção coletiva da categoria.
      </p>
    </div>

    <p
      v-if="error"
      class="rounded-lg border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-sm text-rose-200"
      role="alert"
    >
      {{ error }}
    </p>

    <p v-if="loading" class="text-sm text-slate-400">Carregando...</p>

    <div v-else class="grid gap-4 md:grid-cols-2">
      <article
        v-for="reference in references"
        :key="reference.id"
        class="flex flex-col rounded-2xl border border-slate-800 bg-slate-900/60 p-5"
      >
        <p class="text-xs font-semibold tracking-wide text-sky-400 uppercase">
          {{ reference.article }}
        </p>
        <h3 class="mt-2 text-lg font-semibold">{{ reference.title }}</h3>
        <p class="mt-2 flex-1 text-sm text-slate-300">{{ reference.summary }}</p>
        <a
          v-if="safeHttpUrl(reference.url)"
          :href="safeHttpUrl(reference.url) ?? undefined"
          target="_blank"
          rel="noopener noreferrer"
          class="mt-4 inline-flex items-center gap-1 text-sm font-medium text-sky-300 transition hover:text-sky-200"
        >
          Abrir fonte oficial
          <span aria-hidden="true">↗</span>
        </a>
      </article>
    </div>
  </div>
</template>
