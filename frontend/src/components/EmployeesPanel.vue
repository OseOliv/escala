<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'

import { ApiError } from '../api/client'
import { listDepartments, type Department } from '../api/departments'
import {
  createEmployee,
  listEmployees,
  updateEmployee,
  type ContractType,
  type Employee,
  type EmployeePayload,
  type EmployeeRestrictions,
} from '../api/employees'
import { listJobRoles, type JobRole } from '../api/jobRoles'
import { listWorkRegimes, type WorkRegime } from '../api/workRegimes'
import { useAuth } from '../stores/auth'

const { state } = useAuth()

const employees = ref<Employee[]>([])
const departments = ref<Department[]>([])
const jobRoles = ref<JobRole[]>([])
const regimes = ref<WorkRegime[]>([])
const loading = ref(true)
const saving = ref(false)
const error = ref('')
const success = ref('')

const editingId = ref<string | null>(null)
const name = ref('')
const registrationCode = ref('')
const cpf = ref('')
const contractType = ref<ContractType>('CLT')
const departmentId = ref('')
const jobRoleId = ref('')
const workRegimeId = ref('')
const preferredShift = ref('')
const unavailableWeekdays = ref<number[]>([])
const notes = ref('')
const isActive = ref(true)

const weekdayOptions = [
  { value: 0, label: 'Dom' },
  { value: 1, label: 'Seg' },
  { value: 2, label: 'Ter' },
  { value: 3, label: 'Qua' },
  { value: 4, label: 'Qui' },
  { value: 5, label: 'Sex' },
  { value: 6, label: 'Sáb' },
]

const contractLabels: Record<ContractType, string> = {
  CLT: 'CLT',
  INTERN: 'Estágio',
  APPRENTICE: 'Aprendiz',
  OTHER: 'Outro',
}

const departmentNames = computed(
  () => new Map(departments.value.map((department) => [department.id, department.name])),
)
const jobRoleNames = computed(
  () => new Map(jobRoles.value.map((jobRole) => [jobRole.id, jobRole.name])),
)
const regimeNames = computed(
  () => new Map(regimes.value.map((regime) => [regime.id, regime.name])),
)

function resetForm(): void {
  editingId.value = null
  name.value = ''
  registrationCode.value = ''
  cpf.value = ''
  contractType.value = 'CLT'
  departmentId.value = ''
  jobRoleId.value = ''
  workRegimeId.value = ''
  preferredShift.value = ''
  unavailableWeekdays.value = []
  notes.value = ''
  isActive.value = true
}

async function loadEmployees(): Promise<void> {
  const token = state.token
  if (!token) {
    return
  }
  employees.value = await listEmployees(token)
}

async function loadAll(): Promise<void> {
  const token = state.token
  if (!token) {
    return
  }

  loading.value = true
  error.value = ''
  try {
    const [employeeList, departmentList, jobRoleList, regimeList] = await Promise.all([
      listEmployees(token),
      listDepartments(token),
      listJobRoles(token),
      listWorkRegimes(token),
    ])
    employees.value = employeeList
    departments.value = departmentList
    jobRoles.value = jobRoleList
    regimes.value = regimeList
  } catch {
    error.value = 'Não foi possível carregar os colaboradores.'
  } finally {
    loading.value = false
  }
}

function startEdit(employee: Employee): void {
  editingId.value = employee.id
  name.value = employee.name
  registrationCode.value = employee.registration_code ?? ''
  cpf.value = ''
  contractType.value = employee.contract_type
  departmentId.value = employee.department_id ?? ''
  jobRoleId.value = employee.job_role_id ?? ''
  workRegimeId.value = employee.work_regime_id ?? ''
  preferredShift.value = employee.restrictions.preferred_shift ?? ''
  unavailableWeekdays.value = [...employee.restrictions.unavailable_weekdays]
  notes.value = employee.restrictions.notes ?? ''
  isActive.value = employee.is_active
  error.value = ''
  success.value = ''
}

function toggleWeekday(day: number): void {
  if (unavailableWeekdays.value.includes(day)) {
    unavailableWeekdays.value = unavailableWeekdays.value.filter((item) => item !== day)
  } else {
    unavailableWeekdays.value = [...unavailableWeekdays.value, day].sort((a, b) => a - b)
  }
}

function buildPayload(): EmployeePayload {
  const restrictions: EmployeeRestrictions = {
    preferred_shift: preferredShift.value.trim() || null,
    unavailable_weekdays: [...unavailableWeekdays.value].sort((a, b) => a - b),
    notes: notes.value.trim() || null,
  }

  return {
    name: name.value,
    registration_code: registrationCode.value.trim() || null,
    contract_type: contractType.value,
    department_id: departmentId.value || null,
    job_role_id: jobRoleId.value || null,
    work_regime_id: workRegimeId.value || null,
    restrictions,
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
    const payload = buildPayload()
    if (editingId.value) {
      if (cpf.value.trim()) {
        payload.cpf = cpf.value.trim()
      }
      await updateEmployee(token, editingId.value, payload)
      success.value = 'Colaborador atualizado com sucesso.'
    } else {
      payload.cpf = cpf.value.trim() || null
      await createEmployee(token, payload)
      success.value = 'Colaborador criado com sucesso.'
    }
    resetForm()
    await loadEmployees()
  } catch (err) {
    if (err instanceof ApiError && err.status === 409) {
      error.value = 'CPF ou usuário já vinculado a outro colaborador desta empresa.'
    } else if (err instanceof ApiError && err.status === 404) {
      error.value = 'Departamento, cargo ou regime não encontrado nesta empresa.'
    } else if (err instanceof ApiError && err.status === 422) {
      error.value = 'Confira os dados informados, incluindo o CPF.'
    } else {
      error.value = 'Não foi possível salvar o colaborador.'
    }
  } finally {
    saving.value = false
  }
}

async function toggleActive(employee: Employee): Promise<void> {
  const token = state.token
  if (!token) {
    return
  }

  error.value = ''
  success.value = ''
  try {
    await updateEmployee(token, employee.id, { is_active: !employee.is_active })
    await loadEmployees()
    success.value = employee.is_active ? 'Colaborador desativado.' : 'Colaborador reativado.'
  } catch {
    error.value = 'Não foi possível alterar o status do colaborador.'
  }
}

onMounted(loadAll)
</script>

<template>
  <div class="space-y-6">
    <div>
      <h2 class="text-2xl font-semibold">Colaboradores</h2>
      <p class="mt-1 text-slate-300">
        Cadastre a equipe com departamento, cargo, regime e restrições individuais. O CPF é
        exibido apenas mascarado.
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

    <div v-else class="grid gap-6 xl:grid-cols-[1.25fr_1fr]">
      <section class="space-y-3">
        <p
          v-if="employees.length === 0"
          class="rounded-2xl border border-slate-800 bg-slate-900/60 p-6 text-sm text-slate-400"
        >
          Nenhum colaborador cadastrado ainda.
        </p>

        <article
          v-for="employee in employees"
          :key="employee.id"
          class="rounded-2xl border border-slate-800 bg-slate-900/60 p-5"
        >
          <div class="flex flex-wrap items-start justify-between gap-3">
            <div>
              <h3 class="text-lg font-semibold">{{ employee.name }}</h3>
              <p class="text-sm text-slate-400">
                {{ contractLabels[employee.contract_type] }}
                <span v-if="employee.registration_code"> · Matrícula {{ employee.registration_code }}</span>
              </p>
            </div>
            <span
              class="rounded-full px-3 py-1 text-xs font-semibold"
              :class="
                employee.is_active
                  ? 'bg-emerald-500/15 text-emerald-300'
                  : 'bg-slate-700/60 text-slate-300'
              "
            >
              {{ employee.is_active ? 'Ativo' : 'Inativo' }}
            </span>
          </div>

          <dl class="mt-4 grid grid-cols-2 gap-x-4 gap-y-2 text-sm sm:grid-cols-4">
            <div>
              <dt class="text-slate-400">CPF</dt>
              <dd>{{ employee.cpf_masked ?? '—' }}</dd>
            </div>
            <div>
              <dt class="text-slate-400">Departamento</dt>
              <dd>{{ departmentNames.get(employee.department_id ?? '') ?? '—' }}</dd>
            </div>
            <div>
              <dt class="text-slate-400">Cargo</dt>
              <dd>{{ jobRoleNames.get(employee.job_role_id ?? '') ?? '—' }}</dd>
            </div>
            <div>
              <dt class="text-slate-400">Regime</dt>
              <dd>{{ regimeNames.get(employee.work_regime_id ?? '') ?? '—' }}</dd>
            </div>
          </dl>

          <p v-if="employee.restrictions.preferred_shift" class="mt-3 text-sm text-slate-400">
            Turno preferido: {{ employee.restrictions.preferred_shift }}
          </p>
          <p
            v-if="employee.restrictions.unavailable_weekdays.length > 0"
            class="mt-1 text-sm text-slate-400"
          >
            Indisponível em:
            {{
              employee.restrictions.unavailable_weekdays
                .map((day) => weekdayOptions.find((option) => option.value === day)?.label ?? day)
                .join(', ')
            }}
          </p>
          <p v-if="employee.restrictions.notes" class="mt-1 text-sm text-slate-400">
            {{ employee.restrictions.notes }}
          </p>

          <div class="mt-4 flex flex-wrap gap-3">
            <button
              type="button"
              class="rounded-lg border border-slate-700 px-3 py-1.5 text-sm text-slate-200 transition hover:bg-slate-800"
              @click="startEdit(employee)"
            >
              Editar
            </button>
            <button
              type="button"
              class="rounded-lg border border-slate-700 px-3 py-1.5 text-sm transition hover:bg-slate-800"
              :class="employee.is_active ? 'text-rose-300' : 'text-emerald-300'"
              @click="toggleActive(employee)"
            >
              {{ employee.is_active ? 'Desativar' : 'Reativar' }}
            </button>
          </div>
        </article>
      </section>

      <section class="rounded-2xl border border-slate-800 bg-slate-900/60 p-6">
        <h3 class="text-lg font-semibold">
          {{ editingId ? 'Editar colaborador' : 'Novo colaborador' }}
        </h3>
        <form class="mt-4 space-y-3" @submit.prevent="submit">
          <div>
            <label for="employee-name" class="mb-1 block text-sm text-slate-300">Nome</label>
            <input
              id="employee-name"
              v-model="name"
              type="text"
              required
              class="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100 outline-none focus:border-sky-500"
            />
          </div>

          <div class="grid grid-cols-2 gap-3">
            <div>
              <label for="employee-registration" class="mb-1 block text-sm text-slate-300">
                Matrícula (opcional)
              </label>
              <input
                id="employee-registration"
                v-model="registrationCode"
                type="text"
                class="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100 outline-none focus:border-sky-500"
              />
            </div>
            <div>
              <label for="employee-cpf" class="mb-1 block text-sm text-slate-300">CPF</label>
              <input
                id="employee-cpf"
                v-model="cpf"
                type="text"
                inputmode="numeric"
                :placeholder="editingId ? 'Em branco mantém o atual' : 'Somente números ou formatado'"
                class="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100 outline-none focus:border-sky-500"
              />
            </div>
          </div>

          <div>
            <label for="employee-contract" class="mb-1 block text-sm text-slate-300">
              Tipo de contrato
            </label>
            <select
              id="employee-contract"
              v-model="contractType"
              class="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100 outline-none focus:border-sky-500"
            >
              <option value="CLT">CLT</option>
              <option value="INTERN">Estágio</option>
              <option value="APPRENTICE">Aprendiz</option>
              <option value="OTHER">Outro</option>
            </select>
          </div>

          <div class="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <div>
              <label for="employee-department" class="mb-1 block text-sm text-slate-300">
                Departamento
              </label>
              <select
                id="employee-department"
                v-model="departmentId"
                class="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100 outline-none focus:border-sky-500"
              >
                <option value="">Sem departamento</option>
                <option
                  v-for="department in departments"
                  :key="department.id"
                  :value="department.id"
                >
                  {{ department.name }}
                </option>
              </select>
            </div>
            <div>
              <label for="employee-job-role" class="mb-1 block text-sm text-slate-300">
                Cargo
              </label>
              <select
                id="employee-job-role"
                v-model="jobRoleId"
                class="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100 outline-none focus:border-sky-500"
              >
                <option value="">Sem cargo</option>
                <option v-for="jobRole in jobRoles" :key="jobRole.id" :value="jobRole.id">
                  {{ jobRole.name }}
                </option>
              </select>
            </div>
            <div>
              <label for="employee-regime" class="mb-1 block text-sm text-slate-300">
                Regime
              </label>
              <select
                id="employee-regime"
                v-model="workRegimeId"
                class="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100 outline-none focus:border-sky-500"
              >
                <option value="">Sem regime</option>
                <option v-for="regime in regimes" :key="regime.id" :value="regime.id">
                  {{ regime.name }}
                </option>
              </select>
            </div>
          </div>

          <div>
            <label for="employee-shift" class="mb-1 block text-sm text-slate-300">
              Turno preferido (opcional)
            </label>
            <input
              id="employee-shift"
              v-model="preferredShift"
              type="text"
              placeholder="Ex.: Manhã, Tarde, Noite"
              class="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100 outline-none focus:border-sky-500"
            />
          </div>

          <fieldset>
            <legend class="mb-2 block text-sm text-slate-300">Dias indisponíveis</legend>
            <div class="flex flex-wrap gap-2">
              <label
                v-for="day in weekdayOptions"
                :key="day.value"
                class="flex cursor-pointer items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-sm"
                :class="
                  unavailableWeekdays.includes(day.value)
                    ? 'border-sky-500 bg-sky-500/15 text-sky-200'
                    : 'border-slate-700 text-slate-300'
                "
              >
                <input
                  type="checkbox"
                  class="h-4 w-4 rounded border-slate-700"
                  :checked="unavailableWeekdays.includes(day.value)"
                  @change="toggleWeekday(day.value)"
                />
                {{ day.label }}
              </label>
            </div>
          </fieldset>

          <div>
            <label for="employee-notes" class="mb-1 block text-sm text-slate-300">
              Observações (opcional)
            </label>
            <textarea
              id="employee-notes"
              v-model="notes"
              rows="2"
              class="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100 outline-none focus:border-sky-500"
            />
          </div>

          <label class="flex items-center gap-2 text-sm text-slate-300">
            <input v-model="isActive" type="checkbox" class="h-4 w-4 rounded border-slate-700" />
            Colaborador ativo
          </label>

          <div class="flex gap-3">
            <button
              type="submit"
              :disabled="saving"
              class="flex-1 rounded-lg bg-sky-500 px-4 py-2 font-semibold text-slate-950 transition hover:bg-sky-400 disabled:cursor-not-allowed disabled:opacity-60"
            >
              {{ saving ? 'Salvando...' : editingId ? 'Salvar alterações' : 'Criar colaborador' }}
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
