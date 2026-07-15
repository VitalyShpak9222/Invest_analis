<template>
  <section class="section">
    <div class="section-header">
      <h2>Обзор портфеля</h2>
      <div class="overview-controls">
        <select v-model="preset" @change="applyPreset">
          <option value="balanced">Пресет: Сбалансированный</option>
          <option value="income">Пресет: Доход</option>
          <option value="risk">Пресет: Риск-контроль</option>
        </select>
        <select v-model="assetClassFilter">
          <option value="all">Все классы</option>
          <option value="stock">Акции</option>
          <option value="bond">Облигации</option>
          <option value="etf">ETF</option>
          <option value="fund">Фонды</option>
          <option value="futures">Фьючерсы</option>
          <option value="options">Опционы</option>
          <option value="currency">Валюта</option>
        </select>
        <select v-model="resultFilter">
          <option value="all">Любой результат</option>
          <option value="profit">Прибыльные</option>
          <option value="loss">Убыточные</option>
        </select>
        <input v-model.trim="search" placeholder="Поиск тикера/названия" />
      </div>
    </div>

    <div class="metrics-grid-large">
      <div class="metric-card primary">
        <span class="metric-label">Общая стоимость</span>
        <span class="metric-value">{{ formatNumber(data.summary?.total_value) }} ₽</span>
        <span class="metric-change" :class="data.summary?.profit_loss >= 0 ? 'positive' : 'negative'">
          {{ data.summary?.profit_loss >= 0 ? '+' : '' }}{{ formatNumber(data.summary?.profit_loss) }} ₽
          ({{ data.summary?.profit_loss_percent?.toFixed(2) }}%)
        </span>
        <svg viewBox="0 0 220 50" class="sparkline" v-if="sparklinePath">
          <path :d="sparklinePath" fill="none" stroke="#fff" stroke-width="2" />
        </svg>
      </div>
      <div class="metric-card">
        <span class="metric-label">Риск-скор</span>
        <span class="metric-value">{{ riskHealthScore.toFixed(1) }}/100</span>
      </div>
      <div class="metric-card">
        <span class="metric-label">Концентрация топ-3</span>
        <span class="metric-value">{{ Number(data.risk?.top_3_concentration || 0).toFixed(1) }}%</span>
      </div>
      <div class="metric-card">
        <span class="metric-label">Диверсификация</span>
        <span class="metric-value">{{ Number(data.risk?.effective_positions || 0).toFixed(1) }}</span>
      </div>
    </div>

    <h3 class="subsection-title">Доходность</h3>
    <div class="metrics-grid">
      <div class="metric-card small">
        <span class="metric-label">За день</span>
        <span class="metric-value" :class="data.returns?.daily >= 0 ? 'positive' : 'negative'">
          {{ data.returns?.daily >= 0 ? '+' : '' }}{{ data.returns?.daily?.toFixed(4) }}%
        </span>
      </div>
      <div class="metric-card small">
        <span class="metric-label">За неделю</span>
        <span class="metric-value" :class="data.returns?.weekly >= 0 ? 'positive' : 'negative'">
          {{ data.returns?.weekly >= 0 ? '+' : '' }}{{ data.returns?.weekly?.toFixed(2) }}%
        </span>
      </div>
      <div class="metric-card small">
        <span class="metric-label">За месяц</span>
        <span class="metric-value" :class="data.returns?.monthly >= 0 ? 'positive' : 'negative'">
          {{ data.returns?.monthly >= 0 ? '+' : '' }}{{ data.returns?.monthly?.toFixed(2) }}%
        </span>
      </div>
      <div class="metric-card small">
        <span class="metric-label">За год</span>
        <span class="metric-value" :class="data.returns?.yearly >= 0 ? 'positive' : 'negative'">
          {{ data.returns?.yearly >= 0 ? '+' : '' }}{{ data.returns?.yearly?.toFixed(2) }}%
        </span>
      </div>
    </div>

    <div class="split-grid">
      <div class="panel">
        <h3 class="subsection-title">Структура (donut)</h3>
        <svg viewBox="0 0 160 160" class="donut">
          <circle cx="80" cy="80" r="54" fill="none" stroke="#e5e7eb" stroke-width="20" />
          <circle
            v-for="seg in donutSegments"
            :key="seg.key"
            cx="80"
            cy="80"
            r="54"
            fill="none"
            :stroke="seg.color"
            stroke-width="20"
            :stroke-dasharray="seg.dashArray"
            :stroke-dashoffset="seg.dashOffset"
            transform="rotate(-90 80 80)"
          />
        </svg>
        <div class="legend">
          <div v-for="cls in data.allocation?.by_class || []" :key="cls.asset_class" class="legend-row">
            <span class="dot" :style="{ backgroundColor: getClassColor(cls.asset_class) }"></span>
            <span>{{ getAssetClassName(cls.asset_class) }}</span>
            <span>{{ Number(cls.weight || 0).toFixed(1) }}%</span>
          </div>
        </div>
      </div>

      <div class="panel">
        <h3 class="subsection-title">Топ-вкладчики результата</h3>
        <div class="top-list">
          <div class="top-col">
            <strong>Лидеры роста</strong>
            <div v-for="a in topGainers" :key="'g'+a.ticker" class="top-row">
              <span>{{ a.ticker }}</span>
              <span class="positive">+{{ Number(a.profit_loss_percent || 0).toFixed(2) }}%</span>
            </div>
          </div>
          <div class="top-col">
            <strong>Лидеры падения</strong>
            <div v-for="a in topLosers" :key="'l'+a.ticker" class="top-row">
              <span>{{ a.ticker }}</span>
              <span class="negative">{{ Number(a.profit_loss_percent || 0).toFixed(2) }}%</span>
            </div>
          </div>
        </div>
      </div>
    </div>

    <div class="split-grid">
      <div class="panel">
        <h3 class="subsection-title">Waterfall P/L (оценка)</h3>
        <div class="wf-row">
          <span>Рыночный эффект</span>
          <span :class="marketEffect >= 0 ? 'positive' : 'negative'">{{ signed(marketEffect) }} ₽</span>
        </div>
        <div class="wf-row">
          <span>Доход (див/куп, мес.)</span>
          <span class="positive">{{ signed(incomeEffect) }} ₽</span>
        </div>
        <div class="wf-row">
          <span>FX эффект (оценка)</span>
          <span :class="fxEffect >= 0 ? 'positive' : 'negative'">{{ signed(fxEffect) }} ₽</span>
        </div>
        <div class="wf-row total">
          <span>Итог</span>
          <span :class="totalEffect >= 0 ? 'positive' : 'negative'">{{ signed(totalEffect) }} ₽</span>
        </div>
      </div>

      <div class="panel">
        <h3 class="subsection-title">What-if сценарий</h3>
        <div class="scenario-row">
          <label>Рынок, %</label>
          <input type="range" min="-25" max="10" v-model.number="marketShock" />
          <span>{{ marketShock }}%</span>
        </div>
        <div class="scenario-row">
          <label>USD/EUR, %</label>
          <input type="range" min="-15" max="15" v-model.number="fxShock" />
          <span>{{ fxShock }}%</span>
        </div>
        <div class="wf-row total">
          <span>Оценка влияния</span>
          <span :class="scenarioImpact >= 0 ? 'positive' : 'negative'">{{ signed(scenarioImpact) }} ₽</span>
        </div>
      </div>
    </div>

    <h3 class="subsection-title">Распределение по классам активов</h3>
    <div class="allocation-bars">
      <div
        v-for="cls in filteredByClass"
        :key="cls.asset_class"
        class="allocation-bar-item"
      >
        <div class="allocation-info">
          <span class="allocation-name">{{ getAssetClassName(cls.asset_class) }}</span>
          <span class="allocation-value">{{ formatNumber(cls.total_value) }} ₽ ({{ cls.weight?.toFixed(1) }}%)</span>
        </div>
        <div class="allocation-bar">
          <div class="allocation-fill" :style="{ width: cls.weight + '%', backgroundColor: getClassColor(cls.asset_class) }"></div>
        </div>
      </div>
    </div>
  </section>
</template>

<script setup>
import { computed, ref, watch } from 'vue'

const props = defineProps({
  data: { type: Object, default: () => ({}) },
  history: { type: Object, default: () => ({ history: [], metrics: {} }) },
  income: { type: Object, default: () => ({ total_income: {} }) },
})

const preset = ref('balanced')
const assetClassFilter = ref('all')
const resultFilter = ref('all')
const search = ref('')
const marketShock = ref(-10)
const fxShock = ref(5)
const PREFS_KEY = 'analytics.overview.prefs.v1'

try {
  const raw = localStorage.getItem(PREFS_KEY)
  if (raw) {
    const p = JSON.parse(raw)
    if (p.preset) preset.value = p.preset
    if (p.assetClassFilter) assetClassFilter.value = p.assetClassFilter
    if (p.resultFilter) resultFilter.value = p.resultFilter
    if (typeof p.search === 'string') search.value = p.search
    if (typeof p.marketShock === 'number') marketShock.value = p.marketShock
    if (typeof p.fxShock === 'number') fxShock.value = p.fxShock
  }
} catch (_) {
  /* ignore */
}

watch([preset, assetClassFilter, resultFilter, search, marketShock, fxShock], () => {
  try {
    localStorage.setItem(
      PREFS_KEY,
      JSON.stringify({
        preset: preset.value,
        assetClassFilter: assetClassFilter.value,
        resultFilter: resultFilter.value,
        search: search.value,
        marketShock: marketShock.value,
        fxShock: fxShock.value,
      })
    )
  } catch (_) {
    /* ignore */
  }
})

const assets = computed(() => props.data?.allocation?.by_asset || [])
const filteredAssets = computed(() => {
  const q = search.value.toLowerCase()
  return assets.value.filter((a) => {
    if (assetClassFilter.value !== 'all' && (a.asset_class || '') !== assetClassFilter.value) return false
    if (resultFilter.value === 'profit' && !(Number(a.profit_loss || 0) > 0)) return false
    if (resultFilter.value === 'loss' && !(Number(a.profit_loss || 0) < 0)) return false
    if (q) {
      const t = `${a.ticker || ''} ${a.name || ''}`.toLowerCase()
      if (!t.includes(q)) return false
    }
    return true
  })
})

const filteredByClass = computed(() => {
  if (assetClassFilter.value === 'all') return props.data?.allocation?.by_class || []
  return (props.data?.allocation?.by_class || []).filter((x) => x.asset_class === assetClassFilter.value)
})

const sparklinePath = computed(() => {
  const h = props.history?.history || []
  if (h.length < 2) return ''
  const values = h.map((x) => Number(x.value || 0))
  const minV = Math.min(...values)
  const maxV = Math.max(...values)
  const range = maxV - minV || 1
  const pts = values.map((v, i) => {
    const x = (i / (values.length - 1)) * 220
    const y = 46 - ((v - minV) / range) * 40
    return `${x},${y}`
  })
  return `M ${pts.join(' L ')}`
})

const donutSegments = computed(() => {
  const list = props.data?.allocation?.by_class || []
  const circumference = 2 * Math.PI * 54
  let offset = 0
  return list.map((x) => {
    const share = Number(x.weight || 0) / 100
    const len = circumference * share
    const seg = {
      key: x.asset_class,
      color: getClassColor(x.asset_class),
      dashArray: `${len} ${circumference - len}`,
      dashOffset: -offset,
    }
    offset += len
    return seg
  })
})

const topGainers = computed(() =>
  [...filteredAssets.value].sort((a, b) => Number(b.profit_loss_percent || 0) - Number(a.profit_loss_percent || 0)).slice(0, 3)
)
const topLosers = computed(() =>
  [...filteredAssets.value].sort((a, b) => Number(a.profit_loss_percent || 0) - Number(b.profit_loss_percent || 0)).slice(0, 3)
)

const riskHealthScore = computed(() => {
  const vol = Number(props.data?.risk?.volatility || 0)
  const conc = Number(props.data?.risk?.top_3_concentration || 0)
  const div = Number(props.data?.risk?.diversification_score || 0)
  const score = 100 - (vol * 1.5) - (conc * 0.5) + (div * 0.2)
  return Math.max(0, Math.min(100, score))
})

const incomeEffect = computed(() => Number(props.income?.total_income?.monthly || 0))
const marketEffect = computed(() => Number(props.data?.summary?.profit_loss || 0) - incomeEffect.value)
const nonRubWeight = computed(() => {
  const list = props.data?.allocation?.by_currency || []
  const fx = list.filter((x) => (x.currency || 'RUB') !== 'RUB').reduce((s, x) => s + Number(x.weight || 0), 0)
  return fx / 100
})
const fxEffect = computed(() => marketEffect.value * nonRubWeight.value * 0.25)
const totalEffect = computed(() => marketEffect.value + incomeEffect.value + fxEffect.value)
const scenarioImpact = computed(() => {
  const assetsValue = Number(props.data?.summary?.assets_value || 0)
  const beta = Number(props.data?.risk?.volatility || 15) / 20
  const marketPart = assetsValue * (marketShock.value / 100) * beta
  const fxPart = assetsValue * nonRubWeight.value * (fxShock.value / 100)
  return marketPart + fxPart
})

function applyPreset() {
  if (preset.value === 'income') {
    assetClassFilter.value = 'bond'
    resultFilter.value = 'all'
    marketShock.value = -5
    fxShock.value = 2
  } else if (preset.value === 'risk') {
    assetClassFilter.value = 'all'
    resultFilter.value = 'loss'
    marketShock.value = -15
    fxShock.value = 8
  } else {
    assetClassFilter.value = 'all'
    resultFilter.value = 'all'
    marketShock.value = -10
    fxShock.value = 5
  }
}

function signed(v) {
  const n = Number(v || 0)
  return `${n >= 0 ? '+' : ''}${formatNumber(n)}`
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
    stock: 'Акции', bond: 'Облигации', etf: 'ETF', fund: 'Фонды',
    futures: 'Фьючерсы', options: 'Опционы', currency: 'Валюты',
  }
  return names[assetClass] || assetClass
}

function getClassColor(assetClass) {
  const colors = {
    stock: '#4f46e5', bond: '#0891b2', etf: '#7c3aed', fund: '#059669',
    futures: '#dc2626', options: '#ea580c', currency: '#64748b',
  }
  return colors[assetClass] || '#6b7280'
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

.overview-controls {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 8px;
  min-width: 700px;
}

.overview-controls select,
.overview-controls input {
  border: 1px solid #d1d5db;
  border-radius: 8px;
  padding: 8px 10px;
  font-size: 13px;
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

.metrics-grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 16px;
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

.metric-card.primary .metric-change {
  color: rgba(255, 255, 255, 0.9);
}

.sparkline {
  width: 100%;
  height: 50px;
}

.metric-card.small {
  padding: 16px;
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

.metric-change {
  font-size: 14px;
  font-weight: 500;
}

.positive {
  color: #16a34a;
}

.negative {
  color: #dc2626;
}

.subsection-title {
  font-size: 16px;
  font-weight: 600;
  color: #1a1a2e;
  margin-bottom: 16px;
  margin-top: 24px;
}

.allocation-bars {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.split-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px;
  margin-top: 14px;
}

.panel {
  background: #fafbfc;
  border-radius: 12px;
  padding: 12px;
}

.legend {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.legend-row {
  display: grid;
  grid-template-columns: 14px 1fr auto;
  gap: 8px;
  font-size: 12px;
  align-items: center;
}

.dot {
  width: 10px;
  height: 10px;
  border-radius: 999px;
}

.donut {
  width: 160px;
  height: 160px;
  display: block;
  margin: 0 auto 8px;
}

.top-list {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 10px;
}

.top-col {
  background: #fff;
  border: 1px solid #e5e7eb;
  border-radius: 10px;
  padding: 10px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.top-row {
  display: flex;
  justify-content: space-between;
  font-size: 13px;
}

.wf-row {
  display: flex;
  justify-content: space-between;
  padding: 6px 0;
  font-size: 13px;
}

.wf-row.total {
  border-top: 1px solid #e5e7eb;
  margin-top: 6px;
  padding-top: 8px;
  font-weight: 600;
}

.scenario-row {
  display: grid;
  grid-template-columns: 100px 1fr 44px;
  gap: 8px;
  align-items: center;
  font-size: 13px;
  margin-bottom: 8px;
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
</style>
