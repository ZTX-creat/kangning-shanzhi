<script setup lang="ts">
import { computed } from 'vue'

interface Point { date: string; [key: string]: number | string }

const props = withDefaults(defineProps<{
  series: Point[]
  metric: string
  label?: string
  tone?: 'green' | 'amber' | 'coral' | 'blue'
  suffix?: string
}>(), { label: '', tone: 'green', suffix: '' })

const maxValue = computed(() => Math.max(1, ...props.series.map(item => Number(item[props.metric] || 0))))
const bars = computed(() => props.series.map(item => {
  const value = Number(item[props.metric] || 0)
  return {
    date: String(item.date),
    label: `${Number(String(item.date).slice(5, 7))}/${Number(String(item.date).slice(8, 10))}`,
    value,
    height: Math.max(3, Math.round((value / maxValue.value) * 100)),
    title: `${String(item.date)} ${value}${props.suffix}`,
  }
}))
</script>

<template>
  <div class="trend" :aria-label="`${label || metric}趋势`">
    <div class="trend-head">
      <span>{{ label || metric }}</span>
      <strong>{{ maxValue }}<small>{{ suffix }}</small></strong>
    </div>
    <div class="trend-bars" role="img" :aria-label="bars.map(bar => bar.title).join('，')">
      <div v-for="bar in bars" :key="bar.date" class="trend-col" :title="bar.title">
        <i class="trend-bar" :class="tone" :style="{ height: bar.height + '%' }"></i>
        <span>{{ bar.label }}</span>
      </div>
    </div>
  </div>
</template>

<style scoped>
.trend { border: 1px solid var(--line); border-radius: 14px; padding: 13px 14px; background: var(--surface); }
.trend-head { display: flex; justify-content: space-between; align-items: baseline; color: var(--muted); font-size: 12px; margin-bottom: 8px; }
.trend-head strong { font-size: 18px; color: var(--ink); }
.trend-head small { font-size: 10.5px; color: var(--muted); font-weight: 500; margin-left: 1px; }
.trend-bars { height: 96px; display: flex; align-items: flex-end; gap: 6px; border-bottom: 1px solid var(--line); padding-bottom: 18px; position: relative; }
.trend-col { flex: 1; height: 100%; display: flex; flex-direction: column; justify-content: flex-end; align-items: center; gap: 4px; position: relative; }
.trend-bar { width: 100%; max-width: 34px; border-radius: 5px 5px 2px 2px; background: var(--green); opacity: .82; transition: height .25s ease, opacity .15s ease; }
.trend-col:hover .trend-bar { opacity: 1; }
.trend-bar.amber { background: var(--amber); }
.trend-bar.coral { background: var(--coral); }
.trend-bar.blue { background: var(--blue); }
.trend-col > span { position: absolute; bottom: -17px; font-size: 9.5px; color: var(--muted-2); white-space: nowrap; }
</style>
