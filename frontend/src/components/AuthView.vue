<script setup lang="ts">
import { ref } from 'vue'

import { ApiError } from '../api/client'
import { useAuth } from '../stores/auth'
import LegalNotice from './LegalNotice.vue'

const { login, registerCompany } = useAuth()

const mode = ref<'login' | 'register'>('login')
const loading = ref(false)
const error = ref('')

const loginEmail = ref('')
const loginPassword = ref('')

const companyName = ref('')
const cnpj = ref('')
const adminName = ref('')
const adminEmail = ref('')
const adminPassword = ref('')

function errorMessage(err: unknown): string {
  if (err instanceof ApiError) {
    if (err.status === 401) {
      return 'E-mail ou senha inválidos.'
    }
    if (err.status === 409) {
      return 'E-mail ou CNPJ já cadastrado.'
    }
    if (err.status === 422) {
      return 'Confira os dados informados.'
    }
    return err.message
  }
  return 'Não foi possível conectar à API. Tente novamente.'
}

async function submitLogin(): Promise<void> {
  error.value = ''
  loading.value = true
  try {
    await login({ email: loginEmail.value, password: loginPassword.value })
  } catch (err) {
    error.value = errorMessage(err)
  } finally {
    loading.value = false
  }
}

async function submitRegister(): Promise<void> {
  error.value = ''
  loading.value = true
  try {
    await registerCompany({
      company_name: companyName.value,
      cnpj: cnpj.value || undefined,
      admin_name: adminName.value,
      admin_email: adminEmail.value,
      password: adminPassword.value,
    })
  } catch (err) {
    error.value = errorMessage(err)
  } finally {
    loading.value = false
  }
}

function switchMode(nextMode: 'login' | 'register'): void {
  mode.value = nextMode
  error.value = ''
}
</script>

<template>
  <main class="min-h-screen bg-slate-950 text-slate-100">
    <div class="mx-auto flex min-h-screen max-w-5xl flex-col justify-center gap-8 px-6 py-12">
      <header class="space-y-3">
        <p class="text-sm font-medium tracking-[0.2em] text-sky-400 uppercase">Escala</p>
        <h1 class="text-3xl font-bold tracking-tight sm:text-4xl">
          Gestão de Escalas Trabalhistas
        </h1>
        <p class="max-w-2xl text-slate-300">
          Acesse sua empresa para gerenciar equipes e escalas em conformidade com a legislação
          trabalhista.
        </p>
      </header>

      <section class="rounded-2xl border border-slate-800 bg-slate-900/60 p-6 sm:p-8">
        <div class="mb-6 flex gap-2 rounded-xl bg-slate-950/60 p-1">
          <button
            type="button"
            class="flex-1 rounded-lg px-4 py-2 text-sm font-medium transition"
            :class="mode === 'login' ? 'bg-sky-500 text-slate-950' : 'text-slate-300 hover:text-white'"
            @click="switchMode('login')"
          >
            Entrar
          </button>
          <button
            type="button"
            class="flex-1 rounded-lg px-4 py-2 text-sm font-medium transition"
            :class="mode === 'register' ? 'bg-sky-500 text-slate-950' : 'text-slate-300 hover:text-white'"
            @click="switchMode('register')"
          >
            Cadastrar empresa
          </button>
        </div>

        <p
          v-if="error"
          class="mb-4 rounded-lg border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-sm text-rose-200"
          role="alert"
        >
          {{ error }}
        </p>

        <form v-if="mode === 'login'" class="space-y-4" @submit.prevent="submitLogin">
          <div>
            <label for="login-email" class="mb-1 block text-sm font-medium text-slate-300">
              E-mail
            </label>
            <input
              id="login-email"
              v-model="loginEmail"
              type="email"
              required
              autocomplete="email"
              class="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100 outline-none focus:border-sky-500"
            />
          </div>
          <div>
            <label for="login-password" class="mb-1 block text-sm font-medium text-slate-300">
              Senha
            </label>
            <input
              id="login-password"
              v-model="loginPassword"
              type="password"
              required
              autocomplete="current-password"
              class="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100 outline-none focus:border-sky-500"
            />
          </div>
          <button
            type="submit"
            :disabled="loading"
            class="w-full rounded-lg bg-sky-500 px-4 py-2.5 font-semibold text-slate-950 transition hover:bg-sky-400 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {{ loading ? 'Entrando...' : 'Entrar' }}
          </button>
        </form>

        <form v-else class="space-y-4" @submit.prevent="submitRegister">
          <div class="grid gap-4 sm:grid-cols-2">
            <div>
              <label for="company-name" class="mb-1 block text-sm font-medium text-slate-300">
                Nome da empresa
              </label>
              <input
                id="company-name"
                v-model="companyName"
                type="text"
                required
                class="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100 outline-none focus:border-sky-500"
              />
            </div>
            <div>
              <label for="company-cnpj" class="mb-1 block text-sm font-medium text-slate-300">
                CNPJ (opcional)
              </label>
              <input
                id="company-cnpj"
                v-model="cnpj"
                type="text"
                class="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100 outline-none focus:border-sky-500"
              />
            </div>
          </div>
          <div>
            <label for="admin-name" class="mb-1 block text-sm font-medium text-slate-300">
              Seu nome
            </label>
            <input
              id="admin-name"
              v-model="adminName"
              type="text"
              required
              class="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100 outline-none focus:border-sky-500"
            />
          </div>
          <div>
            <label for="admin-email" class="mb-1 block text-sm font-medium text-slate-300">
              Seu e-mail
            </label>
            <input
              id="admin-email"
              v-model="adminEmail"
              type="email"
              required
              autocomplete="email"
              class="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100 outline-none focus:border-sky-500"
            />
          </div>
          <div>
            <label for="admin-password" class="mb-1 block text-sm font-medium text-slate-300">
              Senha (mínimo de 8 caracteres)
            </label>
            <input
              id="admin-password"
              v-model="adminPassword"
              type="password"
              required
              minlength="8"
              autocomplete="new-password"
              class="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100 outline-none focus:border-sky-500"
            />
          </div>
          <button
            type="submit"
            :disabled="loading"
            class="w-full rounded-lg bg-sky-500 px-4 py-2.5 font-semibold text-slate-950 transition hover:bg-sky-400 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {{ loading ? 'Cadastrando...' : 'Cadastrar empresa' }}
          </button>
        </form>
      </section>

      <LegalNotice />
    </div>
  </main>
</template>
