<script setup lang="ts">
import type { RuleViolation } from '../api/schedules'

withDefaults(
  defineProps<{
    violations: RuleViolation[]
    compact?: boolean
  }>(),
  { compact: false },
)
</script>

<template>
  <ul class="space-y-2">
    <li
      v-for="(violation, index) in violations"
      :key="`${violation.code}-${violation.employee_id ?? 'shift'}-${index}`"
      class="rounded-lg border px-3 py-2 text-sm"
      :class="
        violation.severity === 'ERROR'
          ? 'border-rose-500/40 bg-rose-500/10 text-rose-100'
          : 'border-amber-500/40 bg-amber-500/10 text-amber-100'
      "
    >
      <div class="flex flex-wrap items-center gap-2">
        <span
          class="rounded-full px-2 py-0.5 text-[11px] font-semibold"
          :class="
            violation.severity === 'ERROR'
              ? 'bg-rose-500/20 text-rose-200'
              : 'bg-amber-500/20 text-amber-200'
          "
        >
          {{ violation.severity }}
        </span>
        <span class="font-medium">{{ violation.legal_reference }}</span>
        <span v-if="violation.employee_name" class="text-xs opacity-80">
          {{ violation.employee_name }}
        </span>
        <span class="text-[11px] opacity-60">{{ violation.code }}</span>
      </div>
      <p class="mt-1" :class="compact ? 'text-xs' : ''">{{ violation.message }}</p>
    </li>
  </ul>
</template>
