<script setup lang="ts">
import { onMounted, ref } from 'vue'

import { ApiError } from '../api/client'
import { safeHttpUrl } from '../api/url'
import {
  createWorkRegime,
  listWorkRegimes,
  updateWorkRegime,
  type WorkRegime,
  type WorkRegimePayload,
} from '../api/workRegimes'
import { useAuth } from '../stores/auth'

const { state } = useAuth()

const regimes = ref<WorkRegime[]>([])
const loading = ref(true)
const saving = ref(false)
const error = ref('')
const success = ref('')

const editingId = ref<string | null>(null)
const name = ref('')
const workDays = ref(5)
const offDays = ref(2)
const maxDailyHours = ref('8.00')
const maxWeeklyHours = ref('40.00')
const minIntershiftHours = ref(11)
const intrajornadaOver6h = ref(60)
const intrajornada4to6h = ref(15)
const minDsrHours = ref(24)
const legalSourceUrl = ref('')
const notes = ref('')
const isActive = ref(true)

function resetForm(): void {
  editingId.value = null
  name.value = ''
  workDays.value = 5
  offDays.value = 2
  maxDailyHours.value = '8.00'
  maxWeeklyHours.value = '40.00'
  minIntershiftHours.value = 11
  intrajornadaOver6h.value = 60
  intrajornada4to6h.value = 15
  minDsrHours.value = 24
  legalSourceUrl.value = ''
  notes.value = ''
  isActive.value = true
}

async function loadRegimes(): Promise<void> {
  const token = state.token
  if (!token) {
    return
  }

  loading.value = true
  error.value = ''
  try {
    regimes.value = await listWorkRegimes(token)
  } catch {
    error.value = 'Não foi possível carregar os regimes de trabalho.'
  } finally {
    loading.value = false
  }
}

function cycleLabel(regime: WorkRegime): string {
  if (regime.work_days === 1 && regime.off_days === 1) {
    return `Ciclo de ${regime.max_daily_hours}h de trabalho · ${regime.min_intershift_hours}h de descanso (1 dia de plantão · 1 dia de folga)`
  }

  const workDays = `${regime.work_days} dia${regime.work_days === 1 ? '' : 's'} de trabalho`
  const offDays = `${regime.off_days} dia${regime.off_days === 1 ? '' : 's'} de descanso`
  return `${workDays} · ${offDays}`
}

function startEdit(regime: WorkRegime): void {
  editingId.value = regime.id
  name.value = regime.name
  workDays.value = regime.work_days
  offDays.value = regime.off_days
  maxDailyHours.value = regime.max_daily_hours
  maxWeeklyHours.value = regime.max_weekly_hours
  minIntershiftHours.value = regime.min_intershift_hours
  intrajornadaOver6h.value = regime.min_intrajornada_minutes_over_6h
  intrajornada4to6h.value = regime.min_intrajornada_minutes_4h_to_6h
  minDsrHours.value = regime.min_dsr_hours
  legalSourceUrl.value = regime.legal_source_url ?? ''
  notes.value = regime.notes ?? ''
  isActive.value = regime.is_active
}

function buildPayload(): WorkRegimePayload {
  return {
    name: name.value,
    work_days: Number(workDays.value),
    off_days: Number(offDays.value),
    max_daily_hours: String(maxDailyHours.value),
    max_weekly_hours: String(maxWeeklyHours.value),
    min_intershift_hours: Number(minIntershiftHours.value),
    min_intrajornada_minutes_over_6h: Number(intrajornadaOver6h.value),
    min_intrajornada_minutes_4h_to_6h: Number(intrajornada4to6h.value),
    min_dsr_hours: Number(minDsrHours.value),
    legal_source_url: legalSourceUrl.value.trim() || null,
    notes: notes.value.trim() || null,
    is_active: isActive.value,
  }
}

async function submit(): Promise<void> {
  const token = state.token
  if (!token) {
    return
  }

  error.value = ''
  success.value = ''
  saving.value = true
  try {
    if (editingId.value) {
      await updateWorkRegime(token, editingId.value, buildPayload())
      success.value = 'Regime atualizado com sucesso.'
    } else {
      await createWorkRegime(token, buildPayload())
      success.value = 'Regime criado com sucesso.'
    }
    resetForm()
    await loadRegimes()
  } catch (err) {
    if (err instanceof ApiError && err.status === 409) {
      error.value = 'Já existe um regime com esse nome nesta empresa.'
    } else if (err instanceof ApiError && err.status === 422) {
      error.value = 'Confira os parâmetros informados.'
    } else {
      error.value = 'Não foi possível salvar o regime de trabalho.'
    }
  } finally {
    saving.value = false
  }
}

async function toggleActive(regime: WorkRegime): Promise<void> {
  const token = state.token
  if (!token) {
    return
  }

  error.value = ''
  success.value = ''
  try {
    await updateWorkRegime(token, regime.id, { is_active: !regime.is_active })
    await loadRegimes()
    success.value = regime.is_active ? 'Regime desativado.' : 'Regime reativado.'
  } catch {
    error.value = 'Não foi possível alterar o status do regime.'
  }
}

onMounted(loadRegimes)
</script>

<template>
  <div class="space-y-6">
    <div>
      <h2 class="text-2xl font-semibold">Regimes de Trabalho</h2>
      <p class="mt-1 text-slate-300">
        Parâmetros de jornada usados nas escalas. A empresa já começa com 5x2, 6x1 e 12x36.
      </p>
    </div>

    <p
      v-if="error"
      class="rounded-lg border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-sm text-rose-200"
      role="alert"
    >
      {{ error }}
    </p>
    <p
      v-if="success"
      class="rounded-lg border border-emerald-500/40 bg-emerald-500/10 px-4 py-3 text-sm text-emerald-200"
    >
      {{ success }}
    </p>

    <p v-if="loading" class="text-sm text-slate-400">Carregando...</p>

    <div v-else class="grid gap-6 lg:grid-cols-[1.2fr_1fr]">
      <section class="space-y-3">
        <article
          v-for="regime in regimes"
          :key="regime.id"
          class="rounded-2xl border border-slate-800 bg-slate-900/60 p-5"
        >
          <div class="flex flex-wrap items-start justify-between gap-3">
            <div>
              <h3 class="text-lg font-semibold">{{ regime.name }}</h3>
              <p class="text-sm text-slate-400">{{ cycleLabel(regime) }}</p>
            </div>
            <span
              class="rounded-full px-3 py-1 text-xs font-semibold"
              :class="
                regime.is_active
                  ? 'bg-emerald-500/15 text-emerald-300'
                  : 'bg-slate-700/60 text-slate-300'
              "
            >
              {{ regime.is_active ? 'Ativo' : 'Inativo' }}
            </span>
          </div>

          <dl class="mt-4 grid grid-cols-2 gap-x-4 gap-y-2 text-sm sm:grid-cols-3">
            <div>
              <dt class="text-slate-400">Horas diárias</dt>
              <dd>{{ regime.max_daily_hours }}h</dd>
            </div>
            <div>
              <dt class="text-slate-400">Horas semanais</dt>
              <dd>{{ regime.max_weekly_hours }}h</dd>
            </div>
            <div>
              <dt class="text-slate-400">Interjornada</dt>
              <dd>{{ regime.min_intershift_hours }}h</dd>
            </div>
            <div>
              <dt class="text-slate-400">Intrajornada &gt; 6h</dt>
              <dd>{{ regime.min_intrajornada_minutes_over_6h }} min</dd>
            </div>
            <div>
              <dt class="text-slate-400">Intrajornada 4h–6h</dt>
              <dd>{{ regime.min_intrajornada_minutes_4h_to_6h }} min</dd>
            </div>
            <div>
              <dt class="text-slate-400">DSR mínimo</dt>
              <dd>{{ regime.min_dsr_hours }}h</dd>
            </div>
          </dl>

          <p v-if="regime.notes" class="mt-3 text-sm text-slate-400">{{ regime.notes }}</p>

          <div class="mt-4 flex flex-wrap gap-3">
            <button
              type="button"
              class="rounded-lg border border-slate-700 px-3 py-1.5 text-sm text-slate-200 transition hover:bg-slate-800"
              @click="startEdit(regime)"
            >
              Editar
            </button>
            <button
              type="button"
              class="rounded-lg border border-slate-700 px-3 py-1.5 text-sm transition hover:bg-slate-800"
              :class="regime.is_active ? 'text-rose-300' : 'text-emerald-300'"
              @click="toggleActive(regime)"
            >
              {{ regime.is_active ? 'Desativar' : 'Reativar' }}
            </button>
            <a
              v-if="safeHttpUrl(regime.legal_source_url)"
              :href="safeHttpUrl(regime.legal_source_url) ?? undefined"
              target="_blank"
              rel="noopener noreferrer"
              class="rounded-lg px-3 py-1.5 text-sm text-sky-300 transition hover:text-sky-200"
            >
              Fonte legal ↗
            </a>
          </div>
        </article>
      </section>

      <section class="rounded-2xl border border-slate-800 bg-slate-900/60 p-6">
        <h3 class="text-lg font-semibold">
          {{ editingId ? 'Editar regime' : 'Novo regime' }}
        </h3>
        <form class="mt-4 space-y-3" @submit.prevent="submit">
          <div>
            <label for="regime-name" class="mb-1 block text-sm text-slate-300">Nome</label>
            <input
              id="regime-name"
              v-model="name"
              type="text"
              required
              placeholder="Ex.: 4x3"
              class="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100 outline-none focus:border-sky-500"
            />
          </div>

          <div class="grid grid-cols-2 gap-3">
            <div>
              <label for="regime-work-days" class="mb-1 block text-sm text-slate-300">
                Dias de trabalho
              </label>
              <input
                id="regime-work-days"
                v-model.number="workDays"
                type="number"
                min="1"
                max="31"
                required
                class="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100 outline-none focus:border-sky-500"
              />
            </div>
            <div>
              <label for="regime-off-days" class="mb-1 block text-sm text-slate-300">
                Dias de descanso
              </label>
              <input
                id="regime-off-days"
                v-model.number="offDays"
                type="number"
                min="0"
                max="31"
                required
                class="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100 outline-none focus:border-sky-500"
              />
            </div>
            <div>
              <label for="regime-daily-hours" class="mb-1 block text-sm text-slate-300">
                Horas diárias
              </label>
              <input
                id="regime-daily-hours"
                v-model="maxDailyHours"
                type="number"
                step="0.01"
                min="0.01"
                max="24"
                required
                class="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100 outline-none focus:border-sky-500"
              />
            </div>
            <div>
              <label for="regime-weekly-hours" class="mb-1 block text-sm text-slate-300">
                Horas semanais
              </label>
              <input
                id="regime-weekly-hours"
                v-model="maxWeeklyHours"
                type="number"
                step="0.01"
                min="0.01"
                max="99.99"
                required
                class="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100 outline-none focus:border-sky-500"
              />
            </div>
            <div>
              <label for="regime-intershift" class="mb-1 block text-sm text-slate-300">
                Interjornada (h)
              </label>
              <input
                id="regime-intershift"
                v-model.number="minIntershiftHours"
                type="number"
                min="0"
                max="168"
                required
                class="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100 outline-none focus:border-sky-500"
              />
            </div>
            <div>
              <label for="regime-dsr" class="mb-1 block text-sm text-slate-300">
                DSR mínimo (h)
              </label>
              <input
                id="regime-dsr"
                v-model.number="minDsrHours"
                type="number"
                min="0"
                max="168"
                required
                class="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100 outline-none focus:border-sky-500"
              />
            </div>
            <div>
              <label for="regime-intra-6" class="mb-1 block text-sm text-slate-300">
                Intrajornada &gt; 6h (min)
              </label>
              <input
                id="regime-intra-6"
                v-model.number="intrajornadaOver6h"
                type="number"
                min="0"
                max="1440"
                required
                class="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100 outline-none focus:border-sky-500"
              />
            </div>
            <div>
              <label for="regime-intra-4-6" class="mb-1 block text-sm text-slate-300">
                Intrajornada 4h–6h (min)
              </label>
              <input
                id="regime-intra-4-6"
                v-model.number="intrajornada4to6h"
                type="number"
                min="0"
                max="1440"
                required
                class="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100 outline-none focus:border-sky-500"
              />
            </div>
          </div>

          <div>
            <label for="regime-source" class="mb-1 block text-sm text-slate-300">
              Fonte legal (opcional)
            </label>
            <input
              id="regime-source"
              v-model="legalSourceUrl"
              type="url"
              placeholder="https://www.planalto.gov.br/..."
              class="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100 outline-none focus:border-sky-500"
            />
            <p class="mt-1 text-xs text-slate-500">Apenas links http(s) absolutos são aceitos.</p>
          </div>

          <div>
            <label for="regime-notes" class="mb-1 block text-sm text-slate-300">
              Observações (opcional)
            </label>
            <textarea
              id="regime-notes"
              v-model="notes"
              rows="2"
              class="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100 outline-none focus:border-sky-500"
            />
          </div>

          <label class="flex items-center gap-2 text-sm text-slate-300">
            <input v-model="isActive" type="checkbox" class="h-4 w-4 rounded border-slate-700" />
            Regime ativo
          </label>

          <div class="flex gap-3">
            <button
              type="submit"
              :disabled="saving"
              class="flex-1 rounded-lg bg-sky-500 px-4 py-2 font-semibold text-slate-950 transition hover:bg-sky-400 disabled:cursor-not-allowed disabled:opacity-60"
            >
              {{ saving ? 'Salvando...' : editingId ? 'Salvar alterações' : 'Criar regime' }}
            </button>
            <button
              v-if="editingId"
              type="button"
              class="rounded-lg border border-slate-700 px-4 py-2 text-sm text-slate-200 transition hover:bg-slate-800"
              @click="resetForm"
            >
              Cancelar
            </button>
          </div>
        </form>
      </section>
    </div>
  </div>
</template>
