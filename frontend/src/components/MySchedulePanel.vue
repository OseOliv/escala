<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'

import { ApiError } from '../api/client'
import {
  downloadMyScheduleIcs,
  getMySchedule,
  listMySchedulePeriods,
  type MyAssignment,
  type MySchedule,
  type MySchedulePeriod,
} from '../api/mySchedule'
import { useAuth } from '../stores/auth'

const { state } = useAuth()

const monthNames = [
  'Janeiro',
  'Fevereiro',
  'Março',
  'Abril',
  'Maio',
  'Junho',
  'Julho',
  'Agosto',
  'Setembro',
  'Outubro',
  'Novembro',
  'Dezembro',
]
const weekdayFormatter = new Intl.DateTimeFormat('pt-BR', { weekday: 'short' })
const dayFormatter = new Intl.DateTimeFormat('pt-BR', { day: '2-digit' })
const monthShortFormatter = new Intl.DateTimeFormat('pt-BR', { month: 'short' })
const longDateFormatter = new Intl.DateTimeFormat('pt-BR', {
  weekday: 'long',
  day: '2-digit',
  month: 'long',
})
const timeFormatter = new Intl.DateTimeFormat('pt-BR', {
  hour: '2-digit',
  minute: '2-digit',
})

const periods = ref<MySchedulePeriod[]>([])
const selectedKey = ref('')
const detail = ref<MySchedule | null>(null)
const loading = ref(true)
const loadingDetail = ref(false)
const error = ref('')
const noProfile = ref(false)
const viewMode = ref<'weekly' | 'monthly'>('weekly')
const exporting = ref(false)
const weekStart = ref(new Date())

const weekDays = computed(() =>
  Array.from({ length: 7 }, (_, index) => {
    const day = new Date(weekStart.value)
    day.setDate(day.getDate() + index)
    return day
  }),
)

const firstWeekStart = computed(() => {
  if (!detail.value) {
    return weekStart.value
  }
  return startOfWeekMonday(
    new Date(detail.value.schedule.year, detail.value.schedule.month - 1, 1),
  )
})
const lastWeekStart = computed(() => {
  if (!detail.value) {
    return weekStart.value
  }
  return startOfWeekMonday(
    new Date(detail.value.schedule.year, detail.value.schedule.month, 0),
  )
})
const canPreviousWeek = computed(() => weekStart.value > firstWeekStart.value)
const canNextWeek = computed(() => weekStart.value < lastWeekStart.value)
const weekRangeLabel = computed(() => {
  const first = weekDays.value[0]
  const last = weekDays.value[6]
  return `${dayFormatter.format(first)}–${dayFormatter.format(last)} ${monthShortFormatter.format(last)}`
})

const monthlyDays = computed(() => {
  const grouped = new Map<string, { date: Date; assignments: MyAssignment[] }>()
  for (const assignment of detail.value?.assignments ?? []) {
    const date = new Date(assignment.start_at)
    const key = formatDateKey(date)
    const entry = grouped.get(key)
    if (entry) {
      entry.assignments.push(assignment)
    } else {
      grouped.set(key, { date, assignments: [assignment] })
    }
  }
  return [...grouped.values()].sort(
    (left, right) => left.date.getTime() - right.date.getTime(),
  )
})

const selectedPeriodLabel = computed(() => {
  if (!detail.value) {
    return ''
  }
  return `${monthNames[detail.value.schedule.month - 1]} de ${detail.value.schedule.year}`
})

function startOfWeekMonday(date: Date): Date {
  const copy = new Date(date.getFullYear(), date.getMonth(), date.getDate())
  const diff = (copy.getDay() + 6) % 7
  copy.setDate(copy.getDate() - diff)
  return copy
}

function formatDateKey(date: Date): string {
  const monthPart = String(date.getMonth() + 1).padStart(2, '0')
  const dayPart = String(date.getDate()).padStart(2, '0')
  return `${date.getFullYear()}-${monthPart}-${dayPart}`
}

function periodKey(period: MySchedulePeriod): string {
  return `${period.year}-${period.month}`
}

function periodLabel(period: MySchedulePeriod): string {
  return `${monthNames[period.month - 1]} de ${period.year}`
}

function formatTime(value: string): string {
  return timeFormatter.format(new Date(value))
}

function formatDateLong(date: Date): string {
  return longDateFormatter.format(date)
}

function formatTotalHours(minutes: number): string {
  return `${Math.floor(minutes / 60)}h${String(minutes % 60).padStart(2, '0')}`
}

function assignmentsForDate(date: Date): MyAssignment[] {
  const key = formatDateKey(date)
  return (detail.value?.assignments ?? []).filter(
    (assignment) => formatDateKey(new Date(assignment.start_at)) === key,
  )
}

function resetWeek(): void {
  if (!detail.value) {
    return
  }
  weekStart.value = startOfWeekMonday(
    new Date(detail.value.schedule.year, detail.value.schedule.month - 1, 1),
  )
}

function handleProfileError(err: unknown): boolean {
  if (
    err instanceof ApiError &&
    err.status === 404 &&
    err.message === 'Employee profile not linked to this user'
  ) {
    noProfile.value = true
    return true
  }
  return false
}

async function loadDetail(): Promise<void> {
  const token = state.token
  if (!token || !selectedKey.value) {
    return
  }
  const [year, month] = selectedKey.value.split('-').map(Number)
  loadingDetail.value = true
  error.value = ''
  try {
    detail.value = await getMySchedule(token, year, month)
    resetWeek()
  } catch (err) {
    detail.value = null
    if (handleProfileError(err)) {
      return
    }
    if (err instanceof ApiError && err.status === 404) {
      error.value = ''
    } else {
      error.value = 'Não foi possível carregar sua escala.'
    }
  } finally {
    loadingDetail.value = false
  }
}

async function loadPeriods(): Promise<void> {
  const token = state.token
  if (!token) {
    return
  }
  loading.value = true
  noProfile.value = false
  error.value = ''
  try {
    periods.value = await listMySchedulePeriods(token)
    if (periods.value.length === 0) {
      detail.value = null
      return
    }
    selectedKey.value = periodKey(periods.value[0])
    await loadDetail()
  } catch (err) {
    if (handleProfileError(err)) {
      return
    }
    error.value = 'Não foi possível carregar seus períodos publicados.'
  } finally {
    loading.value = false
  }
}

async function exportCalendar(): Promise<void> {
  const token = state.token
  if (!token || !detail.value) {
    return
  }
  exporting.value = true
  error.value = ''
  try {
    const blob = await downloadMyScheduleIcs(
      token,
      detail.value.schedule.year,
      detail.value.schedule.month,
    )
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = `escala-${detail.value.schedule.year}-${String(
      detail.value.schedule.month,
    ).padStart(2, '0')}.ics`
    document.body.appendChild(link)
    link.click()
    link.remove()
    URL.revokeObjectURL(url)
  } catch {
    error.value = 'Não foi possível exportar o calendário.'
  } finally {
    exporting.value = false
  }
}

function previousWeek(): void {
  if (!canPreviousWeek.value) {
    return
  }
  const next = new Date(weekStart.value)
  next.setDate(next.getDate() - 7)
  weekStart.value = next
}

function nextWeek(): void {
  if (!canNextWeek.value) {
    return
  }
  const next = new Date(weekStart.value)
  next.setDate(next.getDate() + 7)
  weekStart.value = next
}

onMounted(loadPeriods)
</script>

<template>
  <div class="space-y-6">
    <div>
      <h2 class="text-2xl font-semibold">Minha Escala</h2>
      <p class="mt-1 max-w-2xl text-slate-300">
        Consulte seus turnos publicados, intervalos, folgas e exporte o calendário para o seu
        celular.
      </p>
    </div>

    <p v-if="loading" class="text-sm text-slate-400">Carregando sua escala...</p>

    <section
      v-else-if="noProfile"
      class="rounded-2xl border border-amber-500/40 bg-amber-500/10 p-6"
    >
      <h3 class="text-lg font-semibold text-amber-200">Perfil de colaborador não vinculado</h3>
      <p class="mt-2 text-sm text-amber-100">
        Seu usuário ainda não está vinculado a um colaborador nesta empresa. Procure o RH para
        regularizar o acesso e visualizar sua escala.
      </p>
    </section>

    <section
      v-else-if="periods.length === 0"
      class="rounded-2xl border border-slate-800 bg-slate-900/60 p-6"
    >
      <h3 class="text-lg font-semibold">
        {{ error ? 'Não foi possível carregar seus períodos' : 'Nenhuma escala publicada' }}
      </h3>
      <p class="mt-2 text-sm text-slate-400">
        {{
          error ||
          'Quando o RH publicar uma escala com seus turnos, ela aparecerá aqui.'
        }}
      </p>
    </section>

    <template v-else>
      <section class="rounded-2xl border border-slate-800 bg-slate-900/60 p-4 sm:p-5">
        <div class="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
          <div class="w-full sm:max-w-64">
            <label for="my-schedule-period" class="mb-1 block text-xs text-slate-400">
              Período publicado
            </label>
            <select
              id="my-schedule-period"
              v-model="selectedKey"
              class="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100 outline-none focus:border-sky-500"
              @change="loadDetail"
            >
              <option v-for="period in periods" :key="periodKey(period)" :value="periodKey(period)">
                {{ periodLabel(period) }}
              </option>
            </select>
          </div>
          <button
            type="button"
            class="rounded-lg bg-sky-500 px-4 py-2 text-sm font-semibold text-slate-950 transition hover:bg-sky-400 disabled:opacity-60"
            :disabled="exporting || !detail"
            @click="exportCalendar"
          >
            {{ exporting ? 'Exportando...' : 'Exportar calendário (.ics)' }}
          </button>
        </div>
      </section>

      <p
        v-if="error"
        class="rounded-lg border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-sm text-rose-200"
        role="alert"
      >
        {{ error }}
      </p>

      <p v-if="loadingDetail" class="text-sm text-slate-400">Carregando período...</p>

      <template v-else-if="detail">
        <section class="rounded-2xl border border-slate-800 bg-slate-900/60 p-6">
          <div class="flex flex-col gap-2 sm:flex-row sm:items-start sm:justify-between">
            <div>
              <h3 class="text-xl font-semibold">{{ detail.employee.employee_name }}</h3>
              <p class="mt-1 text-sm text-slate-400">
                {{
                  [detail.employee.department_name, detail.employee.job_role_name]
                    .filter(Boolean)
                    .join(' · ') || 'Sem departamento/cargo informado'
                }}
              </p>
              <p class="text-sm text-slate-400">
                Regime: {{ detail.employee.work_regime_name ?? 'Não informado' }}
              </p>
            </div>
            <div class="sm:text-right">
              <p class="text-sm font-medium text-slate-200">{{ selectedPeriodLabel }}</p>
              <p class="text-xs text-slate-400">{{ detail.schedule.name ?? 'Escala publicada' }}</p>
            </div>
          </div>

          <div class="mt-5 grid grid-cols-3 gap-3">
            <div class="rounded-xl border border-slate-800 bg-slate-950/50 p-3 text-center">
              <p class="text-2xl font-semibold text-sky-300">
                {{ detail.summary.work_shifts_count }}
              </p>
              <p class="text-xs text-slate-400">
                {{ detail.summary.work_shifts_count === 1 ? 'turno' : 'turnos' }}
              </p>
            </div>
            <div class="rounded-xl border border-slate-800 bg-slate-950/50 p-3 text-center">
              <p class="text-2xl font-semibold text-emerald-300">
                {{ formatTotalHours(detail.summary.total_worked_minutes) }}
              </p>
              <p class="text-xs text-slate-400">trabalhadas</p>
            </div>
            <div class="rounded-xl border border-slate-800 bg-slate-950/50 p-3 text-center">
              <p class="text-2xl font-semibold text-amber-300">
                {{ detail.summary.day_off_count }}
              </p>
              <p class="text-xs text-slate-400">
                {{ detail.summary.day_off_count === 1 ? 'folga' : 'folgas' }}
              </p>
            </div>
          </div>
        </section>

        <div class="flex flex-wrap items-center justify-between gap-3">
          <div class="flex rounded-xl border border-slate-700 bg-slate-900/60 p-1">
            <button
              type="button"
              class="rounded-lg px-3 py-1.5 text-sm transition"
              :class="
                viewMode === 'weekly'
                  ? 'bg-sky-500 font-semibold text-slate-950'
                  : 'text-slate-300 hover:bg-slate-800'
              "
              @click="viewMode = 'weekly'"
            >
              Semanal
            </button>
            <button
              type="button"
              class="rounded-lg px-3 py-1.5 text-sm transition"
              :class="
                viewMode === 'monthly'
                  ? 'bg-sky-500 font-semibold text-slate-950'
                  : 'text-slate-300 hover:bg-slate-800'
              "
              @click="viewMode = 'monthly'"
            >
              Mensal
            </button>
          </div>

          <div v-if="viewMode === 'weekly'" class="flex items-center gap-2">
            <button
              type="button"
              class="rounded-lg border border-slate-700 px-3 py-1.5 text-sm text-slate-200 transition hover:bg-slate-800 disabled:opacity-40"
              :disabled="!canPreviousWeek"
              @click="previousWeek"
            >
              ←
            </button>
            <span class="text-sm text-slate-400">{{ weekRangeLabel }}</span>
            <button
              type="button"
              class="rounded-lg border border-slate-700 px-3 py-1.5 text-sm text-slate-200 transition hover:bg-slate-800 disabled:opacity-40"
              :disabled="!canNextWeek"
              @click="nextWeek"
            >
              →
            </button>
          </div>
        </div>

        <section v-if="viewMode === 'weekly'" class="grid gap-3 md:grid-cols-7">
          <article
            v-for="day in weekDays"
            :key="formatDateKey(day)"
            class="rounded-xl border border-slate-800 bg-slate-900/60 p-3"
          >
            <div class="flex items-baseline justify-between gap-2 md:block">
              <p class="text-xs font-medium uppercase text-slate-400">
                {{ weekdayFormatter.format(day) }}
              </p>
              <p class="text-lg font-semibold">{{ dayFormatter.format(day) }}</p>
            </div>
            <div class="mt-2 space-y-2">
              <p v-if="assignmentsForDate(day).length === 0" class="text-xs text-slate-500">
                Sem turno
              </p>
              <article
                v-for="assignment in assignmentsForDate(day)"
                :key="assignment.id"
                class="rounded-lg border p-2 text-xs"
                :class="
                  assignment.is_day_off
                    ? 'border-amber-500/40 bg-amber-500/10 text-amber-100'
                    : 'border-sky-500/40 bg-sky-500/10 text-sky-100'
                "
              >
                <p v-if="assignment.is_day_off" class="font-semibold">Folga (DSR)</p>
                <template v-else>
                  <p><span class="opacity-70">Entrada</span> {{ formatTime(assignment.start_at) }}</p>
                  <p><span class="opacity-70">Saída</span> {{ formatTime(assignment.end_at) }}</p>
                  <p class="mt-1 opacity-80">Intervalo: {{ assignment.break_minutes }} min</p>
                </template>
                <p v-if="assignment.notes" class="mt-1 opacity-80">{{ assignment.notes }}</p>
              </article>
            </div>
          </article>
        </section>

        <section v-else class="space-y-3">
          <p v-if="monthlyDays.length === 0" class="text-sm text-slate-400">
            Nenhum turno publicado neste mês.
          </p>
          <article
            v-for="entry in monthlyDays"
            :key="formatDateKey(entry.date)"
            class="rounded-xl border border-slate-800 bg-slate-900/60 p-4"
          >
            <h3 class="text-sm font-semibold text-slate-200">
              {{ formatDateLong(entry.date) }}
            </h3>
            <div class="mt-3 grid gap-2 sm:grid-cols-2">
              <div
                v-for="assignment in entry.assignments"
                :key="assignment.id"
                class="rounded-lg border p-3 text-sm"
                :class="
                  assignment.is_day_off
                    ? 'border-amber-500/40 bg-amber-500/10 text-amber-100'
                    : 'border-sky-500/40 bg-sky-500/10 text-sky-100'
                "
              >
                <p v-if="assignment.is_day_off" class="font-semibold">Folga (DSR)</p>
                <template v-else>
                  <p>
                    <span class="opacity-70">Entrada</span>
                    {{ formatTime(assignment.start_at) }}
                    <span class="mx-1 opacity-50">·</span>
                    <span class="opacity-70">Saída</span>
                    {{ formatTime(assignment.end_at) }}
                  </p>
                  <p class="mt-1 opacity-80">Intervalo: {{ assignment.break_minutes }} min</p>
                </template>
                <p v-if="assignment.notes" class="mt-1 opacity-80">{{ assignment.notes }}</p>
              </div>
            </div>
          </article>
        </section>
      </template>

      <section
        v-else-if="!loadingDetail"
        class="rounded-2xl border border-slate-800 bg-slate-900/60 p-6"
      >
        <h3 class="text-lg font-semibold">Nenhuma escala publicada para este período</h3>
        <p class="mt-2 text-sm text-slate-400">
          Selecione outro período ou aguarde a publicação do RH.
        </p>
      </section>
    </template>
  </div>
</template>
