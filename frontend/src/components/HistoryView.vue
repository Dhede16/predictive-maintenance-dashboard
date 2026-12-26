<script setup>
import { onMounted, reactive, ref, watch } from 'vue'
import { api } from '../api'

const props = defineProps({
  refreshKey: { type: Number, default: 0 },
})

const loading = ref(false)
const error = ref('')
const data = ref({ items: [], total: 0, page: 1, limit: 15, total_pages: 1 })

const filters = reactive({
  search: '',
  risk_level: '',
  source: '',
  date_from: '',
  date_to: '',
  page: 1,
  limit: 15,
})

async function fetchHistory() {
  loading.value = true
  error.value = ''
  try {
    data.value = await api.listPredictions(filters)
  } catch (err) {
    error.value = err.message
  } finally {
    loading.value = false
  }
}

function applyFilters() {
  filters.page = 1
  fetchHistory()
}

function clearFilters() {
  filters.search = ''
  filters.risk_level = ''
  filters.source = ''
  filters.date_from = ''
  filters.date_to = ''
  filters.page = 1
  fetchHistory()
}

function goPage(p) {
  if (p < 1 || p > data.value.total_pages) return
  filters.page = p
  fetchHistory()
}

function exportCsv() {
  if (!data.value.items.length) return
  const headers = [
    'id', 'created_at', 'source', 'product_id', 'type',
    'air_temp_k', 'process_temp_k', 'rotational_speed_rpm',
    'torque_nm', 'tool_wear_min', 'label', 'risk_score', 'risk_level', 'model_name',
  ]
  const rows = data.value.items.map((item) =>
    headers.map((h) => JSON.stringify(item[h] ?? '')).join(',')
  )
  const blob = new Blob([[headers.join(','), ...rows].join('\n')], { type: 'text/csv;charset=utf-8;' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = `riwayat_prediksi_page${filters.page}.csv`
  a.click()
  URL.revokeObjectURL(url)
}

function riskBadge(level) {
  if (level === 'Tinggi') return 'bg-red-50 text-red-700 border border-red-200'
  if (level === 'Sedang') return 'bg-amber-50 text-amber-700 border border-amber-200'
  return 'bg-emerald-50 text-emerald-700 border border-emerald-200'
}

onMounted(fetchHistory)
watch(() => props.refreshKey, fetchHistory)
</script>

<template>
  <div class="space-y-4">
    <div class="flex flex-wrap items-center justify-between gap-3">
      <div>
        <h2 class="text-xl font-bold text-slate-900">Riwayat Prediksi & Peringatan Dini</h2>
        <p class="text-sm text-slate-500">Total {{ data.total }} catatan tersimpan di database.</p>
      </div>
      <div class="flex items-center gap-2">
        <button
          @click="exportCsv"
          :disabled="!data.items.length"
          class="rounded-lg border border-slate-200 bg-white px-3.5 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
        >
          Export CSV (Halaman Ini)
        </button>
        <button
          @click="fetchHistory"
          class="rounded-lg bg-blue-600 px-3.5 py-2 text-sm font-medium text-white hover:bg-blue-700"
        >
          Refresh
        </button>
      </div>
    </div>

    <!-- Filter bar echoing refrence-ui/device-management.png -->
    <div class="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
      <div class="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-6">
        <input
          v-model="filters.search"
          @keyup.enter="applyFilters"
          type="text"
          placeholder="Cari Product ID / nama file..."
          class="rounded-lg border border-slate-300 px-3 py-2 text-sm outline-none focus:border-blue-500 lg:col-span-2"
        />
        <select
          v-model="filters.risk_level"
          @change="applyFilters"
          class="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm outline-none focus:border-blue-500"
        >
          <option value="">Semua Level Risiko</option>
          <option value="Rendah">Rendah (Normal)</option>
          <option value="Sedang">Sedang (Waspada)</option>
          <option value="Tinggi">Tinggi (Kritis)</option>
        </select>
        <select
          v-model="filters.source"
          @change="applyFilters"
          class="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm outline-none focus:border-blue-500"
        >
          <option value="">Semua Sumber</option>
          <option value="manual">Manual</option>
          <option value="batch">Batch (Upload)</option>
        </select>
        <input
          v-model="filters.date_from"
          @change="applyFilters"
          type="date"
          class="rounded-lg border border-slate-300 px-3 py-2 text-sm outline-none focus:border-blue-500"
        />
        <div class="flex gap-2">
          <button
            @click="applyFilters"
            class="flex-1 rounded-lg bg-slate-900 px-3 py-2 text-sm font-medium text-white hover:bg-slate-800"
          >
            Filter
          </button>
          <button
            @click="clearFilters"
            class="rounded-lg border border-slate-200 px-3 py-2 text-sm text-slate-600 hover:bg-slate-50"
          >
            Reset
          </button>
        </div>
      </div>
    </div>

    <div v-if="error" class="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
      {{ error }}
    </div>

    <!-- Paginated table -->
    <div class="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
      <div class="overflow-x-auto">
        <table class="w-full text-left text-sm">
          <thead class="border-b border-slate-200 bg-slate-50 text-xs uppercase text-slate-500">
            <tr>
              <th class="px-4 py-3">Waktu</th>
              <th class="px-4 py-3">Sumber</th>
              <th class="px-4 py-3">Product ID</th>
              <th class="px-4 py-3">Type</th>
              <th class="px-4 py-3">Sensor Utama</th>
              <th class="px-4 py-3">Hasil</th>
              <th class="px-4 py-3">Risk Score</th>
              <th class="px-4 py-3">Level</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-slate-100">
            <tr v-if="loading">
              <td colspan="8" class="px-4 py-8 text-center text-slate-400">Memuat riwayat...</td>
            </tr>
            <tr v-else-if="!data.items.length">
              <td colspan="8" class="px-4 py-8 text-center text-slate-400">
                Belum ada data riwayat sesuai filter.
              </td>
            </tr>
            <tr v-for="item in data.items" :key="item.id" class="hover:bg-slate-50/70">
              <td class="whitespace-nowrap px-4 py-3 text-xs text-slate-500">{{ item.created_at }}</td>
              <td class="px-4 py-3">
                <span
                  class="rounded px-2 py-0.5 text-xs font-medium"
                  :class="item.source === 'batch' ? 'bg-indigo-50 text-indigo-700' : 'bg-slate-100 text-slate-700'"
                >
                  {{ item.source }}
                </span>
              </td>
              <td class="px-4 py-3 font-medium text-slate-800">{{ item.product_id || '-' }}</td>
              <td class="px-4 py-3 text-slate-600">{{ item.type }}</td>
              <td class="whitespace-nowrap px-4 py-3 text-xs text-slate-600">
                {{ item.torque_nm }} Nm · {{ item.tool_wear_min }}m · {{ item.rotational_speed_rpm }} rpm
              </td>
              <td class="px-4 py-3 font-medium text-slate-800">{{ item.label }}</td>
              <td class="px-4 py-3 font-semibold text-slate-900">{{ (item.risk_score * 100).toFixed(2) }}%</td>
              <td class="px-4 py-3">
                <span class="rounded-full px-2.5 py-0.5 text-xs font-medium" :class="riskBadge(item.risk_level)">
                  {{ item.risk_level }}
                </span>
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <div class="flex flex-wrap items-center justify-between gap-2 border-t border-slate-200 px-4 py-3 text-xs text-slate-500">
        <span>Halaman {{ data.page }} dari {{ data.total_pages }} ({{ data.total }} data)</span>
        <div class="flex items-center gap-1.5">
          <button
            @click="goPage(data.page - 1)"
            :disabled="data.page <= 1"
            class="rounded border border-slate-200 px-3 py-1 hover:bg-slate-50 disabled:opacity-40"
          >
            Prev
          </button>
          <button
            @click="goPage(data.page + 1)"
            :disabled="data.page >= data.total_pages"
            class="rounded border border-slate-200 px-3 py-1 hover:bg-slate-50 disabled:opacity-40"
          >
            Next
          </button>
        </div>
      </div>
    </div>
  </div>
</template>
