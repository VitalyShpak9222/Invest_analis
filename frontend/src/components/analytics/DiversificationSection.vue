<template>
  <section class="section">
    <div class="section-header">
      <h2>Анализ диверсификации</h2>
      <div class="header-controls">
        <select v-model="viewMode">
          <option value="class">Фокус: классы активов</option>
          <option value="currency">Фокус: валюты</option>
          <option value="positions">Фокус: позиции</option>
        </select>
        <button class="btn" @click="rebalanceAggressive = !rebalanceAggressive">
          {{ rebalanceAggressive ? 'Сценарий: агрессивный' : 'Сценарий: умеренный' }}
        </button>
        <button class="btn" @click="exportCsv">Экспорт CSV</button>
        <button class="btn" @click="exportPdf">Экспорт PDF</button>
      </div>
    </div>

    <div class="metrics-grid-large">
      <div class="metric-card primary">
        <span class="metric-label">Всего позиций</span>
        <span class="metric-value">{{ data.overall?.total_positions }}</span>
      </div>
      <div class="metric-card">
        <span class="metric-label">Эффективных позиций</span>
        <span class="metric-value">{{ data.overall?.effective_positions }}</span>
      </div>
      <div class="metric-card">
        <span class="metric-label">HHI</span>
        <span class="metric-value">{{ data.overall?.hhi }}</span>
      </div>
      <div class="metric-card">
        <span class="metric-label">Оценка диверсификации</span>
        <span class="metric-value" :class="(data.overall?.diversification_score || 0) > 70 ? 'positive' : 'negative'">
          {{ data.overall?.diversification_score }}/100
        </span>
      </div>
    </div>

    <div class="metrics-grid-small">
      <div class="mini">
        <span>Топ‑1</span><strong>{{ Number(data.overall?.top_1_concentration || 0).toFixed(1) }}%</strong>
      </div>
      <div class="mini">
        <span>Топ‑3</span><strong>{{ Number(data.overall?.top_3_concentration || 0).toFixed(1) }}%</strong>
      </div>
      <div class="mini">
        <span>Топ‑5</span><strong>{{ Number(data.overall?.top_5_concentration || 0).toFixed(1) }}%</strong>
      </div>
      <div class="mini">
        <span>Топ‑10</span><strong>{{ Number(data.overall?.top_10_concentration || 0).toFixed(1) }}%</strong>
      </div>
    </div>

    <div v-if="data.overall?.is_concentrated" class="alert alert-warning">
      ⚠️ Внимание: портфель концентрирован. Снизьте долю крупнейших позиций.
    </div>

    <div class="split-grid">
      <div class="panel">
        <h3 class="subsection-title">Структура (donut)</h3>
        <svg viewBox="0 0 180 180" class="donut">
          <circle cx="90" cy="90" r="58" fill="none" stroke="#e5e7eb" stroke-width="22" />
          <circle
            v-for="seg in donutSegments"
            :key="seg.key"
            cx="90"
            cy="90"
            r="58"
            fill="none"
            :stroke="seg.color"
            stroke-width="22"
            :stroke-dasharray="seg.dashArray"
            :stroke-dashoffset="seg.dashOffset"
            transform="rotate(-90 90 90)"
            @click="handleDonutSegmentClick(seg)"
            class="clickable"
          />
        </svg>
        <div class="legend">
          <div v-for="row in activeRows" :key="row.key" class="legend-row">
            <span class="dot" :style="{ backgroundColor: row.color }"></span>
            <span>{{ row.label }}</span>
            <span>{{ Number(row.weight || 0).toFixed(1) }}%</span>
          </div>
        </div>
      </div>

      <div class="panel">
        <h3 class="subsection-title">Кривая концентрации</h3>
        <svg viewBox="0 0 320 180" class="curve">
          <line x1="20" y1="150" x2="300" y2="150" class="axis"/>
          <line x1="20" y1="20" x2="20" y2="150" class="axis"/>
          <path :d="concentrationPath" class="curve-line"/>
        </svg>
        <div class="curve-note">Чем круче кривая в начале, тем выше концентрация.</div>
      </div>
    </div>

    <h3 class="subsection-title">Крупнейшие позиции</h3>
    <div class="top-list">
      <div v-for="pos in topPositions" :key="pos.ticker" class="top-row">
        <span class="ticker-link" @click="emit('open-chart', pos.ticker)">{{ pos.ticker }}</span>
        <div class="track"><div class="fill" :style="{ width: Number(pos.weight || 0) + '%' }"></div></div>
        <span>{{ Number(pos.weight || 0).toFixed(1) }}%</span>
      </div>
    </div>

    <h3 class="subsection-title">Пороговые алерты</h3>
    <div class="alert-controls">
      <label>Порог Top‑3, %</label>
      <input type="number" min="0" max="100" v-model.number="thresholdTop3" />
      <label>Порог HHI</label>
      <input type="number" min="0" max="1" step="0.01" v-model.number="thresholdHHI" />
    </div>
    <div class="recommendations">
      <div v-for="(a, idx) in thresholdAlerts" :key="'ta-'+idx" class="recommendation-item alert-item">{{ a }}</div>
      <div v-if="!thresholdAlerts.length" class="recommendation-item ok-item">✅ Концентрация в пределах порогов.</div>
    </div>

    <h3 class="subsection-title">Подсказки ребалансировки</h3>
    <div class="rebalance-box" v-if="rebalanceHints.length">
      <div class="rebalance-row" v-for="h in rebalanceHints" :key="h.asset_class">
        <span>{{ getAssetClassName(h.asset_class) }}</span>
        <span>
          {{ h.action === 'reduce' ? 'Снизить' : 'Увеличить' }} на {{ Math.abs(Number(h.delta_percent)).toFixed(1) }}%
          ({{ formatNumber(adjustAmount(h.estimated_amount_rub)) }} ₽)
        </span>
      </div>
    </div>
    <div v-else class="empty-note">Структура близка к целевой, ребалансировка не требуется.</div>

    <h3 class="subsection-title">Рекомендации</h3>
    <div class="recommendations">
      <div v-for="(rec, idx) in data.recommendations || []" :key="idx" class="recommendation-item">{{ rec }}</div>
    </div>
  </section>
</template>

<script setup>
import { computed, ref, watch } from 'vue'

const props = defineProps({
  data: {
    type: Object,
    default: () => ({})
  }
})
const emit = defineEmits(['open-chart'])

const viewMode = ref('class')
const rebalanceAggressive = ref(false)
const thresholdTop3 = ref(55)
const thresholdHHI = ref(0.25)
const notifiedSignature = ref('')
const PREFS_KEY = 'analytics.diversification.prefs.v1'

try {
  const raw = localStorage.getItem(PREFS_KEY)
  if (raw) {
    const p = JSON.parse(raw)
    if (p.viewMode) viewMode.value = p.viewMode
    if (typeof p.rebalanceAggressive === 'boolean') rebalanceAggressive.value = p.rebalanceAggressive
    if (typeof p.thresholdTop3 === 'number') thresholdTop3.value = p.thresholdTop3
    if (typeof p.thresholdHHI === 'number') thresholdHHI.value = p.thresholdHHI
  }
} catch (_) {
  /* ignore */
}

watch([viewMode, rebalanceAggressive, thresholdTop3, thresholdHHI], () => {
  try {
    localStorage.setItem(PREFS_KEY, JSON.stringify({
      viewMode: viewMode.value,
      rebalanceAggressive: rebalanceAggressive.value,
      thresholdTop3: thresholdTop3.value,
      thresholdHHI: thresholdHHI.value,
    }))
  } catch (_) {
    /* ignore */
  }
})

const activeRows = computed(() => {
  if (viewMode.value === 'currency') {
    return (props.data.by_currency || []).map((x) => ({
      key: x.currency,
      label: x.currency,
      weight: x.weight,
      color: getCurrencyColor(x.currency),
    }))
  }
  if (viewMode.value === 'positions') {
    return (props.data.top_positions || []).slice(0, 8).map((x) => ({
      key: x.ticker,
      label: x.ticker,
      weight: x.weight,
      color: '#6366f1',
    }))
  }
  return (props.data.by_asset_class || []).map((x) => ({
    key: x.asset_class,
    label: getAssetClassName(x.asset_class),
    weight: x.weight,
    color: getClassColor(x.asset_class),
  }))
})

const donutSegments = computed(() => {
  const list = activeRows.value
  const circumference = 2 * Math.PI * 58
  let offset = 0
  return list.map((x) => {
    const share = Number(x.weight || 0) / 100
    const len = circumference * share
    const seg = {
      key: x.key,
      color: x.color,
      dashArray: `${len} ${circumference - len}`,
      dashOffset: -offset,
      row: x,
    }
    offset += len
    return seg
  })
})

const concentrationPath = computed(() => {
  const pts = props.data.concentration_curve || []
  if (!pts.length) return ''
  const nMax = Math.max(...pts.map((p) => Number(p.n || 0)))
  const p = pts.map((r) => {
    const x = 20 + ((Number(r.n || 0) - 1) / Math.max(1, nMax - 1)) * 280
    const y = 150 - (Number(r.cum_weight || 0) / 100) * 130
    return `${x},${y}`
  })
  return `M ${p.join(' L ')}`
})

const topPositions = computed(() => (props.data.top_positions || []).slice(0, 10))
const rebalanceHints = computed(() => props.data.rebalance_hints || [])
const thresholdAlerts = computed(() => {
  const out = []
  const top3 = Number(props.data?.overall?.top_3_concentration || 0)
  const hhi = Number(props.data?.overall?.hhi || 0)
  if (top3 >= thresholdTop3.value) {
    out.push(`⚠️ Top‑3 концентрация ${top3.toFixed(1)}% выше порога ${thresholdTop3.value}%.`)
  }
  if (hhi >= thresholdHHI.value) {
    out.push(`⚠️ HHI ${hhi.toFixed(3)} выше порога ${thresholdHHI.value.toFixed(2)}.`)
  }
  return out
})

watch(thresholdAlerts, (list) => {
  const sig = list.join('|')
  if (!sig || sig === notifiedSignature.value) return
  notifiedSignature.value = sig
  if (typeof Notification === 'undefined') return
  if (Notification.permission === 'granted') {
    new Notification('Алерт диверсификации', { body: list.join(' ') })
  } else if (Notification.permission !== 'denied') {
    Notification.requestPermission()
  }
})

function handleDonutSegmentClick(seg) {
  const ticker = resolveTickerFromSegment(seg?.row)
  if (ticker) emit('open-chart', ticker)
}

function resolveTickerFromSegment(row) {
  if (!row) return ''
  if (viewMode.value === 'positions') return String(row.key || '')
  if (viewMode.value === 'class') {
    const hit = topPositions.value.find((p) => p.asset_class === row.key)
    return hit?.ticker || ''
  }
  if (viewMode.value === 'currency') {
    const hit = topPositions.value.find((p) => String(p.currency || '').toUpperCase() === String(row.key || '').toUpperCase())
    return hit?.ticker || ''
  }
  return ''
}

function adjustAmount(v) {
  const m = rebalanceAggressive.value ? 1.2 : 1.0
  return Number(v || 0) * m
}

function formatNumber(num) {
  if (num === null || num === undefined) return '0'
  return new Intl.NumberFormat('ru-RU', {
    minimumFractionDigits: 0,
    maximumFractionDigits: 2,
  }).format(num)
}

function getAssetClassName(assetClass) {
  const names = {
    'stock': 'Акции', 'bond': 'Облигации', 'etf': 'ETF', 'fund': 'Фонды',
    'futures': 'Фьючерсы', 'options': 'Опционы', 'currency': 'Валюты',
  }
  return names[assetClass] || assetClass
}

function getClassColor(assetClass) {
  const colors = {
    'stock': '#4f46e5', 'bond': '#0891b2', 'etf': '#7c3aed', 'fund': '#059669',
    'futures': '#dc2626', 'options': '#ea580c', 'currency': '#64748b',
  }
  return colors[assetClass] || '#6b7280'
}

function getCurrencyColor(currency) {
  const colors = {
    'RUB': '#16a34a', 'USD': '#2563eb', 'EUR': '#7c3aed',
  }
  return colors[currency] || '#6b7280'
}

function exportCsv() {
  const headers = ['ticker', 'name', 'asset_class', 'currency', 'value', 'weight']
  const lines = [headers.join(';')]
  for (const p of topPositions.value) {
    lines.push([
      p.ticker,
      (p.name || '').replaceAll(';', ','),
      p.asset_class || '',
      p.currency || '',
      Number(p.value || 0).toFixed(2),
      Number(p.weight || 0).toFixed(4),
    ].join(';'))
  }
  const blob = new Blob([`\uFEFF${lines.join('\n')}`], { type: 'text/csv;charset=utf-8;' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = `diversification_${new Date().toISOString().slice(0, 10)}.csv`
  document.body.appendChild(a)
  a.click()
  document.body.removeChild(a)
  URL.revokeObjectURL(url)
}

function exportPdf() {
  const rows = topPositions.value
    .map((p) => `<tr><td>${p.ticker}</td><td>${p.name || ''}</td><td>${p.asset_class || ''}</td><td>${(p.weight || 0).toFixed(2)}%</td></tr>`)
    .join('')
  const html = `
    <html><head><title>Diversification report</title>
    <style>body{font-family:Arial;padding:24px} table{width:100%;border-collapse:collapse} th,td{border:1px solid #ddd;padding:8px}</style>
    </head><body>
    <h2>Diversification report</h2>
    <p>Top-3: ${Number(props.data?.overall?.top_3_concentration || 0).toFixed(2)}% | HHI: ${Number(props.data?.overall?.hhi || 0).toFixed(4)}</p>
    <table><thead><tr><th>Ticker</th><th>Name</th><th>Class</th><th>Weight</th></tr></thead><tbody>${rows}</tbody></table>
    </body></html>`
  const win = window.open('', '_blank')
  if (!win) return
  win.document.write(html)
  win.document.close()
  win.focus()
  win.print()
}
</script>

<style scoped>
.section {
  background: white;
  border-radius: 16px;
  padding: 24px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.04);
}

.section-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 20px;
}

.header-controls {
  display: flex;
  gap: 8px;
}

.header-controls select,
.btn {
  border: 1px solid #d1d5db;
  border-radius: 8px;
  background: #fff;
  padding: 8px 10px;
  font-size: 13px;
}

.clickable {
  cursor: pointer;
}

.section-header h2 {
  font-size: 18px;
  font-weight: 600;
  color: #1a1a2e;
}

.metrics-grid-large {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 16px;
  margin-bottom: 24px;
}

.metric-card {
  background: #fafbfc;
  border-radius: 12px;
  padding: 20px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.metric-card.primary {
  background: linear-gradient(135deg, #4f46e5 0%, #7c3aed 100%);
  color: white;
}

.metric-card.primary .metric-label {
  color: rgba(255, 255, 255, 0.8);
}

.metric-card.primary .metric-value {
  color: white;
}

.metric-label {
  font-size: 13px;
  color: #6b7280;
}

.metric-value {
  font-size: 24px;
  font-weight: 700;
  color: #1a1a2e;
}

.metrics-grid-small {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 10px;
  margin-bottom: 16px;
}

.mini {
  background: #f8fafc;
  border-radius: 10px;
  padding: 10px;
  display: flex;
  justify-content: space-between;
  font-size: 13px;
}

.positive {
  color: #16a34a;
}

.negative {
  color: #dc2626;
}

.alert {
  padding: 16px;
  border-radius: 8px;
  margin-bottom: 24px;
}

.alert-warning {
  background: #fffbeb;
  border-left: 4px solid #f59e0b;
  color: #92400e;
}

.subsection-title {
  font-size: 16px;
  font-weight: 600;
  color: #1a1a2e;
  margin-bottom: 16px;
  margin-top: 24px;
}

.split-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px;
}

.panel {
  background: #fafbfc;
  border-radius: 12px;
  padding: 12px;
}

.donut {
  width: 180px;
  height: 180px;
  display: block;
  margin: 0 auto 8px;
}

.legend {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.legend-row {
  display: grid;
  grid-template-columns: 12px 1fr auto;
  gap: 8px;
  align-items: center;
  font-size: 12px;
}

.dot {
  width: 10px;
  height: 10px;
  border-radius: 999px;
}

.curve {
  width: 100%;
  height: 180px;
}

.axis {
  stroke: #d1d5db;
  stroke-width: 1;
}

.curve-line {
  fill: none;
  stroke: #4f46e5;
  stroke-width: 2;
}

.curve-note {
  font-size: 12px;
  color: #6b7280;
}

.allocation-bars {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.allocation-bar-item {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.allocation-info {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.allocation-name {
  font-size: 14px;
  font-weight: 500;
  color: #1a1a2e;
}

.allocation-value {
  font-size: 13px;
  color: #6b7280;
}

.allocation-bar {
  height: 8px;
  background: #f3f4f6;
  border-radius: 4px;
  overflow: hidden;
}

.allocation-fill {
  height: 100%;
  border-radius: 4px;
  transition: width 0.3s ease;
}

.top-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.top-row {
  display: grid;
  grid-template-columns: 70px 1fr 48px;
  gap: 8px;
  align-items: center;
  font-size: 13px;
}

.ticker-link {
  cursor: pointer;
  color: #1d4ed8;
  text-decoration: underline;
}

.track {
  height: 8px;
  background: #e5e7eb;
  border-radius: 6px;
  overflow: hidden;
}

.fill {
  height: 100%;
  background: #6366f1;
}

.rebalance-box {
  background: #eff6ff;
  border-radius: 10px;
  padding: 10px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.rebalance-row {
  display: flex;
  justify-content: space-between;
  font-size: 13px;
}

.empty-note {
  font-size: 13px;
  color: #6b7280;
}

.recommendations {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.recommendation-item {
  padding: 10px 12px;
  border-left: 4px solid #0284c7;
  background: #f0f9ff;
  border-radius: 6px;
  font-size: 13px;
}

.alert-controls {
  display: grid;
  grid-template-columns: auto 110px auto 110px;
  gap: 8px;
  align-items: center;
  margin-bottom: 10px;
}

.alert-controls label {
  font-size: 13px;
  color: #6b7280;
}

.alert-controls input {
  border: 1px solid #d1d5db;
  border-radius: 8px;
  padding: 6px 8px;
}

.alert-item {
  border-left-color: #dc2626;
  background: #fef2f2;
}

.ok-item {
  border-left-color: #16a34a;
  background: #f0fdf4;
}
</style>
