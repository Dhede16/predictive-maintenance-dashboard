<script setup>
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { ArcElement, Chart, DoughnutController, Tooltip } from 'chart.js'

Chart.register(DoughnutController, ArcElement, Tooltip)

const props = defineProps({
  title: { type: String, required: true },
  value: { type: Number, default: 0 },
  max: { type: Number, default: 100 },
  unit: { type: String, default: '' },
  badge: { type: String, default: '' },
  color: { type: String, default: '#2563eb' },
  subtitle: { type: String, default: '' },
})

const canvasRef = ref(null)
let chart = null

function render() {
  if (!canvasRef.value) return
  if (chart) chart.destroy()
  const clamped = Math.max(0, Math.min(props.value, props.max))
  const rest = Math.max(0, props.max - clamped)

  chart = new Chart(canvasRef.value, {
    type: 'doughnut',
    data: {
      datasets: [
        {
          data: [clamped, rest || 0.0001],
          backgroundColor: [props.color, '#e2e8f0'],
          borderWidth: 0,
          borderRadius: 6,
        },
      ],
    },
    options: {
      rotation: -90,
      circumference: 180,
      cutout: '76%',
      responsive: true,
      maintainAspectRatio: false,
      plugins: { tooltip: { enabled: false }, legend: { display: false } },
    },
  })
}

onMounted(render)
watch(() => [props.value, props.max, props.color], render)
onBeforeUnmount(() => chart?.destroy())
</script>

<template>
  <div class="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
    <div class="flex items-start justify-between gap-2">
      <h3 class="text-sm font-semibold text-slate-800">{{ title }}</h3>
      <span
        v-if="badge"
        class="rounded-full px-2 py-0.5 text-xs font-medium"
        :style="{ backgroundColor: `${color}1a`, color }"
      >
        {{ badge }}
      </span>
    </div>
    <div class="relative mx-auto mt-2 h-28 max-w-[200px]">
      <canvas ref="canvasRef" />
      <div class="pointer-events-none absolute inset-x-0 bottom-1 text-center">
        <span class="text-2xl font-bold text-slate-900">{{ value }}</span>
        <span v-if="unit" class="ml-0.5 text-xs text-slate-500">{{ unit }}</span>
      </div>
    </div>
    <p v-if="subtitle" class="mt-2 text-center text-xs text-slate-500">{{ subtitle }}</p>
  </div>
</template>
