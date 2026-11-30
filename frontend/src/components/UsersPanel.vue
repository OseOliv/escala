<script setup lang="ts">
import { onMounted, ref } from 'vue'

import type { User, UserRole } from '../api/auth'
import { ApiError } from '../api/client'
import { createUser, listUsers } from '../api/users'
import { useAuth } from '../stores/auth'

const { state } = useAuth()

const users = ref<User[]>([])
const loading = ref(true)
const error = ref('')
const success = ref('')

const name = ref('')
const email = ref('')
const password = ref('')
const role = ref<UserRole>('EMPLOYEE')
const saving = ref(false)

async function loadUsers(): Promise<void> {
  const token = state.token
  if (!token) {
    return
  }

  loading.value = true
  error.value = ''
  try {
    users.value = await listUsers(token)
  } catch {
    error.value = 'Não foi possível carregar os usuários.'
  } finally {
    loading.value = false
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
    const created = await createUser(token, {
      name: name.value,
      email: email.value,
      password: password.value,
      role: role.value,
    })
    users.value = [...users.value, created].sort((a, b) => a.name.localeCompare(b.name))
    name.value = ''
    email.value = ''
    password.value = ''
    role.value = 'EMPLOYEE'
    success.value = 'Usuário criado com sucesso.'
  } catch (err) {
    if (err instanceof ApiError && err.status === 409) {
      error.value = 'Este e-mail já está cadastrado.'
    } else if (err instanceof ApiError && err.status === 422) {
      error.value = 'Confira os dados informados.'
    } else {
      error.value = 'Não foi possível criar o usuário.'
    }
  } finally {
    saving.value = false
  }
}

onMounted(loadUsers)
</script>

<template>
  <div class="space-y-6">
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

    <div class="grid gap-6 lg:grid-cols-[1.4fr_1fr]">
      <section class="rounded-2xl border border-slate-800 bg-slate-900/60 p-6">
        <h3 class="text-lg font-semibold">Usuários da empresa</h3>
        <p v-if="loading" class="mt-4 text-sm text-slate-400">Carregando...</p>
        <p v-else-if="users.length === 0" class="mt-4 text-sm text-slate-400">
          Nenhum usuário cadastrado ainda.
        </p>
        <ul v-else class="mt-4 divide-y divide-slate-800">
          <li
            v-for="user in users"
            :key="user.id"
            class="flex items-center justify-between gap-4 py-3"
          >
            <div>
              <p class="font-medium">{{ user.name }}</p>
              <p class="text-sm text-slate-400">{{ user.email }}</p>
            </div>
            <span
              class="rounded-full px-3 py-1 text-xs font-semibold"
              :class="
                user.role === 'ADMIN'
                  ? 'bg-sky-500/15 text-sky-300'
                  : 'bg-slate-700/60 text-slate-300'
              "
            >
              {{ user.role === 'ADMIN' ? 'Admin' : 'Colaborador' }}
            </span>
          </li>
        </ul>
      </section>

      <section class="rounded-2xl border border-slate-800 bg-slate-900/60 p-6">
        <h3 class="text-lg font-semibold">Novo usuário</h3>
        <form class="mt-4 space-y-3" @submit.prevent="submit">
          <div>
            <label for="user-name" class="mb-1 block text-sm text-slate-300">Nome</label>
            <input
              id="user-name"
              v-model="name"
              type="text"
              required
              class="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100 outline-none focus:border-sky-500"
            />
          </div>
          <div>
            <label for="user-email" class="mb-1 block text-sm text-slate-300">E-mail</label>
            <input
              id="user-email"
              v-model="email"
              type="email"
              required
              class="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100 outline-none focus:border-sky-500"
            />
          </div>
          <div>
            <label for="user-password" class="mb-1 block text-sm text-slate-300">
              Senha (mínimo de 8 caracteres)
            </label>
            <input
              id="user-password"
              v-model="password"
              type="password"
              required
              minlength="8"
              autocomplete="new-password"
              class="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100 outline-none focus:border-sky-500"
            />
          </div>
          <div>
            <label for="user-role" class="mb-1 block text-sm text-slate-300">Perfil</label>
            <select
              id="user-role"
              v-model="role"
              class="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100 outline-none focus:border-sky-500"
            >
              <option value="EMPLOYEE">Colaborador</option>
              <option value="ADMIN">Administrador</option>
            </select>
          </div>
          <button
            type="submit"
            :disabled="saving"
            class="w-full rounded-lg bg-sky-500 px-4 py-2 font-semibold text-slate-950 transition hover:bg-sky-400 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {{ saving ? 'Criando...' : 'Criar usuário' }}
          </button>
        </form>
      </section>
    </div>
  </div>
</template>
