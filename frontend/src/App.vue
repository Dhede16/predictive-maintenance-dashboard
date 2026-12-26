<script setup>
import { onMounted, ref } from 'vue'
import { api } from './api'
import DashboardView from './components/DashboardView.vue'
import PredictView from './components/PredictView.vue'
import HistoryView from './components/HistoryView.vue'

const activeTab = ref('dashboard')
const summary = ref(null)
const modelInfo = ref(null)
const loading = ref(false)
const apiError = ref('')
const refreshKey = ref(0)

async function loadOverview() {
  loading.value = true
  apiError.value = ''
  try {
    const [sum, info] = await Promise.all([api.dashboardSummary(), api.modelInfo()])
    summary.value = sum
    modelInfo.value = info
  } catch (err) {
    apiError.value = `Gagal terhubung ke API backend: ${err.message}`
  } finally {
    loading.value = false
  }
}

function onPredicted() {
  refreshKey.value += 1
  loadOverview()
}

onMounted(loadOverview)
</script>

<template>
  <div class="min-h-screen">
    <!-- Top Header echoing refrence-ui/device-management.png -->
    <header class="sticky top-0 z-20 border-b border-slate-200 bg-white/95 backdrop-blur">
      <div class="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6">
        <div class="flex items-center gap-3">
          <div class="flex h-9 w-9 items-center justify-center rounded-xl bg-blue-600 text-sm font-bold text-white">
            PM
          </div>
          <div>
            <div class="text-sm font-bold leading-tight text-slate-900">AI4I 2020 Predictive Maintenance</div>
            <div class="text-[11px] text-slate-500">Dashboard Monitoring Mesin Tambang</div>
          </div>
        </div>

        <nav class="flex items-center gap-1 rounded-xl bg-slate-100 p-1">
          <button
            v-for="tab in [
              { id: 'dashboard', label: 'Dashboard' },
              { id: 'predict', label: 'Prediksi' },
              { id: 'history', label: 'Riwayat & Alert' },
            ]"
            :key="tab.id"
            @click="activeTab = tab.id"
            class="rounded-lg px-3.5 py-1.5 text-sm font-medium transition"
            :class="
              activeTab === tab.id
                ? 'bg-white text-blue-600 shadow-sm'
                : 'text-slate-600 hover:text-slate-900'
            "
          >
            {{ tab.label }}
          </button>
        </nav>

        <div class="hidden items-center gap-2 sm:flex">
          <span
            v-if="modelInfo?.best_model"
            class="rounded-full border border-emerald-200 bg-emerald-50 px-3 py-1 text-xs font-medium text-emerald-700"
          >
            ● Model: {{ modelInfo.best_model }}
          </span>
        </div>
      </div>
    </header>

    <main class="mx-auto max-w-7xl px-4 py-6 sm:px-6">
      <div
        v-if="apiError"
        class="mb-4 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700"
      >
        {{ apiError }}
      </div>

      <DashboardView
        v-if="activeTab === 'dashboard'"
        :summary="summary"
        :model-info="modelInfo"
        :loading="loading"
        @navigate="activeTab = $event"
        @refresh="loadOverview"
      />
      <PredictView v-else-if="activeTab === 'predict'" @predicted="onPredicted" />
      <HistoryView v-else :refresh-key="refreshKey" />
    </main>
  </div>
</template>
