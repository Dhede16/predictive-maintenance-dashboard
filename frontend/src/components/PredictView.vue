<script setup>
import { reactive, ref } from 'vue'
import { api } from '../api'

const emit = defineEmits(['predicted'])

const mode = ref('manual')
const loading = ref(false)
const error = ref('')
const result = ref(null)
const batchResult = ref(null)
const selectedFile = ref(null)

const form = reactive({
  product_id: '',
  type: 'M',
  air_temp_k: 300.0,
  process_temp_k: 310.0,
  rotational_speed_rpm: 1500,
  torque_nm: 40.0,
  tool_wear_min: 100,
})

async function submitManual() {
  error.value = ''
  result.value = null
  loading.value = true
  try {
    const res = await api.predictSingle({
      product_id: form.product_id || null,
      type: form.type,
      air_temp_k: Number(form.air_temp_k),
      process_temp_k: Number(form.process_temp_k),
      rotational_speed_rpm: Math.round(Number(form.rotational_speed_rpm)),
      torque_nm: Number(form.torque_nm),
      tool_wear_min: Math.round(Number(form.tool_wear_min)),
    })
    result.value = res
    emit('predicted')
  } catch (err) {
    error.value = err.message
  } finally {
    loading.value = false
  }
}

function onFileChange(e) {
  selectedFile.value = e.target.files?.[0] || null
  error.value = ''
}

async function submitBatch() {
  if (!selectedFile.value) {
    error.value = 'Pilih file .csv, .xlsx, atau .xls terlebih dahulu.'
    return
  }
  error.value = ''
  batchResult.value = null
  loading.value = true
  try {
    const res = await api.predictBatch(selectedFile.value)
    batchResult.value = res
    emit('predicted')
  } catch (err) {
    error.value = err.message
  } finally {
    loading.value = false
  }
}

function applyPreset(kind) {
  if (kind === 'normal') {
    Object.assign(form, {
      product_id: 'M-DEMO-OK',
      type: 'M',
      air_temp_k: 298.5,
      process_temp_k: 309.0,
      rotational_speed_rpm: 1550,
      torque_nm: 38.0,
      tool_wear_min: 40,
    })
  } else {
    Object.assign(form, {
      product_id: 'L-DEMO-RISK',
      type: 'L',
      air_temp_k: 303.5,
      process_temp_k: 311.8,
      rotational_speed_rpm: 1280,
      torque_nm: 64.5,
      tool_wear_min: 225,
    })
  }
}

function riskColors(level) {
  if (level === 'Tinggi') return 'border-red-200 bg-red-50 text-red-800'
  if (level === 'Sedang') return 'border-amber-200 bg-amber-50 text-amber-800'
  return 'border-emerald-200 bg-emerald-50 text-emerald-800'
}

function badgeClass(level) {
  if (level === 'Tinggi') return 'bg-red-100 text-red-700'
  if (level === 'Sedang') return 'bg-amber-100 text-amber-700'
  return 'bg-emerald-100 text-emerald-700'
}
</script>

<template>
  <div class="mx-auto max-w-4xl space-y-5">
    <!-- Clean card echoing refrence-ui/failure-predict.png -->
    <div class="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8">
      <div class="text-center">
        <h2 class="text-2xl font-bold text-slate-900">Predictive Maintenance</h2>
        <p class="mt-1 text-sm text-slate-500">
          Masukkan parameter sensor secara manual atau unggah file CSV / Excel untuk prediksi massal.
        </p>
      </div>

      <!-- Mode tabs -->
      <div class="mx-auto mt-6 flex max-w-sm rounded-xl bg-slate-100 p-1">
        <button
          @click="mode = 'manual'; error = ''"
          class="flex-1 rounded-lg py-2 text-sm font-medium transition"
          :class="mode === 'manual' ? 'bg-white text-slate-900 shadow-sm' : 'text-slate-500 hover:text-slate-700'"
        >
          Input Manual
        </button>
        <button
          @click="mode = 'batch'; error = ''"
          class="flex-1 rounded-lg py-2 text-sm font-medium transition"
          :class="mode === 'batch' ? 'bg-white text-slate-900 shadow-sm' : 'text-slate-500 hover:text-slate-700'"
        >
          Import CSV / Excel
        </button>
      </div>

      <div
        v-if="error"
        class="mt-5 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700"
      >
        {{ error }}
      </div>

      <!-- Manual Form -->
      <form v-if="mode === 'manual'" @submit.prevent="submitManual" class="mt-6 space-y-4">
        <div class="flex flex-wrap justify-end gap-2">
          <button
            type="button"
            @click="applyPreset('normal')"
            class="rounded-md border border-slate-200 px-2.5 py-1 text-xs font-medium text-slate-600 hover:bg-slate-50"
          >
            Contoh Normal
          </button>
          <button
            type="button"
            @click="applyPreset('risk')"
            class="rounded-md border border-amber-200 bg-amber-50 px-2.5 py-1 text-xs font-medium text-amber-700 hover:bg-amber-100"
          >
            Contoh Risiko Tinggi
          </button>
        </div>

        <div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div>
            <label class="mb-1 block text-xs font-semibold text-slate-600">Product ID (Opsional)</label>
            <input
              v-model="form.product_id"
              type="text"
              placeholder="Contoh: M14860"
              class="w-full rounded-lg border border-slate-300 px-3.5 py-2.5 text-sm outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-100"
            />
          </div>
          <div>
            <label class="mb-1 block text-xs font-semibold text-slate-600">Type Produk</label>
            <select
              v-model="form.type"
              class="w-full rounded-lg border border-slate-300 bg-white px-3.5 py-2.5 text-sm outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-100"
            >
              <option value="L">L (Low — 60% populasi)</option>
              <option value="M">M (Medium — 30% populasi)</option>
              <option value="H">H (High — 10% populasi)</option>
            </select>
          </div>
          <div>
            <label class="mb-1 block text-xs font-semibold text-slate-600">Air temperature [K]</label>
            <input
              v-model="form.air_temp_k"
              type="number"
              step="0.1"
              required
              class="w-full rounded-lg border border-slate-300 px-3.5 py-2.5 text-sm outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-100"
            />
          </div>
          <div>
            <label class="mb-1 block text-xs font-semibold text-slate-600">Process temperature [K]</label>
            <input
              v-model="form.process_temp_k"
              type="number"
              step="0.1"
              required
              class="w-full rounded-lg border border-slate-300 px-3.5 py-2.5 text-sm outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-100"
            />
          </div>
          <div>
            <label class="mb-1 block text-xs font-semibold text-slate-600">Rotational speed [rpm]</label>
            <input
              v-model="form.rotational_speed_rpm"
              type="number"
              step="1"
              required
              class="w-full rounded-lg border border-slate-300 px-3.5 py-2.5 text-sm outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-100"
            />
          </div>
          <div>
            <label class="mb-1 block text-xs font-semibold text-slate-600">Torque [Nm]</label>
            <input
              v-model="form.torque_nm"
              type="number"
              step="0.1"
              required
              class="w-full rounded-lg border border-slate-300 px-3.5 py-2.5 text-sm outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-100"
            />
          </div>
          <div class="sm:col-span-2">
            <label class="mb-1 block text-xs font-semibold text-slate-600">Tool wear [min]</label>
            <input
              v-model="form.tool_wear_min"
              type="number"
              step="1"
              required
              class="w-full rounded-lg border border-slate-300 px-3.5 py-2.5 text-sm outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-100"
            />
          </div>
        </div>

        <button
          type="submit"
          :disabled="loading"
          class="w-full rounded-xl bg-blue-600 py-3 text-sm font-semibold text-white transition hover:bg-blue-700 disabled:opacity-60"
        >
          {{ loading ? 'Memproses Prediksi...' : 'Check Maintenance Need' }}
        </button>
      </form>

      <!-- Batch Upload -->
      <div v-else class="mt-6 space-y-4">
        <div class="rounded-xl border-2 border-dashed border-slate-300 bg-slate-50 p-6 text-center">
          <p class="text-sm font-medium text-slate-700">Unggah file CSV, XLSX, atau XLS</p>
          <p class="mt-1 text-xs text-slate-500">
            Kolom wajib: <code>Type</code>, <code>Air temperature [K]</code>,
            <code>Process temperature [K]</code>, <code>Rotational speed [rpm]</code>,
            <code>Torque [Nm]</code>, <code>Tool wear [min]</code>. Maks 5 MB / 10.000 baris.
          </p>
          <input
            type="file"
            accept=".csv,.xlsx,.xls"
            @change="onFileChange"
            class="mx-auto mt-4 block text-sm text-slate-600 file:mr-3 file:rounded-lg file:border-0 file:bg-blue-50 file:px-4 file:py-2 file:text-sm file:font-medium file:text-blue-700 hover:file:bg-blue-100"
          />
          <p v-if="selectedFile" class="mt-2 text-xs text-slate-600">
            File dipilih: <b>{{ selectedFile.name }}</b>
          </p>
        </div>
        <button
          @click="submitBatch"
          :disabled="loading"
          class="w-full rounded-xl bg-blue-600 py-3 text-sm font-semibold text-white transition hover:bg-blue-700 disabled:opacity-60"
        >
          {{ loading ? 'Memproses Batch...' : 'Jalankan Prediksi Massal' }}
        </button>
      </div>
    </div>

    <!-- Single Result -->
    <div
      v-if="mode === 'manual' && result"
      class="rounded-2xl border p-6 shadow-sm"
      :class="riskColors(result.risk_level)"
    >
      <div class="flex flex-wrap items-center justify-between gap-4">
        <div>
          <p class="text-xs font-semibold uppercase tracking-wide opacity-75">Hasil Prediksi #{{ result.id }}</p>
          <h3 class="mt-1 text-2xl font-bold">{{ result.label }}</h3>
          <p class="text-sm opacity-90">
            Level Risiko: <b>{{ result.risk_level }}</b> · Model: <b>{{ result.model_name }}</b>
            <span v-if="result.alert" class="ml-2 font-semibold">⚠ Early Warning Aktif</span>
          </p>
        </div>
        <div class="text-right">
          <div class="text-xs uppercase opacity-75">Risk Score</div>
          <div class="text-4xl font-extrabold">{{ (result.risk_score * 100).toFixed(2) }}%</div>
        </div>
      </div>

      <div
        v-if="result.out_of_range_warnings?.length"
        class="mt-4 rounded-lg border border-amber-300 bg-white/80 p-3 text-xs text-amber-800"
      >
        <p class="font-semibold">Peringatan Out-of-Range (di luar rentang data training):</p>
        <ul class="mt-1 list-disc pl-5">
          <li v-for="w in result.out_of_range_warnings" :key="w">{{ w }}</li>
        </ul>
      </div>
    </div>

    <!-- Batch Result -->
    <div
      v-if="mode === 'batch' && batchResult"
      class="space-y-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm"
    >
      <div class="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 class="text-base font-bold text-slate-900">Ringkasan Batch: {{ batchResult.filename }}</h3>
          <p class="text-xs text-slate-500">
            Batch #{{ batchResult.batch_id }} · {{ batchResult.total_rows }} baris diproses dan disimpan ke database.
          </p>
        </div>
        <span
          v-if="batchResult.out_of_range_count > 0"
          class="rounded-full bg-amber-100 px-3 py-1 text-xs font-medium text-amber-800"
        >
          {{ batchResult.out_of_range_count }} baris out-of-range
        </span>
      </div>

      <div class="grid grid-cols-3 gap-3 text-center">
        <div class="rounded-xl bg-emerald-50 p-3">
          <div class="text-xs text-emerald-700">Normal (Rendah)</div>
          <div class="text-2xl font-bold text-emerald-800">{{ batchResult.normal_count }}</div>
        </div>
        <div class="rounded-xl bg-amber-50 p-3">
          <div class="text-xs text-amber-700">Waspada (Sedang)</div>
          <div class="text-2xl font-bold text-amber-800">{{ batchResult.medium_count }}</div>
        </div>
        <div class="rounded-xl bg-red-50 p-3">
          <div class="text-xs text-red-700">Kritis (Tinggi)</div>
          <div class="text-2xl font-bold text-red-800">{{ batchResult.high_count }}</div>
        </div>
      </div>

      <div class="overflow-x-auto">
        <table class="w-full text-left text-xs">
          <thead class="border-b border-slate-200 text-slate-500">
            <tr>
              <th class="py-2 pr-2">#</th>
              <th class="py-2 px-2">Product ID</th>
              <th class="py-2 px-2">Type</th>
              <th class="py-2 px-2">Torque</th>
              <th class="py-2 px-2">Tool Wear</th>
              <th class="py-2 px-2">Risk Score</th>
              <th class="py-2 pl-2">Level</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-slate-100">
            <tr v-for="r in batchResult.preview" :key="r.row">
              <td class="py-2 pr-2 text-slate-400">{{ r.row }}</td>
              <td class="py-2 px-2 font-medium text-slate-800">{{ r.product_id || '-' }}</td>
              <td class="py-2 px-2">{{ r.type }}</td>
              <td class="py-2 px-2">{{ r.torque_nm }} Nm</td>
              <td class="py-2 px-2">{{ r.tool_wear_min }} min</td>
              <td class="py-2 px-2 font-semibold">{{ (r.risk_score * 100).toFixed(2) }}%</td>
              <td class="py-2 pl-2">
                <span class="rounded-full px-2 py-0.5 font-medium" :class="badgeClass(r.risk_level)">
                  {{ r.risk_level }}
                </span>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>
</template>
