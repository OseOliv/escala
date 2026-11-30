<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'

import { ApiError } from '../api/client'
import { listEmployees, type Employee } from '../api/employees'
import {
  createAssignment,
  createSchedule,
  deleteAssignment,
  generateSchedule,
  getSchedule,
  listSchedules,
  publishSchedule,
  updateAssignment,
  type RuleViolation,
  type Schedule,
  type ScheduleDetail,
  type ScheduleValidationError,
  type ShiftAssignment,
  type ShiftTemplate,
} from '../api/schedules'
import { useAuth } from '../stores/auth'
import ViolationList from './ViolationList.vue'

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
const monthOptions = monthNames.map((label, index) => ({ value: index + 1, label }))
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
const dateTimeFormatter = new Intl.DateTimeFormat('pt-BR', {
  dateStyle: 'short',
  timeStyle: 'short',
})

const now = new Date()
const year = ref(now.getFullYear())
const month = ref(now.getMonth() + 1)
const schedules = ref<Schedule[]>([])
const selectedScheduleId = ref('')
const detail = ref<ScheduleDetail | null>(null)
const employees = ref<Employee[]>([])
const loading = ref(true)
const saving = ref(false)
const error = ref('')
const success = ref('')
const violations = ref<RuleViolation[]>([])
const generatorOpen = ref(false)
const generating = ref(false)
const generationError = ref('')
const generatorTemplates = ref<ShiftTemplate[]>([
  {
    name: 'Manhã',
    start_time: '08:00',
    end_time: '17:00',
    break_minutes: 60,
    min_headcount: 1,
  },
])
const replaceExisting = ref(true)
const includeDayOffs = ref(true)

const weekStart = ref(startOfWeekMonday(new Date(year.value, month.value - 1, 1)))

const panelOpen = ref(false)
const selectedEmployee = ref<Employee | null>(null)
const selectedDate = ref<Date | null>(null)
const editingAssignment = ref<ShiftAssignment | null>(null)
const startTime = ref('08:00')
const endTime = ref('17:00')
const breakMinutes = ref(60)
const isDayOff = ref(false)
const notes = ref('')
const force = ref(false)

const loadedYear = computed(() => detail.value?.year ?? year.value)
const loadedMonth = computed(() => detail.value?.month ?? month.value)
const monthLabel = computed(() => monthNames[loadedMonth.value - 1])
const activeEmployees = computed(() => employees.value.filter((employee) => employee.is_active))
const isPublished = computed(() => detail.value?.status === 'PUBLISHED')

const firstWeekStart = computed(() =>
  startOfWeekMonday(new Date(loadedYear.value, loadedMonth.value - 1, 1)),
)
const lastWeekStart = computed(() =>
  startOfWeekMonday(new Date(loadedYear.value, loadedMonth.value, 0)),
)
const canPreviousWeek = computed(() => weekStart.value > firstWeekStart.value)
const canNextWeek = computed(() => weekStart.value < lastWeekStart.value)
const weekDays = computed(() =>
  Array.from({ length: 7 }, (_, index) => {
    const day = new Date(weekStart.value)
    day.setDate(day.getDate() + index)
    return day
  }),
)
const weekRangeLabel = computed(() => {
  const first = weekDays.value[0]
  const last = weekDays.value[6]
  return `${dayFormatter.format(first)}–${dayFormatter.format(last)} ${monthShortFormatter.format(last)}`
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

function dateKeyOfAssignment(assignment: ShiftAssignment): string {
  return formatDateKey(new Date(assignment.start_at))
}

function assignmentsFor(employeeId: string, date: Date): ShiftAssignment[] {
  const key = formatDateKey(date)
  return (detail.value?.assignments ?? [])
    .filter(
      (assignment) =>
        assignment.employee_id === employeeId && dateKeyOfAssignment(assignment) === key,
    )
    .sort((left, right) => left.start_at.localeCompare(right.start_at))
}

function formatTime(value: string): string {
  return timeFormatter.format(new Date(value))
}

function formatDateTime(value: string | null): string {
  return value ? dateTimeFormatter.format(new Date(value)) : ''
}

function formatDateLong(date: Date): string {
  return longDateFormatter.format(date)
}

function timeInputValue(value: string): string {
  const date = new Date(value)
  return `${String(date.getHours()).padStart(2, '0')}:${String(date.getMinutes()).padStart(2, '0')}`
}

function buildDateTime(date: Date, time: string): Date {
  const [hours, minutes] = time.split(':').map(Number)
  return new Date(date.getFullYear(), date.getMonth(), date.getDate(), hours, minutes)
}

function toLocalIso(date: Date): string {
  const pad = (value: number): string => String(value).padStart(2, '0')
  const offsetMinutes = -date.getTimezoneOffset()
  const sign = offsetMinutes >= 0 ? '+' : '-'
  const absoluteOffset = Math.abs(offsetMinutes)
  return [
    `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`,
    `T${pad(date.getHours())}:${pad(date.getMinutes())}:00`,
    `${sign}${pad(Math.floor(absoluteOffset / 60))}:${pad(absoluteOffset % 60)}`,
  ].join('')
}

function isCurrentMonth(date: Date): boolean {
  return date.getMonth() === loadedMonth.value - 1
}

function isWeekend(date: Date): boolean {
  return date.getDay() === 0 || date.getDay() === 6
}

function resetWeek(): void {
  weekStart.value = firstWeekStart.value
}

function selectScheduleForPeriod(): void {
  const found = schedules.value.find(
    (schedule) => schedule.year === year.value && schedule.month === month.value,
  )
  selectedScheduleId.value = found?.id ?? ''
  detail.value = null
  resetWeek()
}

function extractViolations(err: unknown): boolean {
  if (!(err instanceof ApiError)) {
    return false
  }
  const payload = err.payload as Partial<ScheduleValidationError> | null
  if (!payload || !Array.isArray(payload.violations)) {
    return false
  }
  violations.value = payload.violations
  error.value = payload.message || err.message
  return true
}

function handleError(err: unknown, fallback: string): void {
  if (extractViolations(err)) {
    return
  }
  error.value = err instanceof ApiError && err.message ? err.message : fallback
}

async function loadDetail(): Promise<void> {
  const token = state.token
  if (!token) {
    return
  }
  if (!selectedScheduleId.value) {
    detail.value = null
    return
  }
  detail.value = await getSchedule(token, selectedScheduleId.value)
}

async function loadInitial(): Promise<void> {
  const token = state.token
  if (!token) {
    return
  }

  loading.value = true
  error.value = ''
  try {
    const [employeeList, scheduleList] = await Promise.all([
      listEmployees(token),
      listSchedules(token),
    ])
    employees.value = employeeList
    schedules.value = scheduleList
    selectScheduleForPeriod()
    await loadDetail()
  } catch {
    error.value = 'Não foi possível carregar as escalas.'
  } finally {
    loading.value = false
  }
}

async function openPeriod(): Promise<void> {
  const token = state.token
  if (!token) {
    return
  }
  error.value = ''
  success.value = ''
  violations.value = []
  try {
    schedules.value = await listSchedules(token)
    selectScheduleForPeriod()
    await loadDetail()
    if (!selectedScheduleId.value) {
      success.value = `Nenhuma escala em ${monthLabel.value} de ${year.value}.`
    }
  } catch {
    error.value = 'Não foi possível abrir o período selecionado.'
  }
}

async function createForPeriod(): Promise<void> {
  const token = state.token
  if (!token) {
    return
  }
  saving.value = true
  error.value = ''
  success.value = ''
  violations.value = []
  try {
    const created = await createSchedule(token, {
      year: year.value,
      month: month.value,
      name: `Escala de ${monthLabel.value} de ${year.value}`,
    })
    schedules.value = await listSchedules(token)
    selectedScheduleId.value = created.id
    resetWeek()
    await loadDetail()
    success.value = 'Escala criada como rascunho.'
  } catch (err) {
    if (err instanceof ApiError && err.status === 409) {
      error.value = 'Já existe uma escala para esse mês e ano.'
      await openPeriod()
    } else {
      handleError(err, 'Não foi possível criar a escala.')
    }
  } finally {
    saving.value = false
  }
}

async function publish(): Promise<void> {
  const token = state.token
  if (!token || !detail.value) {
    return
  }
  saving.value = true
  error.value = ''
  success.value = ''
  violations.value = []
  try {
    await publishSchedule(token, detail.value.id)
    await loadDetail()
    success.value = 'Escala publicada com sucesso.'
  } catch (err) {
    handleError(err, 'Não foi possível publicar a escala.')
  } finally {
    saving.value = false
  }
}

function openCell(employee: Employee, date: Date, assignment?: ShiftAssignment): void {
  selectedEmployee.value = employee
  selectedDate.value = date
  editingAssignment.value = assignment ?? null
  error.value = ''
  success.value = ''
  violations.value = []
  force.value = false
  notes.value = assignment?.notes ?? ''
  isDayOff.value = assignment?.is_day_off ?? false
  breakMinutes.value = assignment?.break_minutes ?? 60
  if (assignment) {
    startTime.value = timeInputValue(assignment.start_at)
    endTime.value = timeInputValue(assignment.end_at)
  } else {
    startTime.value = '08:00'
    endTime.value = '17:00'
  }
  panelOpen.value = true
}

function closePanel(): void {
  panelOpen.value = false
  selectedEmployee.value = null
  selectedDate.value = null
  editingAssignment.value = null
  violations.value = []
}

async function submitAssignment(): Promise<void> {
  const token = state.token
  if (!token || !detail.value || !selectedEmployee.value || !selectedDate.value) {
    return
  }
  if (!isDayOff.value && (!startTime.value || !endTime.value)) {
    error.value = 'Informe o horário de início e de fim do turno.'
    return
  }

  saving.value = true
  error.value = ''
  success.value = ''
  violations.value = []

  const assignmentStart = isDayOff.value
    ? buildDateTime(selectedDate.value, '00:00')
    : buildDateTime(selectedDate.value, startTime.value)
  let assignmentEnd = isDayOff.value
    ? buildDateTime(selectedDate.value, '23:59')
    : buildDateTime(selectedDate.value, endTime.value)
  if (assignmentEnd.getTime() <= assignmentStart.getTime()) {
    assignmentEnd = new Date(assignmentEnd.getTime() + 24 * 60 * 60 * 1000)
  }

  const payload = {
    employee_id: selectedEmployee.value.id,
    start_at: toLocalIso(assignmentStart),
    end_at: toLocalIso(assignmentEnd),
    break_minutes: isDayOff.value ? 0 : Number(breakMinutes.value),
    is_day_off: isDayOff.value,
    notes: notes.value.trim() || null,
    force: force.value,
  }

  try {
    const result = editingAssignment.value
      ? await updateAssignment(token, detail.value.id, editingAssignment.value.id, payload)
      : await createAssignment(token, detail.value.id, payload)
    success.value = result.forced
      ? 'Turno salvo com violações (forçado). A publicação continua bloqueada.'
      : editingAssignment.value
        ? 'Turno atualizado.'
        : 'Turno criado.'
    closePanel()
    await loadDetail()
  } catch (err) {
    handleError(err, 'Não foi possível salvar o turno.')
  } finally {
    saving.value = false
  }
}

async function removeAssignment(): Promise<void> {
  const token = state.token
  if (!token || !detail.value || !editingAssignment.value) {
    return
  }
  saving.value = true
  error.value = ''
  violations.value = []
  try {
    await deleteAssignment(token, detail.value.id, editingAssignment.value.id)
    closePanel()
    await loadDetail()
    success.value = 'Turno removido.'
  } catch (err) {
    handleError(err, 'Não foi possível remover o turno.')
  } finally {
    saving.value = false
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

function openGenerator(): void {
  generatorTemplates.value = [
    {
      name: 'Manhã',
      start_time: '08:00',
      end_time: '17:00',
      break_minutes: 60,
      min_headcount: 1,
    },
  ]
  replaceExisting.value = true
  includeDayOffs.value = true
  generationError.value = ''
  error.value = ''
  success.value = ''
  violations.value = []
  generatorOpen.value = true
}

function closeGenerator(): void {
  if (generating.value) {
    return
  }
  generatorOpen.value = false
  generationError.value = ''
}

function addGeneratorTemplate(): void {
  generatorTemplates.value.push({
    name: 'Tarde',
    start_time: '13:00',
    end_time: '22:00',
    break_minutes: 60,
    min_headcount: 1,
  })
}

function removeGeneratorTemplate(index: number): void {
  if (generatorTemplates.value.length <= 1) {
    return
  }
  generatorTemplates.value.splice(index, 1)
}

async function runGenerator(): Promise<void> {
  const token = state.token
  if (!token || !detail.value) {
    return
  }
  generating.value = true
  generationError.value = ''
  try {
    const result = await generateSchedule(token, detail.value.id, {
      shift_templates: generatorTemplates.value.map((template) => ({
        ...template,
        name: template.name.trim(),
      })),
      replace_existing: replaceExisting.value,
      include_day_offs: includeDayOffs.value,
      timezone: 'America/Sao_Paulo',
    })
    generatorOpen.value = false
    success.value = `${result.generated_count} turnos e ${result.day_off_count} folgas gerados em ${Math.round(
      result.elapsed_ms,
    )} ms (${result.solver_status}).`
    await loadDetail()
  } catch (err) {
    generationError.value =
      err instanceof ApiError
        ? err.message
        : 'Não foi possível gerar a escala automaticamente.'
  } finally {
    generating.value = false
  }
}

onMounted(loadInitial)
</script>

<template>
  <div class="space-y-6">
    <div>
      <h2 class="text-2xl font-semibold">Escalas</h2>
      <p class="mt-1 max-w-3xl text-slate-300">
        Monte a grade mensal por colaborador. O motor de regras valida cada alteração antes de
        salvar e bloqueia violações trabalhistas.
      </p>
    </div>

    <section class="rounded-2xl border border-slate-800 bg-slate-900/60 p-5">
      <div class="flex flex-wrap items-end gap-3">
        <div>
          <label for="schedule-year" class="mb-1 block text-xs font-medium text-slate-400">
            Ano
          </label>
          <input
            id="schedule-year"
            v-model.number="year"
            type="number"
            min="2020"
            max="2100"
            class="w-28 rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100 outline-none focus:border-sky-500"
          />
        </div>
        <div>
          <label for="schedule-month" class="mb-1 block text-xs font-medium text-slate-400">
            Mês
          </label>
          <select
            id="schedule-month"
            v-model.number="month"
            class="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100 outline-none focus:border-sky-500"
          >
            <option v-for="option in monthOptions" :key="option.value" :value="option.value">
              {{ option.label }}
            </option>
          </select>
        </div>
        <button
          type="button"
          class="rounded-lg border border-slate-700 px-3 py-2 text-sm text-slate-200 transition hover:bg-slate-800"
          :disabled="saving"
          @click="openPeriod"
        >
          Abrir escala
        </button>
        <button
          v-if="!detail"
          type="button"
          class="rounded-lg bg-sky-500 px-3 py-2 text-sm font-semibold text-slate-950 transition hover:bg-sky-400 disabled:opacity-60"
          :disabled="saving || loading"
          @click="createForPeriod"
        >
          Criar escala
        </button>
      </div>

      <div v-if="detail" class="mt-4 flex flex-wrap items-center gap-3 border-t border-slate-800 pt-4">
        <span
          class="rounded-full px-3 py-1 text-xs font-semibold"
          :class="
            isPublished
              ? 'bg-emerald-500/15 text-emerald-300'
              : 'bg-amber-500/15 text-amber-300'
          "
        >
          {{ isPublished ? 'Publicada' : 'Rascunho' }}
        </span>
        <span class="text-sm text-slate-300">{{ detail.name ?? 'Escala sem nome' }}</span>
        <span v-if="detail.published_at" class="text-xs text-slate-400">
          Publicada em {{ formatDateTime(detail.published_at) }}
        </span>
        <div v-if="!isPublished" class="ml-auto flex flex-wrap gap-2">
          <button
            type="button"
            class="rounded-lg border border-sky-500/50 px-3 py-2 text-sm font-semibold text-sky-200 transition hover:bg-sky-500/10 disabled:opacity-60"
            :disabled="saving"
            @click="openGenerator"
          >
            Gerar automaticamente
          </button>
          <button
            type="button"
            class="rounded-lg bg-emerald-500 px-3 py-2 text-sm font-semibold text-slate-950 transition hover:bg-emerald-400 disabled:opacity-60"
            :disabled="saving"
            @click="publish"
          >
            Publicar escala
          </button>
        </div>
      </div>
    </section>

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

    <section
      v-if="violations.length > 0 && !panelOpen"
      class="rounded-2xl border border-rose-500/30 bg-slate-900/60 p-5"
    >
      <h3 class="text-lg font-semibold text-rose-200">Violações encontradas</h3>
      <div class="mt-3">
        <ViolationList :violations="violations" />
      </div>
    </section>

    <p v-if="loading" class="text-sm text-slate-400">Carregando escalas...</p>

    <template v-else-if="detail">
      <section
        v-if="detail.validation.length > 0"
        class="rounded-2xl border border-slate-800 bg-slate-900/60 p-5"
      >
        <h3 class="text-lg font-semibold">Validação da escala</h3>
        <div class="mt-3 grid gap-3 md:grid-cols-2">
          <article
            v-for="validation in detail.validation"
            :key="validation.employee_id"
            class="rounded-xl border border-slate-800 bg-slate-950/50 p-4"
          >
            <div class="flex flex-wrap items-center justify-between gap-2">
              <p class="font-medium">{{ validation.employee_name }}</p>
              <span
                class="rounded-full px-2.5 py-1 text-xs font-semibold"
                :class="
                  !validation.is_valid
                    ? 'bg-rose-500/15 text-rose-300'
                    : validation.violations.length > 0
                      ? 'bg-amber-500/15 text-amber-300'
                      : 'bg-emerald-500/15 text-emerald-300'
                "
              >
                {{
                  !validation.is_valid
                    ? 'Com erro'
                    : validation.violations.length > 0
                      ? 'Com aviso'
                      : 'OK'
                }}
              </span>
            </div>
            <div v-if="validation.violations.length > 0" class="mt-3">
              <ViolationList :violations="validation.violations" compact />
            </div>
          </article>
        </div>
      </section>

      <section class="rounded-2xl border border-slate-800 bg-slate-900/60 p-5">
        <div class="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h3 class="text-lg font-semibold">
              {{ monthLabel }} de {{ loadedYear }}
            </h3>
            <p class="text-sm text-slate-400">{{ weekRangeLabel }}</p>
          </div>
          <div class="flex items-center gap-2">
            <button
              type="button"
              class="rounded-lg border border-slate-700 px-3 py-1.5 text-sm text-slate-200 transition hover:bg-slate-800 disabled:opacity-40"
              :disabled="!canPreviousWeek"
              @click="previousWeek"
            >
              ← Semana anterior
            </button>
            <button
              type="button"
              class="rounded-lg border border-slate-700 px-3 py-1.5 text-sm text-slate-200 transition hover:bg-slate-800 disabled:opacity-40"
              :disabled="!canNextWeek"
              @click="nextWeek"
            >
              Próxima semana →
            </button>
          </div>
        </div>

        <p v-if="activeEmployees.length === 0" class="mt-4 text-sm text-slate-400">
          Nenhum colaborador ativo cadastrado.
        </p>

        <div v-else class="mt-4 overflow-x-auto">
          <table class="min-w-full border-separate border-spacing-0 text-sm">
            <thead>
              <tr>
                <th
                  class="sticky left-0 z-10 min-w-44 border-b border-slate-800 bg-slate-900 px-3 py-2 text-left font-medium text-slate-400"
                >
                  Colaborador
                </th>
                <th
                  v-for="day in weekDays"
                  :key="formatDateKey(day)"
                  class="min-w-28 border-b border-slate-800 px-2 py-2 text-center font-medium"
                  :class="isCurrentMonth(day) ? 'text-slate-300' : 'text-slate-600'"
                >
                  <span class="block text-[11px] uppercase">{{ weekdayFormatter.format(day) }}</span>
                  <span class="block text-base">{{ dayFormatter.format(day) }}</span>
                </th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="employee in activeEmployees" :key="employee.id">
                <th
                  class="sticky left-0 z-10 border-b border-slate-800 bg-slate-900 px-3 py-3 text-left font-medium text-slate-200"
                >
                  {{ employee.name }}
                </th>
                <td
                  v-for="day in weekDays"
                  :key="`${employee.id}-${formatDateKey(day)}`"
                  class="border-b border-slate-800/70 p-1.5 align-top"
                  :data-testid="`cell-${employee.id}-${formatDateKey(day)}`"
                  :class="[
                    isCurrentMonth(day) ? '' : 'bg-slate-950/40 opacity-50',
                    isWeekend(day) ? 'bg-slate-950/30' : '',
                  ]"
                >
                  <div class="flex min-h-12 flex-col gap-1">
                    <template v-if="isCurrentMonth(day)">
                      <button
                        v-for="assignment in assignmentsFor(employee.id, day)"
                        :key="assignment.id"
                        type="button"
                        class="rounded-md border px-2 py-1 text-left text-xs transition"
                        :data-testid="`assignment-${assignment.id}`"
                        :class="
                          assignment.is_day_off
                            ? 'border-slate-600 bg-slate-800/80 text-slate-300 hover:bg-slate-700'
                            : 'border-sky-500/40 bg-sky-500/10 text-sky-100 hover:bg-sky-500/20'
                        "
                        @click="openCell(employee, day, assignment)"
                      >
                        <span v-if="assignment.is_day_off">Folga</span>
                        <span v-else>
                          {{ formatTime(assignment.start_at) }}–{{ formatTime(assignment.end_at) }}
                        </span>
                      </button>
                      <button
                        type="button"
                        class="rounded-md border border-dashed border-slate-700 px-2 py-1 text-xs text-slate-500 transition hover:border-sky-500 hover:text-sky-300"
                        :data-testid="`add-${employee.id}-${formatDateKey(day)}`"
                        @click="openCell(employee, day)"
                      >
                        + turno
                      </button>
                    </template>
                  </div>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>
    </template>

    <section
      v-else-if="!loading"
      class="rounded-2xl border border-slate-800 bg-slate-900/60 p-6"
    >
      <h3 class="text-lg font-semibold">Nenhuma escala aberta</h3>
      <p class="mt-1 text-sm text-slate-400">
        Escolha um mês e ano e clique em <strong>Criar escala</strong> para começar.
      </p>
    </section>

    <div
      v-if="generatorOpen"
      class="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/80 p-0 sm:p-4"
      @click.self="closeGenerator"
    >
      <div
        class="max-h-full w-full max-w-2xl overflow-y-auto border border-slate-800 bg-slate-900 p-5 shadow-2xl sm:rounded-2xl sm:p-6"
      >
        <div class="flex items-start justify-between gap-3">
          <div>
            <h3 class="text-lg font-semibold">Gerar escala automaticamente</h3>
            <p class="mt-1 text-sm text-slate-400">
              Informe os modelos de turno. A geração roda os guardrails antes de salvar e
              substitui os turnos do rascunho quando marcado.
            </p>
          </div>
          <button
            type="button"
            class="rounded-lg border border-slate-700 px-2 py-1 text-sm text-slate-300 hover:bg-slate-800 disabled:opacity-50"
            :disabled="generating"
            @click="closeGenerator"
          >
            Fechar
          </button>
        </div>

        <p
          v-if="generationError"
          class="mt-4 rounded-lg border border-rose-500/40 bg-rose-500/10 px-3 py-2 text-sm text-rose-200"
          role="alert"
        >
          {{ generationError }}
        </p>

        <form class="mt-4 space-y-4" @submit.prevent="runGenerator">
          <div class="space-y-3">
            <div
              v-for="(template, index) in generatorTemplates"
              :key="index"
              class="rounded-xl border border-slate-800 bg-slate-950/50 p-3"
            >
              <div class="flex items-center justify-between gap-2">
                <p class="text-sm font-medium text-slate-200">Modelo {{ index + 1 }}</p>
                <button
                  type="button"
                  class="rounded-md border border-rose-500/40 px-2 py-1 text-xs text-rose-200 transition hover:bg-rose-500/10 disabled:opacity-40"
                  :disabled="generatorTemplates.length <= 1"
                  @click="removeGeneratorTemplate(index)"
                >
                  Remover
                </button>
              </div>
              <div class="mt-3 grid grid-cols-2 gap-3">
                <div class="col-span-2">
                  <label
                    :for="`generator-name-${index}`"
                    class="mb-1 block text-xs text-slate-400"
                  >
                    Nome
                  </label>
                  <input
                    :id="`generator-name-${index}`"
                    v-model="template.name"
                    type="text"
                    required
                    placeholder="Ex.: Manhã"
                    class="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100 outline-none focus:border-sky-500"
                  />
                </div>
                <div>
                  <label
                    :for="`generator-start-${index}`"
                    class="mb-1 block text-xs text-slate-400"
                  >
                    Início
                  </label>
                  <input
                    :id="`generator-start-${index}`"
                    v-model="template.start_time"
                    type="time"
                    required
                    class="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100 outline-none focus:border-sky-500"
                  />
                </div>
                <div>
                  <label
                    :for="`generator-end-${index}`"
                    class="mb-1 block text-xs text-slate-400"
                  >
                    Fim
                  </label>
                  <input
                    :id="`generator-end-${index}`"
                    v-model="template.end_time"
                    type="time"
                    required
                    class="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100 outline-none focus:border-sky-500"
                  />
                </div>
                <div>
                  <label
                    :for="`generator-break-${index}`"
                    class="mb-1 block text-xs text-slate-400"
                  >
                    Intervalo (min)
                  </label>
                  <input
                    :id="`generator-break-${index}`"
                    v-model.number="template.break_minutes"
                    type="number"
                    min="0"
                    required
                    class="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100 outline-none focus:border-sky-500"
                  />
                </div>
                <div>
                  <label
                    :for="`generator-headcount-${index}`"
                    class="mb-1 block text-xs text-slate-400"
                  >
                    Mín. pessoas
                  </label>
                  <input
                    :id="`generator-headcount-${index}`"
                    v-model.number="template.min_headcount"
                    type="number"
                    min="1"
                    required
                    class="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100 outline-none focus:border-sky-500"
                  />
                </div>
              </div>
            </div>
          </div>

          <button
            type="button"
            class="rounded-lg border border-dashed border-slate-700 px-3 py-2 text-sm text-slate-300 transition hover:border-sky-500 hover:text-sky-200"
            @click="addGeneratorTemplate"
          >
            + Adicionar modelo de turno
          </button>

          <div class="space-y-2 rounded-xl border border-slate-800 bg-slate-950/50 p-3 text-sm text-slate-300">
            <label class="flex items-center gap-2">
              <input
                v-model="replaceExisting"
                type="checkbox"
                class="h-4 w-4 rounded border-slate-700"
              />
              Substituir os turnos existentes do rascunho
            </label>
            <label class="flex items-center gap-2">
              <input
                v-model="includeDayOffs"
                type="checkbox"
                class="h-4 w-4 rounded border-slate-700"
              />
              Incluir folgas (DSR) nos dias sem turno
            </label>
          </div>

          <div class="flex flex-wrap gap-3">
            <button
              type="submit"
              class="rounded-lg bg-sky-500 px-4 py-2 text-sm font-semibold text-slate-950 transition hover:bg-sky-400 disabled:opacity-60"
              :disabled="generating || generatorTemplates.length === 0"
            >
              {{ generating ? 'Gerando...' : 'Gerar escala' }}
            </button>
            <button
              type="button"
              class="rounded-lg border border-slate-700 px-4 py-2 text-sm text-slate-200 transition hover:bg-slate-800 disabled:opacity-50"
              :disabled="generating"
              @click="closeGenerator"
            >
              Cancelar
            </button>
          </div>
        </form>
      </div>
    </div>

    <div
      v-if="panelOpen && selectedEmployee && selectedDate"
      class="fixed inset-0 z-50 flex justify-end bg-slate-950/70 p-0 sm:p-4"
      @click.self="closePanel"
    >
      <aside
        class="h-full w-full max-w-md overflow-y-auto border-l border-slate-800 bg-slate-900 p-6 shadow-2xl sm:rounded-2xl sm:border"
      >
        <div class="flex items-start justify-between gap-3">
          <div>
            <h3 class="text-lg font-semibold">
              {{ editingAssignment ? 'Editar turno' : 'Novo turno' }}
            </h3>
            <p class="mt-1 text-sm text-slate-400">
              {{ selectedEmployee.name }} · {{ formatDateLong(selectedDate) }}
            </p>
          </div>
          <button
            type="button"
            class="rounded-lg border border-slate-700 px-2 py-1 text-sm text-slate-300 hover:bg-slate-800"
            @click="closePanel"
          >
            Fechar
          </button>
        </div>

        <p
          v-if="error"
          class="mt-4 rounded-lg border border-rose-500/40 bg-rose-500/10 px-3 py-2 text-sm text-rose-200"
          role="alert"
        >
          {{ error }}
        </p>

        <form class="mt-4 space-y-4" @submit.prevent="submitAssignment">
          <label class="flex items-center gap-2 text-sm text-slate-200">
            <input
              id="assignment-day-off"
              v-model="isDayOff"
              type="checkbox"
              class="h-4 w-4 rounded border-slate-700"
            />
            Marcar como folga
          </label>

          <div class="grid grid-cols-2 gap-3">
            <div>
              <label for="assignment-start" class="mb-1 block text-xs text-slate-400">
                Início
              </label>
              <input
                id="assignment-start"
                v-model="startTime"
                type="time"
                :disabled="isDayOff"
                class="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100 outline-none focus:border-sky-500 disabled:opacity-50"
              />
            </div>
            <div>
              <label for="assignment-end" class="mb-1 block text-xs text-slate-400">
                Fim
              </label>
              <input
                id="assignment-end"
                v-model="endTime"
                type="time"
                :disabled="isDayOff"
                class="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100 outline-none focus:border-sky-500 disabled:opacity-50"
              />
            </div>
          </div>

          <div>
            <label for="assignment-break" class="mb-1 block text-xs text-slate-400">
              Intervalo (min)
            </label>
            <input
              id="assignment-break"
              v-model.number="breakMinutes"
              type="number"
              min="0"
              :disabled="isDayOff"
              class="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100 outline-none focus:border-sky-500 disabled:opacity-50"
            />
          </div>

          <div>
            <label for="assignment-notes" class="mb-1 block text-xs text-slate-400">
              Observações (opcional)
            </label>
            <textarea
              id="assignment-notes"
              v-model="notes"
              rows="2"
              class="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100 outline-none focus:border-sky-500"
            />
          </div>

          <label
            v-if="!isPublished"
            class="flex items-start gap-2 rounded-lg border border-amber-500/30 bg-amber-500/10 p-3 text-sm text-amber-100"
          >
            <input
              id="assignment-force"
              v-model="force"
              type="checkbox"
              class="mt-0.5 h-4 w-4 rounded border-slate-700"
            />
            <span>
              Salvar mesmo com violações (rascunho). A publicação continuará bloqueada até a
              correção.
            </span>
          </label>
          <p v-else class="text-xs text-slate-400">
            Escala publicada: alterações com violações trabalhistas serão bloqueadas.
          </p>

          <div v-if="violations.length > 0">
            <ViolationList :violations="violations" />
          </div>

          <div class="flex flex-wrap gap-3 pt-2">
            <button
              type="submit"
              class="rounded-lg bg-sky-500 px-4 py-2 text-sm font-semibold text-slate-950 transition hover:bg-sky-400 disabled:opacity-60"
              :disabled="saving"
            >
              {{ saving ? 'Salvando...' : 'Salvar turno' }}
            </button>
            <button
              v-if="editingAssignment"
              type="button"
              class="rounded-lg border border-rose-500/50 px-4 py-2 text-sm text-rose-200 transition hover:bg-rose-500/10 disabled:opacity-60"
              :disabled="saving"
              @click="removeAssignment"
            >
              Excluir turno
            </button>
            <button
              type="button"
              class="rounded-lg border border-slate-700 px-4 py-2 text-sm text-slate-200 transition hover:bg-slate-800"
              @click="closePanel"
            >
              Cancelar
            </button>
          </div>
        </form>
      </aside>
    </div>
  </div>
</template>
