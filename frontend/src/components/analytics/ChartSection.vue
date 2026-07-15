<template>
  <section class="section">
    <div class="section-header">
      <h2>График актива</h2>
      <div class="chart-controls">
        <select v-model="ticker" @change="onTickerChange" class="asset-select">
          <option value="">Выберите актив</option>
          <option
            v-for="asset in assets"
            :key="`${asset.portfolio_id ?? ''}-${asset.ticker}`"
            :value="compositeTicker(asset)"
          >
            {{ asset.ticker }} - {{ asset.name }}
            <template v-if="showPortfolioSuffix(asset)"> (портфель {{ asset.portfolio_id }})</template>
          </option>
        </select>
        <select v-model="period" @change="$emit('periodChange', period)" class="period-select">
          <option value="1D">1 день</option>
          <option value="1W">1 неделя</option>
          <option value="1M">1 месяц</option>
          <option value="3M">3 месяца</option>
          <option value="6M">6 месяцев</option>
          <option value="1Y">1 год</option>
          <option value="All">Всё время</option>
        </select>
        <select v-model="chartMetric" class="period-select">
          <option value="price">Цена</option>
          <option value="return">Доходность, %</option>
          <option value="drawdown">Просадка, %</option>
          <option value="volume">Объём</option>
        </select>
        <select v-model="smoothing" class="period-select">
          <option value="none">Без сглаживания</option>
          <option value="sma5">SMA 5</option>
          <option value="sma20">SMA 20</option>
        </select>
        <select v-model="directionFilter" class="period-select">
          <option value="all">Все дни</option>
          <option value="up">Только рост</option>
          <option value="down">Только падение</option>
        </select>
      </div>
    </div>

    <div v-if="history.ticker" class="chart-container">
      <div class="chart-header">
        <div class="chart-ticker-info">
          <span class="chart-ticker">{{ history.ticker }}</span>
          <span class="chart-price">{{ formatNumber(history.current_price) }} ₽</span>
          <span 
            class="chart-change"
            :class="history.metrics?.change >= 0 ? 'positive' : 'negative'"
          >
            {{ history.metrics?.change >= 0 ? '+' : '' }}{{ history.metrics?.change }} ₽
            ({{ history.metrics?.change_percent }}%)
          </span>
        </div>
        <div class="chart-subtitle">
          Метрика: {{ metricLabel }} · Точек: {{ normalizedSeries.length }}
        </div>
      </div>

      <div class="price-chart">
        <svg viewBox="0 0 800 300" class="chart-svg">
          <defs>
            <linearGradient id="chartGradient" x1="0%" y1="0%" x2="0%" y2="100%">
              <stop offset="0%" style="stop-color:#4f46e5;stop-opacity:0.3" />
              <stop offset="100%" style="stop-color:#4f46e5;stop-opacity:0" />
            </linearGradient>
          </defs>
          <g class="grid">
            <line v-for="i in 5" :key="'h'+i" :x1="0" :y1="(i-1)*75" :x2="800" :y2="(i-1)*75" stroke="#e8e8f0" />
          </g>
          <path :d="areaPath" fill="url(#chartGradient)" />
          <path :d="linePath" fill="none" stroke="#4f46e5" stroke-width="2" />
          <path v-if="overlayPath" :d="overlayPath" fill="none" stroke="#f59e0b" stroke-width="1.5" stroke-dasharray="5 4" />
        </svg>
      </div>

      <div class="metrics-grid">
        <div class="metric-card">
          <span class="metric-label">Изменение</span>
          <span class="metric-value" :class="history.metrics?.change >= 0 ? 'positive' : 'negative'">
            {{ history.metrics?.change >= 0 ? '+' : '' }}{{ history.metrics?.change }} ₽
          </span>
        </div>
        <div class="metric-card">
          <span class="metric-label">Волатильность</span>
          <span class="metric-value">{{ history.metrics?.volatility }}%</span>
        </div>
        <div class="metric-card">
          <span class="metric-label">Max Drawdown</span>
          <span class="metric-value negative">-{{ history.metrics?.max_drawdown }}%</span>
        </div>
        <div class="metric-card">
          <span class="metric-label">Период High</span>
          <span class="metric-value">{{ formatNumber(history.metrics?.high) }} ₽</span>
        </div>
        <div class="metric-card">
          <span class="metric-label">Период Low</span>
          <span class="metric-value">{{ formatNumber(history.metrics?.low) }} ₽</span>
        </div>
        <div class="metric-card">
          <span class="metric-label">Средний объём</span>
          <span class="metric-value">{{ formatNumber(history.metrics?.avg_volume) }}</span>
        </div>
        <div class="metric-card">
          <span class="metric-label">Sharpe (упрощ.)</span>
          <span class="metric-value">{{ sharpeRatio.toFixed(2) }}</span>
        </div>
        <div class="metric-card">
          <span class="metric-label">Win Rate</span>
          <span class="metric-value">{{ winRate.toFixed(1) }}%</span>
        </div>
        <div class="metric-card">
          <span class="metric-label">Profit Factor</span>
          <span class="metric-value">{{ profitFactorText }}</span>
        </div>
        <div class="metric-card">
          <span class="metric-label">Ср. изменение / день</span>
          <span class="metric-value">{{ avgDailyMove.toFixed(2) }}%</span>
        </div>
      </div>
    </div>

    <div v-else class="empty-state">
      <p>Выберите актив для просмотра графика</p>
    </div>
  </section>
</template>

<script setup>
import { ref, computed, watch } from 'vue'

const props = defineProps({
  assets: {
    type: Array,
    default: () => []
  },
  history: {
    type: Object,
    default: () => ({})
  },
  selectedTicker: {
    type: String,
    default: ''
  },
  selectedPeriod: {
    type: String,
    default: '1M'
  }
})

const emit = defineEmits(['tickerChange', 'periodChange'])

const ticker = ref('')
const period = ref(props.selectedPeriod)
const chartMetric = ref('price')
const smoothing = ref('none')
const directionFilter = ref('all')

/** Уникальное value в select при нескольких портфелях с одним тикером; API истории — по чистому тикеру. */
function compositeTicker(asset) {
  const pid = asset.portfolio_id
  if (pid != null && pid !== '') return `${pid}/${asset.ticker}`
  return asset.ticker
}

function parseApiTicker(composite) {
  if (!composite) return ''
  const i = composite.indexOf('/')
  if (i <= 0) return composite
  const left = composite.slice(0, i)
  if (/^\d+$/.test(left)) return composite.slice(i + 1)
  return composite
}

function syncTickerFromProps() {
  const st = props.selectedTicker
  const assets = props.assets
  if (!st || !assets?.length) {
    ticker.value = st || ''
    return
  }
  const match = assets.find((a) => a.ticker === st)
  ticker.value = match ? compositeTicker(match) : st
}

watch(() => props.selectedTicker, () => syncTickerFromProps(), { immediate: true })

watch(() => props.selectedPeriod, (newVal) => {
  period.value = newVal
})

const linePath = computed(() => {
  if (!normalizedSeries.value.length) return ''
  const data = normalizedSeries.value
  const vals = data.map((d) => d.value)
  const minPrice = Math.min(...vals)
  const maxPrice = Math.max(...vals)
  const range = maxPrice - minPrice || 1
  
  const points = data.map((d, i) => {
    const x = data.length === 1 ? 0 : (i / (data.length - 1)) * 800
    const y = 300 - ((d.value - minPrice) / range) * 280 - 10
    return `${x},${y}`
  })
  
  return `M ${points.join(' L ')}`
})

const areaPath = computed(() => {
  if (!normalizedSeries.value.length) return ''
  const data = normalizedSeries.value
  const vals = data.map((d) => d.value)
  const minPrice = Math.min(...vals)
  const maxPrice = Math.max(...vals)
  const range = maxPrice - minPrice || 1
  
  const points = data.map((d, i) => {
    const x = data.length === 1 ? 0 : (i / (data.length - 1)) * 800
    const y = 300 - ((d.value - minPrice) / range) * 280 - 10
    return `${x},${y}`
  })
  
  return `M 0,300 L ${points.join(' L ')} L 800,300 Z`
})

const overlayPath = computed(() => {
  if (smoothing.value === 'none' || !normalizedSeries.value.length) return ''
  const window = smoothing.value === 'sma20' ? 20 : 5
  const src = normalizedSeries.value
  const values = src.map((_, i) => {
    const from = Math.max(0, i - window + 1)
    const part = src.slice(from, i + 1).map((x) => x.value)
    return part.reduce((s, v) => s + v, 0) / part.length
  })
  const minV = Math.min(...src.map((x) => x.value))
  const maxV = Math.max(...src.map((x) => x.value))
  const range = maxV - minV || 1
  const points = values.map((v, i) => {
    const x = src.length === 1 ? 0 : (i / (src.length - 1)) * 800
    const y = 300 - ((v - minV) / range) * 280 - 10
    return `${x},${y}`
  })
  return `M ${points.join(' L ')}`
})

const normalizedSeries = computed(() => {
  const src = props.history.history || []
  if (!src.length) return []
  const withBase = src.map((d, i) => {
    const close = Number(d.close || 0)
    const prev = i > 0 ? Number(src[i - 1].close || close) : close
    const diffPct = prev ? ((close - prev) / prev) * 100 : 0
    let value = close
    if (chartMetric.value === 'return') {
      const base = Number(src[0].close || 1)
      value = base ? ((close - base) / base) * 100 : 0
    } else if (chartMetric.value === 'drawdown') {
      const peak = Math.max(...src.slice(0, i + 1).map((x) => Number(x.close || 0)))
      value = peak ? ((close - peak) / peak) * 100 : 0
    } else if (chartMetric.value === 'volume') {
      value = Number(d.volume || 0)
    }
    return {
      ...d,
      close,
      diffPct,
      value,
    }
  })
  return withBase.filter((d) => {
    if (directionFilter.value === 'up') return d.diffPct >= 0
    if (directionFilter.value === 'down') return d.diffPct < 0
    return true
  })
})

const metricLabel = computed(() => {
  if (chartMetric.value === 'return') return 'доходность'
  if (chartMetric.value === 'drawdown') return 'просадка'
  if (chartMetric.value === 'volume') return 'объём'
  return 'цена'
})

const dailyReturns = computed(() => {
  const rows = props.history.history || []
  const out = []
  for (let i = 1; i < rows.length; i += 1) {
    const prev = Number(rows[i - 1].close || 0)
    const cur = Number(rows[i].close || 0)
    if (!prev) continue
    out.push(((cur - prev) / prev) * 100)
  }
  return out
})

const sharpeRatio = computed(() => {
  const r = dailyReturns.value
  if (!r.length) return 0
  const avg = r.reduce((s, v) => s + v, 0) / r.length
  const variance = r.reduce((s, v) => s + (v - avg) ** 2, 0) / r.length
  const std = Math.sqrt(variance)
  if (!std) return 0
  return (avg / std) * Math.sqrt(252)
})

const winRate = computed(() => {
  const r = dailyReturns.value
  if (!r.length) return 0
  const wins = r.filter((x) => x > 0).length
  return (wins / r.length) * 100
})

const profitFactorText = computed(() => {
  const r = dailyReturns.value
  if (!r.length) return '—'
  const grossProfit = r.filter((x) => x > 0).reduce((s, v) => s + v, 0)
  const grossLoss = Math.abs(r.filter((x) => x < 0).reduce((s, v) => s + v, 0))
  if (!grossLoss) return '∞'
  return (grossProfit / grossLoss).toFixed(2)
})

const avgDailyMove = computed(() => {
  const r = dailyReturns.value
  if (!r.length) return 0
  return r.reduce((s, v) => s + Math.abs(v), 0) / r.length
})

function formatNumber(num) {
  if (num === null || num === undefined) return '0'
  return new Intl.NumberFormat('ru-RU', {
    minimumFractionDigits: 0,
    maximumFractionDigits: 2,
  }).format(num)
}

function onTickerChange() {
  emit('tickerChange', parseApiTicker(ticker.value))
}

function showPortfolioSuffix(asset) {
  if (asset.portfolio_id == null) return false
  return props.assets.filter((a) => a.ticker === asset.ticker).length > 1
}

// Автоматически выбрать первый актив при загрузке данных; синхронизация value селекта
watch(
  () => props.assets,
  (newAssets) => {
    if (newAssets && newAssets.length > 0 && !props.selectedTicker) {
      emit('tickerChange', newAssets[0].ticker)
    }
    syncTickerFromProps()
  },
  { immediate: true }
)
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

.chart-controls {
  display: flex;
  gap: 12px;
}

.asset-select,
.period-select {
  padding: 8px 12px;
  border: 2px solid #e8e8f0;
  border-radius: 8px;
  font-size: 14px;
}

.chart-container {
  margin-bottom: 24px;
}

.chart-header {
  margin-bottom: 16px;
}

.chart-ticker-info {
  display: flex;
  align-items: baseline;
  gap: 16px;
}

.chart-subtitle {
  font-size: 12px;
  color: #6b7280;
  margin-top: 6px;
}

.chart-ticker {
  font-size: 24px;
  font-weight: 700;
  color: #1a1a2e;
}

.chart-price {
  font-size: 28px;
  font-weight: 700;
  color: #1a1a2e;
}

.chart-change {
  font-size: 16px;
  font-weight: 500;
}

.positive {
  color: #16a34a;
}

.negative {
  color: #dc2626;
}

.price-chart {
  margin-bottom: 24px;
}

.chart-svg {
  width: 100%;
  height: 300px;
}

.metrics-grid {
  display: grid;
  grid-template-columns: repeat(5, 1fr);
  gap: 12px;
}

.metric-card {
  background: #fafbfc;
  border-radius: 8px;
  padding: 12px;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.metric-label {
  font-size: 11px;
  color: #6b7280;
}

.metric-value {
  font-size: 14px;
  font-weight: 600;
  color: #1a1a2e;
}

.empty-state {
  text-align: center;
  padding: 40px;
  color: #6b7280;
}
</style>
