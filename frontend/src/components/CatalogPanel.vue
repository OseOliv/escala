<script setup lang="ts">
import { onMounted, ref } from 'vue'

import { ApiError } from '../api/client'
import {
  createDepartment,
  deleteDepartment,
  listDepartments,
  type Department,
} from '../api/departments'
import {
  createJobRole,
  deleteJobRole,
  listJobRoles,
  type JobRole,
} from '../api/jobRoles'
import { useAuth } from '../stores/auth'

const { state } = useAuth()

const departments = ref<Department[]>([])
const jobRoles = ref<JobRole[]>([])
const loading = ref(true)
const error = ref('')
const success = ref('')

const departmentName = ref('')
const jobRoleName = ref('')
const savingDepartment = ref(false)
const savingJobRole = ref(false)

async function loadCatalogs(): Promise<void> {
  const token = state.token
  if (!token) {
    return
  }

  loading.value = true
  error.value = ''
  try {
    const [departmentList, jobRoleList] = await Promise.all([
      listDepartments(token),
      listJobRoles(token),
    ])
    departments.value = departmentList
    jobRoles.value = jobRoleList
  } catch {
    error.value = 'Não foi possível carregar departamentos e cargos.'
  } finally {
    loading.value = false
  }
}

function describeError(err: unknown, fallback: string): string {
  if (err instanceof ApiError && err.status === 409) {
    return 'Já existe um cadastro com esse nome nesta empresa.'
  }
  if (err instanceof ApiError && err.status === 422) {
    return 'Confira o nome informado.'
  }
  return fallback
}

async function submitDepartment(): Promise<void> {
  const token = state.token
  if (!token) {
    return
  }

  error.value = ''
  success.value = ''
  savingDepartment.value = true
  try {
    const created = await createDepartment(token, departmentName.value)
    departments.value = [...departments.value, created].sort((a, b) =>
      a.name.localeCompare(b.name),
    )
    departmentName.value = ''
    success.value = 'Departamento criado com sucesso.'
  } catch (err) {
    error.value = describeError(err, 'Não foi possível criar o departamento.')
  } finally {
    savingDepartment.value = false
  }
}

async function removeDepartment(department: Department): Promise<void> {
  const token = state.token
  if (!token) {
    return
  }
  if (!window.confirm(`Remover o departamento "${department.name}"?`)) {
    return
  }

  error.value = ''
  success.value = ''
  try {
    await deleteDepartment(token, department.id)
    departments.value = departments.value.filter((item) => item.id !== department.id)
    success.value = 'Departamento removido. Colaboradores vinculados ficaram sem departamento.'
  } catch {
    error.value = 'Não foi possível remover o departamento.'
  }
}

async function submitJobRole(): Promise<void> {
  const token = state.token
  if (!token) {
    return
  }

  error.value = ''
  success.value = ''
  savingJobRole.value = true
  try {
    const created = await createJobRole(token, jobRoleName.value)
    jobRoles.value = [...jobRoles.value, created].sort((a, b) => a.name.localeCompare(b.name))
    jobRoleName.value = ''
    success.value = 'Cargo criado com sucesso.'
  } catch (err) {
    error.value = describeError(err, 'Não foi possível criar o cargo.')
  } finally {
    savingJobRole.value = false
  }
}

async function removeJobRole(jobRole: JobRole): Promise<void> {
  const token = state.token
  if (!token) {
    return
  }
  if (!window.confirm(`Remover o cargo "${jobRole.name}"?`)) {
    return
  }

  error.value = ''
  success.value = ''
  try {
    await deleteJobRole(token, jobRole.id)
    jobRoles.value = jobRoles.value.filter((item) => item.id !== jobRole.id)
    success.value = 'Cargo removido. Colaboradores vinculados ficaram sem cargo.'
  } catch {
    error.value = 'Não foi possível remover o cargo.'
  }
}

onMounted(loadCatalogs)
</script>

<template>
  <div class="space-y-6">
    <div>
      <h2 class="text-2xl font-semibold">Departamentos &amp; Cargos</h2>
      <p class="mt-1 text-slate-300">
        Organize a estrutura da empresa para classificar os colaboradores.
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

    <div v-else class="grid gap-6 lg:grid-cols-2">
      <section class="rounded-2xl border border-slate-800 bg-slate-900/60 p-6">
        <h3 class="text-lg font-semibold">Departamentos</h3>
        <form class="mt-4 flex gap-3" @submit.prevent="submitDepartment">
          <input
            v-model="departmentName"
            type="text"
            required
            placeholder="Ex.: Operações"
            aria-label="Nome do departamento"
            class="min-w-0 flex-1 rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100 outline-none focus:border-sky-500"
          />
          <button
            type="submit"
            :disabled="savingDepartment"
            class="rounded-lg bg-sky-500 px-4 py-2 font-semibold text-slate-950 transition hover:bg-sky-400 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {{ savingDepartment ? 'Criando...' : 'Criar' }}
          </button>
        </form>

        <p v-if="departments.length === 0" class="mt-4 text-sm text-slate-400">
          Nenhum departamento cadastrado.
        </p>
        <ul v-else class="mt-4 divide-y divide-slate-800">
          <li
            v-for="department in departments"
            :key="department.id"
            class="flex items-center justify-between gap-4 py-3"
          >
            <span class="font-medium">{{ department.name }}</span>
            <button
              type="button"
              class="text-sm text-rose-300 transition hover:text-rose-200"
              @click="removeDepartment(department)"
            >
              Remover
            </button>
          </li>
        </ul>
      </section>

      <section class="rounded-2xl border border-slate-800 bg-slate-900/60 p-6">
        <h3 class="text-lg font-semibold">Cargos</h3>
        <form class="mt-4 flex gap-3" @submit.prevent="submitJobRole">
          <input
            v-model="jobRoleName"
            type="text"
            required
            placeholder="Ex.: Atendente"
            aria-label="Nome do cargo"
            class="min-w-0 flex-1 rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100 outline-none focus:border-sky-500"
          />
          <button
            type="submit"
            :disabled="savingJobRole"
            class="rounded-lg bg-sky-500 px-4 py-2 font-semibold text-slate-950 transition hover:bg-sky-400 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {{ savingJobRole ? 'Criando...' : 'Criar' }}
          </button>
        </form>

        <p v-if="jobRoles.length === 0" class="mt-4 text-sm text-slate-400">
          Nenhum cargo cadastrado.
        </p>
        <ul v-else class="mt-4 divide-y divide-slate-800">
          <li
            v-for="jobRole in jobRoles"
            :key="jobRole.id"
            class="flex items-center justify-between gap-4 py-3"
          >
            <span class="font-medium">{{ jobRole.name }}</span>
            <button
              type="button"
              class="text-sm text-rose-300 transition hover:text-rose-200"
              @click="removeJobRole(jobRole)"
            >
              Remover
            </button>
          </li>
        </ul>
      </section>
    </div>
  </div>
</template>
