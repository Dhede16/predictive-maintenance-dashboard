<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import {
  BarController,
  BarElement,
  CategoryScale,
  Chart,
  Filler,
  Legend,
  LinearScale,
  LineController,
  LineElement,
  PointElement,
  Tooltip,
} from 'chart.js'
import GaugeCard from './GaugeCard.vue'

Chart.register(
  BarController,
  BarElement,
  LineController,
  LineElement,
  PointElement,
  CategoryScale,
  LinearScale,
  Tooltip,
  Legend,
  Filler
)

const props = defineProps({
  summary: { type: Object, default: null },
  modelInfo: { type: Object, default: null },
  loading: { type: Boolean, default: false },
})

const emit = defineEmits(['navigate', 'refresh'])

const histCanvas = ref(null)
const tempCanvas = ref(null)
let histChart = null
let tempChart = null

const total = computed(() => props.summary?.total_predictions || 0)
const counts = computed(() => props.summary?.counts || { Rendah: 0, Sedang: 0, Tinggi: 0 })
const pct = (n) => (total.value > 0 ? Math.round((n / total.value) * 100) : 0)

const modelRows = computed(() => {
  const models = props.modelInfo?.models || {}
  return Object.entries(models).map(([name, m]) => ({
    name,
    isBest: name === props.modelInfo?.best_model,
    ...m,
  }))
})

const featureImportance = computed(() => props.modelInfo?.feature_importance || [])

function renderCharts() {
  if (histCanvas.value && props.summary?.risk_histogram) {
    if (histChart) histChart.destroy()
    const { labels, values } = props.summary.risk_histogram
    histChart = new Chart(histCanvas.value, {
      type: 'bar',
      data: {
        labels,
        datasets: [
          {
            label: 'Jumlah Prediksi',
            data: values,
            backgroundColor: labels.map((_, i) => (i >= 6 ? '#ef4444' : i >= 2 ? '#f59e0b' : '#2563eb')),
            borderRadius: 6,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { display: false } },
        scales: {
          y: { beginAtZero: true, ticks: { precision: 0 }, grid: { color: '#f1f5f9' } },
          x: { grid: { display: false } },
        },
      },
    })
  }

  if (tempCanvas.value) {
    if (tempChart) tempChart.destroy()
    const trend = props.summary?.recent_trend || []
    tempChart = new Chart(tempCanvas.value, {
      type: 'line',
      data: {
        labels: trend.map((r, i) => r.product_id || `#${i + 1}`),
        datasets: [
          {
            label: 'Air Temp (K)',
            data: trend.map((r) => r.air_temp_k),
            borderColor: '#0ea5e9',
            backgroundColor: '#0ea5e91a',
            tension: 0.35,
            fill: true,
          },
          {
            label: 'Process Temp (K)',
            data: trend.map((r) => r.process_temp_k),
            borderColor: '#f59e0b',
            backgroundColor: 'transparent',
            tension: 0.35,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { position: 'top', align: 'end' } },
        scales: {
          y: { grid: { color: '#f1f5f9' } },
          x: { grid: { display: false } },
        },
      },
    })
  }
}

onMounted(renderCharts)
watch(() => props.summary, renderCharts, { deep: true })
onBeforeUnmount(() => {
  histChart?.destroy()
  tempChart?.destroy()
})

function riskBadgeClass(level) {
  if (level === 'Tinggi') return 'bg-red-50 text-red-700 border border-red-200'
  if (level === 'Sedang') return 'bg-amber-50 text-amber-700 border border-amber-200'
  return 'bg-emerald-50 text-emerald-700 border border-emerald-200'
}
</script>

<template>
  <div class="space-y-5">
    <!-- Top Header Strip -->
    <div class="flex flex-wrap items-center justify-between gap-3">
      <div>
        <h2 class="text-xl font-bold text-slate-900">AI-Powered Machine Maintenance & Monitoring</h2>
        <p class="text-sm text-slate-500">
          Ringkasan status risiko mesin tambang (AI4I 2020) — {{ total }} total prediksi tersimpan.
        </p>
      </div>
      <div class="flex items-center gap-2">
        <button
          @click="emit('refresh')"
          class="rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
        >
          {{ loading ? 'Memuat...' : 'Refresh' }}
        </button>
        <button
          @click="emit('navigate', 'predict')"
          class="rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700"
        >
          + Prediksi Baru
        </button>
      </div>
    </div>

    <!-- Main 2-column layout echoing refrence-ui/dashboard.png -->
    <div class="grid grid-cols-1 gap-5 xl:grid-cols-12">
      <!-- Left/Center: Gauges + Charts -->
      <div class="space-y-5 xl:col-span-8">
        <div class="grid grid-cols-1 gap-4 sm:grid-cols-3">
          <GaugeCard
            title="Normal (Rendah)"
            :value="pct(counts.Rendah)"
            :max="100"
            unit="%"
            badge="Healthy"
            color="#10b981"
            :subtitle="`${counts.Rendah} dari ${total} prediksi`"
          />
          <GaugeCard
            title="Waspada (Sedang)"
            :value="pct(counts.Sedang)"
            :max="100"
            unit="%"
            badge="At Risk"
            color="#f59e0b"
            :subtitle="`${counts.Sedang} dari ${total} prediksi`"
          />
          <GaugeCard
            title="Kritis (Tinggi)"
            :value="pct(counts.Tinggi)"
            :max="100"
            unit="%"
            badge="Alert"
            color="#ef4444"
            :subtitle="`${counts.Tinggi} berpotensi gagal`"
          />
        </div>

        <div class="grid grid-cols-1 gap-4 lg:grid-cols-2">
          <div class="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
            <div class="mb-3 flex items-center justify-between">
              <h3 class="text-sm font-semibold text-slate-800">Distribusi Probabilitas Risiko</h3>
              <span class="text-xs text-slate-400">0–100%</span>
            </div>
            <div class="h-56">
              <canvas ref="histCanvas" />
            </div>
          </div>

          <div class="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
            <div class="mb-3 flex items-center justify-between">
              <h3 class="text-sm font-semibold text-slate-800">Tren Suhu (15 Prediksi Terakhir)</h3>
              <span class="text-xs text-slate-400">Kelvin</span>
            </div>
            <div v-if="(summary?.recent_trend || []).length" class="h-56">
              <canvas ref="tempCanvas" />
            </div>
            <div v-else class="flex h-56 items-center justify-center text-sm text-slate-400">
              Belum ada data prediksi. Mulai dari menu Prediksi.
            </div>
          </div>
        </div>

        <!-- Model comparison table -->
        <div class="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
          <div class="mb-3 flex flex-wrap items-center justify-between gap-2">
            <h3 class="text-sm font-semibold text-slate-800">Perbandingan Evaluasi 3 Model (Test Set)</h3>
            <span v-if="summary?.thresholds" class="text-xs text-slate-500">
              Threshold aktif: Waspada ≥ <b>{{ (summary.thresholds.T_medium * 100).toFixed(1) }}%</b>,
              Kritis ≥ <b>{{ (summary.thresholds.T_high * 100).toFixed(1) }}%</b>
            </span>
          </div>
          <div class="overflow-x-auto">
            <table class="w-full text-left text-sm">
              <thead class="border-b border-slate-200 text-xs uppercase text-slate-500">
                <tr>
                  <th class="py-2 pr-3">Model</th>
                  <th class="py-2 px-3">PR-AUC</th>
                  <th class="py-2 px-3">F1-Score</th>
                  <th class="py-2 px-3">Precision</th>
                  <th class="py-2 px-3">Recall</th>
                  <th class="py-2 pl-3">Accuracy</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-slate-100">
                <tr v-for="row in modelRows" :key="row.name" :class="row.isBest ? 'bg-blue-50/60' : ''">
                  <td class="py-2.5 pr-3 font-medium text-slate-800">
                    {{ row.name }}
                    <span
                      v-if="row.isBest"
                      class="ml-1.5 rounded bg-blue-600 px-1.5 py-0.5 text-[10px] font-semibold uppercase text-white"
                    >
                      Aktif
                    </span>
                  </td>
                  <td class="py-2.5 px-3 font-semibold text-slate-900">{{ (row.pr_auc * 100).toFixed(2) }}%</td>
                  <td class="py-2.5 px-3">{{ (row.f1 * 100).toFixed(2) }}%</td>
                  <td class="py-2.5 px-3">{{ (row.precision * 100).toFixed(2) }}%</td>
                  <td class="py-2.5 px-3">{{ (row.recall * 100).toFixed(2) }}%</td>
                  <td class="py-2.5 pl-3 text-slate-500">{{ (row.accuracy * 100).toFixed(2) }}%</td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </div>

      <!-- Right: Abnormal Readings + Feature Importance -->
      <div class="space-y-5 xl:col-span-4">
        <div class="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
          <div class="mb-3 flex items-center justify-between">
            <h3 class="text-sm font-semibold text-slate-800">Early Warning / Abnormal Readings</h3>
            <button
              @click="emit('navigate', 'history')"
              class="text-xs font-medium text-blue-600 hover:underline"
            >
              Lihat semua
            </button>
          </div>
          <div v-if="(summary?.recent_alerts || []).length" class="space-y-2.5">
            <div
              v-for="a in summary.recent_alerts"
              :key="a.id"
              class="rounded-lg border border-slate-100 bg-slate-50/80 p-3"
            >
              <div class="flex items-center justify-between gap-2">
                <span class="truncate text-sm font-semibold text-slate-800">
                  {{ a.product_id || `Prediksi #${a.id}` }}
                  <span class="ml-1 text-xs font-normal text-slate-500">Type {{ a.type }}</span>
                </span>
                <span class="rounded-full px-2 py-0.5 text-[11px] font-medium" :class="riskBadgeClass(a.risk_level)">
                  {{ a.risk_level }}
                </span>
              </div>
              <div class="mt-1 flex items-center justify-between text-xs text-slate-500">
                <span>Risiko: <b class="text-slate-800">{{ (a.risk_score * 100).toFixed(1) }}%</b></span>
                <span>Torsi {{ a.torque_nm }} Nm · Wear {{ a.tool_wear_min }}m</span>
              </div>
            </div>
          </div>
          <div v-else class="rounded-lg border border-dashed border-slate-200 p-6 text-center text-sm text-slate-400">
            Tidak ada peringatan risiko sedang/tinggi saat ini.
          </div>
        </div>

        <div class="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
          <div class="mb-3">
            <h3 class="text-sm font-semibold text-slate-800">AI Insights — Feature Importance</h3>
            <p class="text-xs text-slate-500">
              Faktor paling berpengaruh pada model <b class="text-slate-700">{{ modelInfo?.best_model }}</b>.
            </p>
          </div>
          <div class="space-y-3">
            <div v-for="fi in featureImportance" :key="fi.feature">
              <div class="mb-1 flex justify-between text-xs">
                <span class="font-medium text-slate-700">{{ fi.feature }}</span>
                <span class="font-semibold text-slate-900">{{ (fi.importance * 100).toFixed(1) }}%</span>
              </div>
              <div class="h-2 w-full overflow-hidden rounded-full bg-slate-100">
                <div
                  class="h-full rounded-full bg-blue-600 transition-all"
                  :style="{ width: `${Math.max(3, Math.round(fi.importance * 100 * 3))}%`, maxWidth: '100%' }"
                />
              </div>
            </div>
          </div>
        </div>

        <div class="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
          <h3 class="mb-2 text-sm font-semibold text-slate-800">Statistik Rata-rata Sensor</h3>
          <div class="grid grid-cols-2 gap-3 text-xs">
            <div class="rounded-lg bg-slate-50 p-2.5">
              <div class="text-slate-500">Air Temp</div>
              <div class="mt-0.5 text-base font-bold text-slate-900">
                {{ summary?.avg_sensors?.air_temp_k || 0 }} K
              </div>
            </div>
            <div class="rounded-lg bg-slate-50 p-2.5">
              <div class="text-slate-500">Process Temp</div>
              <div class="mt-0.5 text-base font-bold text-slate-900">
                {{ summary?.avg_sensors?.process_temp_k || 0 }} K
              </div>
            </div>
            <div class="rounded-lg bg-slate-50 p-2.5">
              <div class="text-slate-500">Torque</div>
              <div class="mt-0.5 text-base font-bold text-slate-900">
                {{ summary?.avg_sensors?.torque_nm || 0 }} Nm
              </div>
            </div>
            <div class="rounded-lg bg-slate-50 p-2.5">
              <div class="text-slate-500">Tool Wear</div>
              <div class="mt-0.5 text-base font-bold text-slate-900">
                {{ summary?.avg_sensors?.tool_wear_min || 0 }} min
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>
