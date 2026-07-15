<template>
  <section class="section">
    <div class="section-header">
      <h2>Анализ рисков</h2>
    </div>

    <div class="metrics-grid-large">
      <div class="metric-card">
        <span class="metric-label">Волатильность портфеля</span>
        <span class="metric-value">{{ data.portfolio_metrics?.volatility }}%</span>
      </div>
      <div class="metric-card">
        <span class="metric-label">Beta (к рынку)</span>
        <span class="metric-value">{{ data.portfolio_metrics?.beta }}</span>
      </div>
      <div class="metric-card warning">
        <span class="metric-label">VaR (95%)</span>
        <span class="metric-value">{{ formatNumber(data.portfolio_metrics?.var_95) }} ₽</span>
      </div>
      <div class="metric-card danger">
        <span class="metric-label">Макс. потери (95%)</span>
        <span class="metric-value negative">-{{ formatNumber(data.portfolio_metrics?.max_loss_95) }} ₽</span>
      </div>
    </div>

    <h3 class="subsection-title">Распределение по уровню риска</h3>
    <div class="risk-bars">
      <div class="risk-bar-item very-high">
        <span class="risk-label">Очень высокий</span>
        <div class="risk-bar">
          <div class="risk-fill" :style="{ width: data.risk_distribution?.very_high + '%' }"></div>
        </div>
        <span class="risk-value">{{ data.risk_distribution?.very_high?.toFixed(1) }}%</span>
      </div>
      <div class="risk-bar-item high">
        <span class="risk-label">Высокий</span>
        <div class="risk-bar">
          <div class="risk-fill" :style="{ width: data.risk_distribution?.high + '%' }"></div>
        </div>
        <span class="risk-value">{{ data.risk_distribution?.high?.toFixed(1) }}%</span>
      </div>
      <div class="risk-bar-item medium">
        <span class="risk-label">Средний</span>
        <div class="risk-bar">
          <div class="risk-fill" :style="{ width: data.risk_distribution?.medium + '%' }"></div>
        </div>
        <span class="risk-value">{{ data.risk_distribution?.medium?.toFixed(1) }}%</span>
      </div>
      <div class="risk-bar-item low">
        <span class="risk-label">Низкий</span>
        <div class="risk-bar">
          <div class="risk-fill" :style="{ width: data.risk_distribution?.low + '%' }"></div>
        </div>
        <span class="risk-value">{{ data.risk_distribution?.low?.toFixed(1) }}%</span>
      </div>
    </div>

    <h3 class="subsection-title">Рекомендации</h3>
    <div class="recommendations">
      <div 
        v-for="(rec, idx) in data.recommendations" 
        :key="idx"
        class="recommendation-item"
      >
        {{ rec }}
      </div>
    </div>

    <h3 class="subsection-title">Многофакторный профиль риска</h3>
    <div class="criteria-grid">
      <div class="criteria-card" v-for="item in criteriaList" :key="item.key">
        <div class="criteria-head">
          <span>{{ item.label }}</span>
          <strong>{{ item.value.toFixed(1) }}/100</strong>
        </div>
        <div class="criteria-bar">
          <div class="criteria-fill" :style="{ width: item.value + '%' }"></div>
        </div>
      </div>
    </div>
    <div class="radar-wrap">
      <svg viewBox="0 0 320 260" class="radar-svg">
        <polygon :points="radarGrid1" class="radar-grid" />
        <polygon :points="radarGrid2" class="radar-grid" />
        <polygon :points="radarGrid3" class="radar-grid" />
        <polygon :points="radarGrid4" class="radar-grid" />
        <polygon :points="radarPolygon" class="radar-shape" />
        <line v-for="(p, i) in radarPoints" :key="'axis-'+i" :x1="center.x" :y1="center.y" :x2="p.x" :y2="p.y" class="radar-axis" />
        <circle v-for="(p, i) in radarDataPoints" :key="'pt-'+i" :cx="p.x" :cy="p.y" r="3" class="radar-point" />
        <text v-for="(p, i) in radarPoints" :key="'lb-'+i" :x="p.labelX" :y="p.labelY" class="radar-label">{{ p.label }}</text>
      </svg>
    </div>

    <h3 class="subsection-title">Риски по позициям</h3>
    <div class="positions-controls">
      <label>Критерий</label>
      <select v-model="activeCriterion">
        <option value="total">Интегральный риск</option>
        <option value="market">Рыночный</option>
        <option value="concentration">Концентрации</option>
        <option value="liquidity">Ликвидности</option>
        <option value="currency">Валютный</option>
        <option value="credit">Кредитный</option>
      </select>
    </div>
    <div class="position-list">
      <div class="position-row" v-for="row in sortedPositions" :key="row.ticker + row.asset_class">
        <div class="position-main">
          <strong>{{ row.ticker }}</strong>
          <span>{{ row.name || row.asset_class }}</span>
        </div>
        <div class="position-bar">
          <div class="position-fill" :style="{ width: criterionValue(row) + '%' }"></div>
        </div>
        <div class="position-value">{{ criterionValue(row).toFixed(1) }}</div>
      </div>
    </div>

    <h3 class="subsection-title">Сравнение портфелей (A vs B vs All)</h3>
    <div class="comparison-controls">
      <div class="comparison-selects">
        <label>Портфель A</label>
        <select v-model.number="compareA" @change="emitCompare">
          <option :value="null">Не выбрано</option>
          <option v-for="p in portfolios" :key="'a-' + p.id" :value="p.id">{{ p.name }}</option>
        </select>
        <label>Портфель B</label>
        <select v-model.number="compareB" @change="emitCompare">
          <option :value="null">Не выбрано</option>
          <option v-for="p in portfolios" :key="'b-' + p.id" :value="p.id">{{ p.name }}</option>
        </select>
        <button class="export-btn" @click="exportComparisonCsv">Экспорт CSV</button>
      </div>
      <div class="comparison-table-wrap">
        <table class="comparison-table">
          <thead>
            <tr>
              <th>Портфель</th>
              <th>Итог</th>
              <th>Рынок</th>
              <th>Конц.</th>
              <th>Ликв.</th>
              <th>Валюта</th>
              <th>Кредит</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in comparisonRows" :key="row.portfolio_name">
              <td>{{ row.portfolio_name }}</td>
              <td>{{ metric(row, 'total').toFixed(1) }}</td>
              <td>{{ metric(row, 'market').toFixed(1) }}</td>
              <td>{{ metric(row, 'concentration').toFixed(1) }}</td>
              <td>{{ metric(row, 'liquidity').toFixed(1) }}</td>
              <td>{{ metric(row, 'currency').toFixed(1) }}</td>
              <td>{{ metric(row, 'credit').toFixed(1) }}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <div class="bars">
        <div class="bar-row" v-for="row in comparisonRows" :key="'bar-' + row.portfolio_name">
          <span class="bar-label">{{ row.portfolio_name }}</span>
          <div class="bar-track">
            <div class="bar-fill" :style="{ width: metric(row, activeCriterion) + '%' }"></div>
          </div>
          <span class="bar-val">{{ metric(row, activeCriterion).toFixed(1) }}</span>
        </div>
      </div>
    </div>

    <h3 class="subsection-title">Риск-алерты</h3>
    <div class="stress-box">
      <div class="stress-row">
        <label>Стресс‑сценарий рынка, %</label>
        <input type="range" v-model.number="stressDropPct" min="0" max="35" />
        <strong>-{{ stressDropPct }}%</strong>
      </div>
      <div class="stress-metrics">
        <div>Оценка потери: <strong class="negative">-{{ formatNumber(stressLoss) }} ₽</strong></div>
        <div>Стресс‑VaR: <strong>{{ formatNumber(stressVar95) }} ₽</strong></div>
      </div>
    </div>
    <div class="alerts-config">
      <label>Порог итогового риска</label>
      <input type="number" v-model.number="alertThresholds.total" min="0" max="100" />
      <label>Порог рыночного риска</label>
      <input type="number" v-model.number="alertThresholds.market" min="0" max="100" />
      <label>Порог риска концентрации</label>
      <input type="number" v-model.number="alertThresholds.concentration" min="0" max="100" />
      <label>Порог VaR, ₽</label>
      <input type="number" v-model.number="alertThresholds.var95" min="0" />
    </div>
    <div class="recommendations">
      <div
        v-for="(a, idx) in riskAlerts"
        :key="'alert-' + idx"
        class="recommendation-item alert"
      >
        {{ a }}
      </div>
      <div v-if="!riskAlerts.length" class="recommendation-item ok">
        ✅ Активных риск-алертов по заданным порогам нет.
      </div>
    </div>
  </section>
</template>

<script setup>
import { computed, ref, watch } from 'vue'

const props = defineProps({
  data: {
    type: Object,
    default: () => ({})
  },
  comparison: {
    type: Object,
    default: () => ({ items: [] })
  },
  portfolios: {
    type: Array,
    default: () => []
  },
  selectedPortfolioId: {
    type: [Number, null],
    default: null
  },
})
const emit = defineEmits(['compare-change'])

const activeCriterion = ref('total')
const compareA = ref(null)
const compareB = ref(null)
const alertThresholds = ref({
  total: 65,
  market: 70,
  concentration: 60,
  var95: 50000,
})
const stressDropPct = ref(15)
const RISK_PREFS_KEY = 'analytics.risk.prefs.v1'

try {
  const raw = localStorage.getItem(RISK_PREFS_KEY)
  if (raw) {
    const saved = JSON.parse(raw)
    if (saved?.activeCriterion) activeCriterion.value = saved.activeCriterion
    if (saved?.compareA != null) compareA.value = saved.compareA
    if (saved?.compareB != null) compareB.value = saved.compareB
    if (saved?.alertThresholds) {
      alertThresholds.value = { ...alertThresholds.value, ...saved.alertThresholds }
    }
    if (saved?.stressDropPct != null) stressDropPct.value = saved.stressDropPct
  }
} catch (_) {
  /* ignore storage errors */
}

watch(
  () => props.selectedPortfolioId,
  (v) => {
    if (v != null && compareA.value == null) compareA.value = v
  },
  { immediate: true }
)

const criteriaList = computed(() => {
  const c = props.data.criteria_scores || {}
  return [
    { key: 'market', label: 'Рыночный риск', value: Number(c.market || 0) },
    { key: 'concentration', label: 'Риск концентрации', value: Number(c.concentration || 0) },
    { key: 'liquidity', label: 'Риск ликвидности', value: Number(c.liquidity || 0) },
    { key: 'currency', label: 'Валютный риск', value: Number(c.currency || 0) },
    { key: 'credit', label: 'Кредитный риск', value: Number(c.credit || 0) },
    { key: 'total', label: 'Итоговый риск', value: Number(c.total || 0) },
  ]
})

const center = { x: 140, y: 120 }
const radius = 90
const radarAxes = computed(() => [
  { key: 'market', label: 'Рынок' },
  { key: 'concentration', label: 'Конц.' },
  { key: 'liquidity', label: 'Ликв.' },
  { key: 'currency', label: 'FX' },
  { key: 'credit', label: 'Кредит' },
])

const radarPoints = computed(() => {
  const axes = radarAxes.value
  return axes.map((a, i) => {
    const angle = (-Math.PI / 2) + (i * 2 * Math.PI / axes.length)
    const x = center.x + radius * Math.cos(angle)
    const y = center.y + radius * Math.sin(angle)
    return {
      ...a,
      x,
      y,
      labelX: center.x + (radius + 18) * Math.cos(angle) - 14,
      labelY: center.y + (radius + 18) * Math.sin(angle),
    }
  })
})

function radarGrid(scale) {
  return radarPoints.value
    .map((p) => {
      const x = center.x + (p.x - center.x) * scale
      const y = center.y + (p.y - center.y) * scale
      return `${x},${y}`
    })
    .join(' ')
}

const radarGrid1 = computed(() => radarGrid(0.25))
const radarGrid2 = computed(() => radarGrid(0.5))
const radarGrid3 = computed(() => radarGrid(0.75))
const radarGrid4 = computed(() => radarGrid(1))

const radarDataPoints = computed(() => {
  const c = props.data.criteria_scores || {}
  return radarPoints.value.map((p) => {
    const val = Math.max(0, Math.min(100, Number(c[p.key] || 0)))
    const scale = val / 100
    return {
      x: center.x + (p.x - center.x) * scale,
      y: center.y + (p.y - center.y) * scale,
    }
  })
})

const radarPolygon = computed(() => radarDataPoints.value.map((p) => `${p.x},${p.y}`).join(' '))

const sortedPositions = computed(() => {
  const rows = (props.data.top_risk_positions && props.data.top_risk_positions.length
    ? props.data.top_risk_positions
    : props.data.asset_risks || [])
    .slice()
  rows.sort((a, b) => criterionValue(b) - criterionValue(a))
  return rows.slice(0, 10)
})

function criterionValue(row) {
  return Number(row?.criteria?.[activeCriterion.value] || 0)
}

const comparisonRows = computed(() => props.comparison?.items || [])

function metric(row, key) {
  return Number(row?.criteria_scores?.[key] || 0)
}

function emitCompare() {
  const ids = [compareA.value, compareB.value].filter((x) => Number.isInteger(x))
  emit('compare-change', Array.from(new Set(ids)))
}

const riskAlerts = computed(() => {
  const alerts = []
  const c = props.data?.criteria_scores || {}
  const pm = props.data?.portfolio_metrics || {}
  if (Number(c.total || 0) >= alertThresholds.value.total) {
    alerts.push(`⚠️ Итоговый риск ${Number(c.total).toFixed(1)} выше порога ${alertThresholds.value.total}.`)
  }
  if (Number(c.market || 0) >= alertThresholds.value.market) {
    alerts.push(`⚠️ Рыночный риск ${Number(c.market).toFixed(1)} выше порога ${alertThresholds.value.market}.`)
  }
  if (Number(c.concentration || 0) >= alertThresholds.value.concentration) {
    alerts.push(`⚠️ Риск концентрации ${Number(c.concentration).toFixed(1)} выше порога ${alertThresholds.value.concentration}.`)
  }
  if (Number(pm.var_95 || 0) >= alertThresholds.value.var95) {
    alerts.push(`⚠️ VaR 95% (${formatNumber(pm.var_95)} ₽) выше порога ${formatNumber(alertThresholds.value.var95)} ₽.`)
  }
  return alerts
})

const stressLoss = computed(() => {
  const c = props.data.criteria_scores || {}
  const m = Number(c.market || 0) / 100
  const d = stressDropPct.value / 100
  const var95 = Number(props.data?.portfolio_metrics?.var_95 || 0)
  return (var95 * (0.6 + m)) * (d * 2.2)
})

const stressVar95 = computed(() => {
  const base = Number(props.data?.portfolio_metrics?.var_95 || 0)
  return base + stressLoss.value * 0.35
})

watch(
  [activeCriterion, compareA, compareB, alertThresholds, stressDropPct],
  () => {
    try {
      localStorage.setItem(
        RISK_PREFS_KEY,
        JSON.stringify({
          activeCriterion: activeCriterion.value,
          compareA: compareA.value,
          compareB: compareB.value,
          alertThresholds: alertThresholds.value,
          stressDropPct: stressDropPct.value,
        })
      )
    } catch (_) {
      /* ignore storage errors */
    }
  },
  { deep: true }
)

function exportComparisonCsv() {
  const headers = ['portfolio', 'total', 'market', 'concentration', 'liquidity', 'currency', 'credit']
  const lines = [headers.join(';')]
  for (const row of comparisonRows.value) {
    lines.push([
      row.portfolio_name,
      metric(row, 'total').toFixed(2),
      metric(row, 'market').toFixed(2),
      metric(row, 'concentration').toFixed(2),
      metric(row, 'liquidity').toFixed(2),
      metric(row, 'currency').toFixed(2),
      metric(row, 'credit').toFixed(2),
    ].join(';'))
  }
  const blob = new Blob([`\uFEFF${lines.join('\n')}`], { type: 'text/csv;charset=utf-8;' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = `risk_comparison_${new Date().toISOString().slice(0, 10)}.csv`
  document.body.appendChild(a)
  a.click()
  document.body.removeChild(a)
  URL.revokeObjectURL(url)
}

function formatNumber(num) {
  if (num === null || num === undefined) return '0'
  return new Intl.NumberFormat('ru-RU', {
    minimumFractionDigits: 0,
    maximumFractionDigits: 2,
  }).format(num)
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

.section-header h2 {
  font-size: 18px;
  font-weight: 600;
  color: #1a1a2e;
}

.metrics-grid-large {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 16px;
  margin-bottom: 32px;
}

.metric-card {
  background: #fafbfc;
  border-radius: 12px;
  padding: 20px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.metric-card.warning {
  background: #fffbeb;
}

.metric-card.danger {
  background: #fef2f2;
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

.negative {
  color: #dc2626;
}

.positive {
  color: #16a34a;
}

.subsection-title {
  font-size: 16px;
  font-weight: 600;
  color: #1a1a2e;
  margin-bottom: 16px;
  margin-top: 24px;
}

.risk-bars {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.risk-bar-item {
  display: flex;
  align-items: center;
  gap: 12px;
}

.risk-label {
  width: 120px;
  font-size: 14px;
  color: #1a1a2e;
}

.risk-bar {
  flex: 1;
  height: 12px;
  background: #f3f4f6;
  border-radius: 6px;
  overflow: hidden;
}

.risk-fill {
  height: 100%;
  border-radius: 6px;
}

.risk-bar-item.very-high .risk-fill {
  background: #dc2626;
}

.risk-bar-item.high .risk-fill {
  background: #ea580c;
}

.risk-bar-item.medium .risk-fill {
  background: #eab308;
}

.risk-bar-item.low .risk-fill {
  background: #16a34a;
}

.risk-value {
  width: 50px;
  text-align: right;
  font-size: 14px;
  font-weight: 600;
  color: #6b7280;
}

.recommendations {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.recommendation-item {
  padding: 12px 16px;
  background: #f0f9ff;
  border-left: 4px solid #0284c7;
  border-radius: 4px;
  font-size: 14px;
  color: #1a1a2e;
}

.criteria-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 12px;
}

.criteria-card {
  background: #f8fafc;
  border-radius: 10px;
  padding: 12px;
}

.criteria-head {
  display: flex;
  justify-content: space-between;
  margin-bottom: 8px;
  font-size: 13px;
}

.criteria-bar {
  height: 8px;
  border-radius: 6px;
  background: #e5e7eb;
  overflow: hidden;
}

.criteria-fill {
  height: 100%;
  background: linear-gradient(90deg, #f59e0b, #dc2626);
}

.positions-controls {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 10px;
}

.positions-controls label {
  font-size: 13px;
  color: #6b7280;
}

.positions-controls select {
  border: 1px solid #d1d5db;
  border-radius: 8px;
  padding: 6px 10px;
}

.position-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.position-row {
  display: grid;
  grid-template-columns: 220px 1fr 56px;
  align-items: center;
  gap: 10px;
}

.position-main {
  display: flex;
  flex-direction: column;
  font-size: 13px;
}

.position-main span {
  color: #6b7280;
}

.position-bar {
  height: 10px;
  border-radius: 6px;
  background: #e5e7eb;
  overflow: hidden;
}

.position-fill {
  height: 100%;
  background: #f97316;
}

.position-value {
  text-align: right;
  font-size: 13px;
  font-weight: 600;
}

.comparison-controls {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.comparison-selects {
  display: flex;
  gap: 8px;
  align-items: center;
  flex-wrap: wrap;
}

.comparison-selects label {
  font-size: 13px;
  color: #6b7280;
}

.comparison-selects select {
  border: 1px solid #d1d5db;
  border-radius: 8px;
  padding: 6px 10px;
}

.export-btn {
  border: 1px solid #d1d5db;
  border-radius: 8px;
  padding: 6px 10px;
  background: #fff;
  font-size: 13px;
  cursor: pointer;
}

.comparison-table-wrap {
  overflow-x: auto;
}

.comparison-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 13px;
}

.comparison-table th,
.comparison-table td {
  border-bottom: 1px solid #e5e7eb;
  padding: 8px;
  text-align: right;
}

.comparison-table th:first-child,
.comparison-table td:first-child {
  text-align: left;
}

.bars {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.bar-row {
  display: grid;
  grid-template-columns: 160px 1fr 50px;
  gap: 8px;
  align-items: center;
}

.bar-label {
  font-size: 13px;
}

.bar-track {
  height: 10px;
  background: #e5e7eb;
  border-radius: 6px;
  overflow: hidden;
}

.bar-fill {
  height: 100%;
  background: linear-gradient(90deg, #f59e0b, #dc2626);
  transition: width 0.25s ease;
}

.bar-val {
  text-align: right;
  font-size: 12px;
  font-weight: 600;
}

.alerts-config {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 8px;
  margin-bottom: 12px;
}

.alerts-config label {
  font-size: 12px;
  color: #6b7280;
}

.alerts-config input {
  border: 1px solid #d1d5db;
  border-radius: 8px;
  padding: 6px 8px;
}

.recommendation-item.alert {
  border-left-color: #dc2626;
  background: #fef2f2;
}

.recommendation-item.ok {
  border-left-color: #16a34a;
  background: #f0fdf4;
}

.radar-wrap {
  margin-top: 12px;
  background: #fafafa;
  border-radius: 12px;
  padding: 10px;
  display: flex;
  justify-content: center;
}

.radar-svg {
  width: 100%;
  max-width: 420px;
  height: 240px;
}

.radar-grid {
  fill: none;
  stroke: #e5e7eb;
  stroke-width: 1;
}

.radar-axis {
  stroke: #d1d5db;
  stroke-width: 1;
}

.radar-shape {
  fill: rgba(99, 102, 241, 0.25);
  stroke: #4f46e5;
  stroke-width: 2;
}

.radar-point {
  fill: #4338ca;
}

.radar-label {
  fill: #6b7280;
  font-size: 10px;
}

.stress-box {
  background: #fff7ed;
  border: 1px solid #fed7aa;
  border-radius: 10px;
  padding: 10px 12px;
  margin-bottom: 12px;
}

.stress-row {
  display: grid;
  grid-template-columns: 170px 1fr 52px;
  gap: 8px;
  align-items: center;
}

.stress-row label {
  font-size: 12px;
  color: #9a3412;
}

.stress-metrics {
  display: flex;
  gap: 18px;
  margin-top: 8px;
  font-size: 13px;
}
</style>
