<script setup lang="ts">
import { onMounted, ref } from 'vue'

import { listAuditLogs, type AuditAction, type AuditLog } from '../api/auditLogs'
import { useAuth } from '../stores/auth'

const { state } = useAuth()

const logs = ref<AuditLog[]>([])
const loading = ref(true)
const error = ref('')
const entityType = ref('')
const limit = ref(50)

const entityLabels: Record<string, string> = {
  shift_schedule: 'Escala',
  shift_assignment: 'Turno',
}

const actionLabels: Record<AuditAction, string> = {
  CREATE: 'Criação',
  UPDATE: 'Alteração',
  DELETE: 'Exclusão',
  PUBLISH: 'Publicação',
  GENERATE: 'Geração',
}

const actionClasses: Record<AuditAction, string> = {
  CREATE: 'bg-emerald-500/15 text-emerald-300',
  UPDATE: 'bg-sky-500/15 text-sky-300',
  DELETE: 'bg-rose-500/15 text-rose-300',
  PUBLISH: 'bg-amber-500/15 text-amber-300',
  GENERATE: 'bg-violet-500/15 text-violet-300',
}

const dateTimeFormatter = new Intl.DateTimeFormat('pt-BR', {
  dateStyle: 'short',
  timeStyle: 'short',
})
const timeFormatter = new Intl.DateTimeFormat('pt-BR', {
  hour: '2-digit',
  minute: '2-digit',
})

function formatDateTime(value: string): string {
  return dateTimeFormatter.format(new Date(value))
}

function formatTime(value: unknown): string {
  return typeof value === 'string' ? timeFormatter.format(new Date(value)) : ''
}

function stringValue(value: unknown): string {
  return typeof value === 'string' ? value : ''
}

const statusLabels: Record<string, string> = {
  DRAFT: 'Rascunho',
  PUBLISHED: 'Publicada',
}

function summarize(log: AuditLog): string {
  const data = log.after_data ?? log.before_data ?? {}
  if (log.action === 'GENERATE') {
    const generated =
      typeof data.generated_count === 'number' ? data.generated_count : 0
    const employees =
      typeof data.employee_count === 'number' ? data.employee_count : 0
    const elapsed =
      typeof data.elapsed_ms === 'number' ? `${Math.round(data.elapsed_ms)} ms` : ''
    return [
      `${generated} turnos`,
      `${employees} colaboradores`,
      elapsed,
    ].filter(Boolean).join(' · ')
  }
  if (log.entity_type === 'shift_schedule') {
    const period =
      typeof data.year === 'number' && typeof data.month === 'number'
        ? `${String(data.month).padStart(2, '0')}/${data.year}`
        : ''
    const name = stringValue(data.name) || 'Escala'
    const status = statusLabels[stringValue(data.status)] ?? stringValue(data.status)
    return [name, period, status].filter(Boolean).join(' · ')
  }
  if (log.entity_type === 'shift_assignment') {
    if (data.is_day_off === true) {
      return data.forced === true ? 'Folga · salva com violações' : 'Folga'
    }
    const start = formatTime(data.start_at)
    const end = formatTime(data.end_at)
    const period = start && end ? `${start}–${end}` : ''
    if (data.forced === true) {
      return period ? `${period} · salvo com violações` : 'Salvo com violações'
    }
    return period || 'Turno'
  }
  return log.entity_id
}

async function loadLogs(): Promise<void> {
  const token = state.token
  if (!token) {
    return
  }
  loading.value = true
  error.value = ''
  try {
    logs.value = await listAuditLogs(token, {
      entity_type: entityType.value || undefined,
      limit: limit.value,
    })
  } catch {
    error.value = 'Não foi possível carregar a auditoria.'
  } finally {
    loading.value = false
  }
}

onMounted(loadLogs)
</script>

<template>
  <div class="space-y-6">
    <div>
      <h2 class="text-2xl font-semibold">Auditoria</h2>
      <p class="mt-1 max-w-3xl text-slate-300">
        Histórico das criações, alterações, exclusões e publicações de escalas e turnos.
      </p>
    </div>

    <div class="flex flex-wrap items-end gap-3 rounded-2xl border border-slate-800 bg-slate-900/60 p-5">
      <div>
        <label for="audit-entity" class="mb-1 block text-xs font-medium text-slate-400">
          Entidade
        </label>
        <select
          id="audit-entity"
          v-model="entityType"
          class="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100 outline-none focus:border-sky-500"
          @change="loadLogs"
        >
          <option value="">Todas</option>
          <option value="shift_schedule">Escala</option>
          <option value="shift_assignment">Turno</option>
        </select>
      </div>
      <div>
        <label for="audit-limit" class="mb-1 block text-xs font-medium text-slate-400">
          Limite
        </label>
        <select
          id="audit-limit"
          v-model.number="limit"
          class="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100 outline-none focus:border-sky-500"
          @change="loadLogs"
        >
          <option :value="50">50</option>
          <option :value="100">100</option>
          <option :value="200">200</option>
        </select>
      </div>
      <button
        type="button"
        class="rounded-lg border border-slate-700 px-3 py-2 text-sm text-slate-200 transition hover:bg-slate-800"
        :disabled="loading"
        @click="loadLogs"
      >
        Atualizar
      </button>
    </div>

    <p
      v-if="error"
      class="rounded-lg border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-sm text-rose-200"
      role="alert"
    >
      {{ error }}
    </p>

    <p v-if="loading" class="text-sm text-slate-400">Carregando auditoria...</p>

    <div
      v-else-if="logs.length === 0"
      class="rounded-2xl border border-slate-800 bg-slate-900/60 p-6 text-sm text-slate-400"
    >
      Nenhum registro de auditoria encontrado.
    </div>

    <div v-else class="overflow-x-auto rounded-2xl border border-slate-800 bg-slate-900/60">
      <table class="min-w-full text-sm">
        <thead>
          <tr class="border-b border-slate-800 text-left text-xs uppercase text-slate-400">
            <th class="px-4 py-3 font-medium">Data/hora</th>
            <th class="px-4 py-3 font-medium">Ação</th>
            <th class="px-4 py-3 font-medium">Entidade</th>
            <th class="px-4 py-3 font-medium">Resumo</th>
          </tr>
        </thead>
        <tbody>
          <tr
            v-for="log in logs"
            :key="log.id"
            class="border-b border-slate-800/70 last:border-b-0"
          >
            <td class="whitespace-nowrap px-4 py-3 text-slate-300">
              {{ formatDateTime(log.created_at) }}
            </td>
            <td class="px-4 py-3">
              <span
                class="rounded-full px-2.5 py-1 text-xs font-semibold"
                :class="actionClasses[log.action]"
              >
                {{ actionLabels[log.action] ?? log.action }}
              </span>
            </td>
            <td class="px-4 py-3 text-slate-300">
              {{ entityLabels[log.entity_type] ?? log.entity_type }}
            </td>
            <td class="px-4 py-3 text-slate-300">{{ summarize(log) }}</td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>
