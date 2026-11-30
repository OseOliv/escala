<script setup lang="ts">
import { onMounted, ref } from 'vue'

import AuthView from './components/AuthView.vue'
import DashboardView from './components/DashboardView.vue'
import { useAuth } from './stores/auth'

const { state, restoreSession } = useAuth()
const restoring = ref(true)

onMounted(async () => {
  await restoreSession()
  restoring.value = false
})
</script>

<template>
  <div
    v-if="restoring"
    class="flex min-h-screen items-center justify-center bg-slate-950 text-slate-300"
  >
    Carregando...
  </div>
  <DashboardView v-else-if="state.user" />
  <AuthView v-else />
</template>
