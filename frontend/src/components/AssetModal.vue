<template>
  <div class="modal-overlay" @click.self="$emit('close')">
    <div class="modal-content">
      <button class="close-btn" @click="$emit('close')">×</button>
      
      <div class="modal-header">
        <div class="asset-title">
          <h2>{{ asset.ticker }}</h2>
          <span class="asset-full-name">{{ asset.name }}</span>
        </div>
        <div class="asset-price">
          <div class="price-row">
            <span class="price">{{ formatNumber(currentPrice) }} ₽</span>
            <span 
              class="price-change"
              :class="{ positive: priceChange >= 0, negative: priceChange < 0 }"
              title="К текущей цене: от открытия или, если открытия нет, от последней цены закрытия"
            >
              {{ priceChange >= 0 ? '+' : '' }}{{ priceChange.toFixed(2) }}%
            </span>
          </div>
        </div>
      </div>
      
      <div class="chart-container">
        <div class="chart-area">
          <canvas ref="chartCanvas"></canvas>
          <div v-if="chartDataMessage" class="chart-data-message">
            {{ chartDataMessage }}
          </div>
        </div>
        <div class="chart-filters" role="group" aria-label="Период графика">
          <button 
            v-for="period in chartPeriods" 
            :key="period.value"
            type="button"
            :class="['filter-btn', { active: selectedChartPeriod === period.value }]"
            @click="changeChartPeriod(period.value)"
          >
            {{ period.label }}
          </button>
        </div>
      </div>
      
      <div v-if="showPaymentsBlock" class="payments-block">
        <div class="payments-header">
          <h3>{{ paymentsSectionTitle }}</h3>
          <div class="payments-tabs" role="tablist">
            <button
              type="button"
              :class="['tab-btn', { active: paymentsKind === primaryKind }]"
              @click="setPaymentsKind(primaryKind)"
            >
              {{ primaryTabLabel }}
            </button>
            <button
              type="button"
              :class="['tab-btn', { active: paymentsKind === 'all' }]"
              @click="setPaymentsKind('all')"
            >
              Все выплаты
            </button>
          </div>
        </div>
        <div class="payments-table-wrap">
          <div v-if="paymentsLoading" class="payments-muted">Загрузка…</div>
          <div v-else-if="paymentsError" class="payments-error">{{ paymentsError }}</div>
          <div v-else-if="!paymentsItems.length" class="payments-muted">
            По этому активу пока нет выплат.
          </div>
          <table v-else class="payments-table">
            <thead>
              <tr>
                <th v-if="paymentsKind === 'all'">Тип</th>
                <th>Дата</th>
                <th class="num">На ед.</th>
                <th v-if="hasQuantity" class="num">К позиции</th>
                <th>Валюта</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="row in paymentsItems" :key="row.id">
                <td v-if="paymentsKind === 'all'">{{ formatPaymentType(row.payment_type) }}</td>
                <td>{{ formatPaymentDate(row) }}</td>
                <td class="num">{{ formatNumber(row.value) }}</td>
                <td v-if="hasQuantity" class="num">{{ formatNumber(row.value * (asset.quantity || 0)) }}</td>
                <td>{{ row.currency }}</td>
              </tr>
            </tbody>
          </table>
        </div>
        <div class="payments-pager">
          <button
            type="button"
            class="pager-btn"
            :disabled="paymentsPage <= 0 || paymentsLoading"
            @click="goPaymentsPage(paymentsPage - 1)"
          >
            Назад
          </button>
          <span class="pager-info">
            {{ paymentsPage + 1 }} / {{ paymentsTotalPages }} (всего {{ paymentsTotal }})
          </span>
          <button
            type="button"
            class="pager-btn"
            :disabled="paymentsPage >= paymentsTotalPages - 1 || paymentsLoading"
            @click="goPaymentsPage(paymentsPage + 1)"
          >
            Вперёд
          </button>
        </div>
      </div>

      <div class="modal-sections">
        <template v-if="showStockBondDescriptions">
          <div class="info-section">
            <h3>Инструмент</h3>
            <p class="description">{{ assetDescription }}</p>
          </div>

          <div class="info-section">
            <h3>О компании</h3>
            <p class="section-hint">Краткая справка об эмитенте.</p>
            <p class="description company-about">{{ companyDescription }}</p>
          </div>
        </template>

        <div class="info-section">
          <h3>Детали позиции</h3>
          <div class="details-grid">
            <div class="detail-item">
              <span class="detail-label">Количество</span>
              <span class="detail-value">{{ asset.quantity }}</span>
            </div>
            <div class="detail-item">
              <span class="detail-label">Средняя цена</span>
              <span class="detail-value">{{ formatNumber(asset.average_price) }} ₽</span>
            </div>
            <div class="detail-item">
              <span class="detail-label">Текущая стоимость</span>
              <span class="detail-value">{{ formatNumber(asset.current_value) }} ₽</span>
            </div>
            <div class="detail-item">
              <span class="detail-label">Прибыль/Убыток</span>
              <span 
                class="detail-value"
                :class="{ positive: asset.profit_loss >= 0, negative: asset.profit_loss < 0 }"
              >
                {{ asset.profit_loss >= 0 ? '+' : '' }}{{ formatNumber(asset.profit_loss) }} ₽
              </span>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onBeforeUnmount, onUnmounted, watch, nextTick } from 'vue'
import { Chart, registerables } from 'chart.js'
import { useMarketStore } from '../stores/market'
import api from '../services/api'

Chart.register(...registerables)

const props = defineProps({
  asset: {
    type: Object,
    required: true,
  },
})

const emit = defineEmits(['close'])

const marketStore = useMarketStore()
const chartCanvas = ref(null)
const chartInstance = ref(null)
const selectedChartPeriod = ref('1y')
const chartDataMessage = ref('')

const chartPeriods = [
  { value: '1d', label: '1 день' },
  { value: '1m', label: '1 месяц' },
  { value: '3m', label: '3 месяца' },
  { value: '6m', label: '6 месяцев' },
  { value: '1y', label: '1 год' },
]

const PAYMENTS_PAGE_SIZE = 10

const assetClassLower = computed(() => {
  const raw = props.asset.asset_class || props.asset.assetClass || 'stock'
  return String(raw).toLowerCase()
})

/** Блоки «Инструмент» и «О компании» — только акции и облигации */
const showStockBondDescriptions = computed(() => {
  const c = assetClassLower.value
  return c === 'stock' || c === 'bond'
})

const showPaymentsBlock = computed(() => {
  const c = assetClassLower.value
  return ['stock', 'bond', 'etf', 'fund'].includes(c)
})

const primaryKind = computed(() => {
  const c = assetClassLower.value
  if (c === 'bond') return 'coupon'
  if (c === 'fund') return 'fund_distribution'
  return 'dividend'
})

const paymentsSectionTitle = computed(() => {
  const c = assetClassLower.value
  if (c === 'bond') return 'Купоны'
  if (c === 'fund') return 'Выплаты'
  return 'Дивиденды'
})

const primaryTabLabel = computed(() => {
  const c = assetClassLower.value
  if (c === 'bond') return 'Купоны'
  if (c === 'fund') return 'Выплаты фонда'
  return 'Дивиденды'
})

const hasQuantity = computed(() => Number(props.asset.quantity) > 0)

const paymentsKind = ref('dividend')
const paymentsPage = ref(0)
const paymentsItems = ref([])
const paymentsTotal = ref(0)
const paymentsLoading = ref(false)
const paymentsError = ref('')

const paymentsTotalPages = computed(() =>
  Math.max(1, Math.ceil(paymentsTotal.value / PAYMENTS_PAGE_SIZE))
)

function setPaymentsKind(kind) {
  paymentsKind.value = kind
  paymentsPage.value = 0
  loadPayments()
}

function goPaymentsPage(page) {
  const p = Math.max(0, Math.min(page, paymentsTotalPages.value - 1))
  paymentsPage.value = p
  loadPayments()
}

function formatPaymentType(t) {
  const map = {
    dividend: 'Дивиденд',
    coupon: 'Купон',
    amortization: 'Амортизация',
    fund_distribution: 'Выплата фонда',
  }
  return map[t] || t
}

function formatPaymentDate(row) {
  const d = row.payment_date || row.record_date
  if (!d) return '—'
  const date = new Date(d)
  return date.toLocaleDateString('ru-RU', { day: 'numeric', month: 'short', year: 'numeric' })
}

async function loadPayments() {
  if (!showPaymentsBlock.value) return
  paymentsLoading.value = true
  paymentsError.value = ''
  try {
    const kind = paymentsKind.value
    const res = await api.get(`/market/securities/${encodeURIComponent(props.asset.ticker)}/payments`, {
      params: {
        kind,
        limit: PAYMENTS_PAGE_SIZE,
        offset: paymentsPage.value * PAYMENTS_PAGE_SIZE,
      },
    })
    paymentsItems.value = res.data.items || []
    paymentsTotal.value = res.data.total ?? 0
  } catch (e) {
    paymentsItems.value = []
    paymentsTotal.value = 0
    const d = e.response?.data?.detail
    paymentsError.value = Array.isArray(d)
      ? d.map((x) => x.msg || JSON.stringify(x)).join('; ')
      : d || e.message || 'Не удалось загрузить выплаты'
  } finally {
    paymentsLoading.value = false
  }
}

const marketQuote = ref(null)

const currentPrice = computed(() => {
  const q = marketQuote.value
  if (q?.last_price != null) return q.last_price
  return props.asset.current_price ?? props.asset.last_price ?? props.asset.average_price
})

function referenceBaseForChange(obj) {
  if (!obj) return null
  const open = obj.open_price
  if (open != null && Number(open) > 0) return Number(open)
  const pc = obj.prev_close
  if (pc != null && Number(pc) > 0) return Number(pc)
  const cl = obj.close_price
  if (cl != null && Number(cl) > 0) return Number(cl)
  return null
}

/** К текущей цене: от открытия; без открытия — от закрытия (prev_close / close). Не P&L портфеля. */
const priceChange = computed(() => {
  const q = marketQuote.value
  if (q?.change_percent != null && q.change_percent !== '') return Number(q.change_percent)
  if (q?.change != null && q.change !== '') return Number(q.change)
  if (q?.last_price != null) {
    const base = referenceBaseForChange(q)
    if (base != null && base > 0) {
      return ((Number(q.last_price) / base) - 1) * 100
    }
  }
  const lp = props.asset.last_price ?? props.asset.current_price
  const baseA = referenceBaseForChange(props.asset)
  if (lp != null && baseA != null && baseA > 0) {
    return ((Number(lp) / baseA) - 1) * 100
  }
  if (props.asset.change_percent != null) return Number(props.asset.change_percent)
  if (props.asset.change != null) return Number(props.asset.change)
  return 0
})

const MSG_NO_COMPANY = 'Сведений о компании нет.'

const assetDescription = ref('Загрузка…')
const companyDescription = ref('Загрузка…')

function formatNumber(num) {
  if (num === null || num === undefined) return '0'
  return new Intl.NumberFormat('ru-RU', {
    minimumFractionDigits: 0,
    maximumFractionDigits: 2,
  }).format(num)
}

async function loadAssetDetails() {
  try {
    const data = await marketStore.fetchAssetData(props.asset.ticker)
    marketQuote.value = data || null
    if (!showStockBondDescriptions.value) {
      assetDescription.value = ''
      companyDescription.value = ''
      return
    }
    if (data) {
      const parts = [data.name, data.ticker, data.asset_class].filter(Boolean)
      assetDescription.value = parts.length ? parts.join(' · ') : '—'
      const cd = (data.company_description && String(data.company_description).trim()) || ''
      companyDescription.value = cd || MSG_NO_COMPANY
    } else if (showStockBondDescriptions.value) {
      assetDescription.value = '—'
      companyDescription.value = MSG_NO_COMPANY
    }
  } catch (error) {
    marketQuote.value = null
    if (showStockBondDescriptions.value) {
      assetDescription.value = '—'
      companyDescription.value = MSG_NO_COMPANY
    } else {
      assetDescription.value = ''
      companyDescription.value = ''
    }
  }
}

/** Счётчик запросов графика: отмена устаревших ответов при смене периода/тикера. */
let chartLoadSeq = 0

/** Останавливает RAF-аниматор и уничтожает инстанс — иначе возможен draw с null ctx (clipArea → save). */
function disposeChart(chart) {
  if (!chart) return
  try {
    if (typeof chart.stop === 'function') chart.stop()
  } catch (_) {
    /* ignore */
  }
  try {
    chart.destroy()
  } catch (_) {
    /* ignore */
  }
}

/** Снимает любой Chart, привязанный к canvas (в т.ч. если ref потерялся после ошибки). */
function disposeChartOnCanvas(canvas) {
  if (!canvas) return
  const existing = Chart.getChart(canvas)
  if (existing) disposeChart(existing)
}

function parseLabelDate(label) {
  if (!label || typeof label !== 'string') return null
  const day = label.slice(0, 10)
  const [y, m, d] = day.split('-').map(Number)
  if (!y || !m || !d) return null
  return new Date(Date.UTC(y, m - 1, d))
}

function daysSinceStart(labels, index) {
  const t0 = parseLabelDate(labels[0])
  const t = parseLabelDate(labels[index])
  if (!t0 || !t) return 0
  return Math.round((t.getTime() - t0.getTime()) / 86400000)
}

function isNewMonth(labels, index) {
  if (index <= 0) return true
  const a = labels[index - 1].slice(0, 7)
  const b = labels[index].slice(0, 7)
  return a !== b
}

/** Подпись на оси X: одна на месяц (1y, 6m), каждые 15 дней (3m), каждые 5 дней (1m), каждая точка (1d). */
function formatXAxisTick(labels, index, period) {
  const lab = labels[index]
  if (!lab) return ''

  if (period === '1y' || period === '6m') {
    if (!isNewMonth(labels, index)) return ''
    const d = parseLabelDate(lab)
    if (!d) return ''
    return d.toLocaleDateString('ru-RU', { month: 'long', year: 'numeric' })
  }

  if (period === '3m') {
    const diff = daysSinceStart(labels, index)
    if (diff % 15 !== 0) return ''
    const d = parseLabelDate(lab)
    if (!d) return ''
    return d.toLocaleDateString('ru-RU', { day: 'numeric', month: 'short' })
  }

  if (period === '1m') {
    const diff = daysSinceStart(labels, index)
    if (diff % 5 !== 0) return ''
    const d = parseLabelDate(lab)
    if (!d) return ''
    return d.toLocaleDateString('ru-RU', { day: 'numeric', month: 'short' })
  }

  // 1d
  const d = parseLabelDate(lab)
  if (!d) return ''
  return d.toLocaleDateString('ru-RU', { day: 'numeric', month: 'short' })
}

async function loadChartData() {
  const myId = ++chartLoadSeq
  const period = selectedChartPeriod.value
  let candleData = []
  chartDataMessage.value = ''

  try {
    const dbRows = await marketStore.fetchSecurityDailyPrices(props.asset.ticker, period)
    if (dbRows?.length) {
      candleData = dbRows.map((r) => ({
        datetime: r.date,
        date: r.date,
        close: r.close,
        open: r.open,
        high: r.high,
        low: r.low,
      }))
    }
  } catch (e) {
    chartDataMessage.value = 'Ошибка загрузки данных графика из базы.'
    candleData = []
  }

  if (myId !== chartLoadSeq) return

  if (!candleData.length) {
    const canvas = chartCanvas.value
    const inst = chartInstance.value || (canvas ? Chart.getChart(canvas) : null)
    if (inst) disposeChart(inst)
    chartInstance.value = null
    if (canvas) disposeChartOnCanvas(canvas)
    if (!chartDataMessage.value) {
      chartDataMessage.value = 'В базе нет данных для выбранного периода.'
    }
    return
  }

  await nextTick()
  await new Promise((resolve) => {
    requestAnimationFrame(() => requestAnimationFrame(resolve))
  })

  if (myId !== chartLoadSeq) return

  if (!chartCanvas.value?.isConnected) return

  await renderChart(candleData, period)
}

async function renderChart(candleData, period = selectedChartPeriod.value) {
  const canvas = chartCanvas.value
  if (!canvas?.isConnected) return

  if (chartInstance.value) {
    disposeChart(chartInstance.value)
    chartInstance.value = null
  }
  disposeChartOnCanvas(canvas)

  await nextTick()
  await new Promise((r) => requestAnimationFrame(r))

  if (!chartCanvas.value?.isConnected) return
  disposeChartOnCanvas(chartCanvas.value)

  const pairs = candleData
    .map((c) => {
      const raw = c.datetime ?? c.date
      const label = raw != null ? String(raw).split('T')[0] : ''
      const price = c.close ?? c.price
      return label && price != null && !Number.isNaN(Number(price))
        ? { label, price: Number(price) }
        : null
    })
    .filter(Boolean)

  pairs.sort((a, b) => a.label.localeCompare(b.label))
  const merged = []
  for (const p of pairs) {
    const last = merged[merged.length - 1]
    if (last && last.label === p.label) {
      merged[merged.length - 1] = p
    } else {
      merged.push(p)
    }
  }

  const labels = merged.map((p) => p.label)
  const prices = merged.map((p) => p.price)
  if (!labels.length) return

  const ctx = chartCanvas.value.getContext('2d')
  if (!ctx) return

  const wrap = chartCanvas.value.parentElement
  const gh = Math.max(200, wrap?.clientHeight || 280)
  const gradient = ctx.createLinearGradient(0, 0, 0, gh)
  gradient.addColorStop(0, 'rgba(79, 70, 229, 0.28)')
  gradient.addColorStop(1, 'rgba(79, 70, 229, 0)')

  const xTickFontSize = period === '1y' || period === '6m' ? 11 : 10

  try {
    chartInstance.value = new Chart(ctx, {
      type: 'line',
      data: {
        labels,
        datasets: [
          {
            label: 'Цена',
            data: prices,
            borderColor: '#4f46e5',
            backgroundColor: gradient,
            borderWidth: 2,
            fill: true,
            tension: 0.25,
            pointRadius: 0,
            pointHoverRadius: 5,
            pointHoverBackgroundColor: '#4f46e5',
            spanGaps: true,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        animation: false,
        transitions: {
          active: { animation: { duration: 0 } },
          resize: { animation: { duration: 0 } },
        },
        elements: {
          point: {
            radius: 0,
            hoverRadius: 5,
            hitRadius: 12,
            hoverBackgroundColor: '#4f46e5',
          },
        },
        interaction: {
          intersect: false,
          mode: 'index',
        },
        plugins: {
          legend: { display: false },
          tooltip: {
            backgroundColor: '#1a1a2e',
            titleColor: '#fff',
            bodyColor: '#fff',
            padding: 12,
            cornerRadius: 8,
            displayColors: false,
            callbacks: {
              title: (items) => {
                const i = items[0]?.dataIndex
                const lab = i != null ? labels[i] : null
                if (!lab) return ''
                const d = parseLabelDate(lab)
                return d
                  ? d.toLocaleDateString('ru-RU', {
                      weekday: 'short',
                      day: 'numeric',
                      month: 'long',
                      year: 'numeric',
                    })
                  : lab
              },
              label: (context) => `Цена: ${formatNumber(context.parsed.y)} ₽`,
            },
          },
        },
        scales: {
          x: {
            display: true,
            title: {
              display: true,
              text: 'Дата',
              color: '#6b7280',
              font: { size: 12 },
              padding: 8,
            },
            grid: { display: false },
            ticks: {
              autoSkip: false,
              maxRotation: period === '1y' || period === '6m' ? 0 : 35,
              minRotation: 0,
              padding: 4,
              color: '#9ca3af',
              font: { size: xTickFontSize },
              callback(tickValue, index) {
                let idx = index
                if (typeof tickValue === 'string' && labels[idx] !== tickValue) {
                  const j = labels.indexOf(tickValue)
                  if (j >= 0) idx = j
                }
                return formatXAxisTick(labels, idx, period)
              },
            },
          },
          y: {
            display: true,
            position: 'right',
            title: {
              display: true,
              text: 'Цена, ₽',
              color: '#6b7280',
              font: { size: 12 },
              padding: 8,
            },
            grid: { color: '#f3f4f6' },
            ticks: {
              color: '#9ca3af',
              font: { size: 11 },
              maxTicksLimit: 8,
              callback: (value) => formatNumber(value),
            },
          },
        },
      },
    })
  } catch (e) {
    console.error('Chart render error', e)
    chartInstance.value = null
    disposeChartOnCanvas(chartCanvas.value)
  }
}

function changeChartPeriod(period) {
  selectedChartPeriod.value = period
  loadChartData()
}

// Handle escape key
function handleKeydown(e) {
  if (e.key === 'Escape') {
    emit('close')
  }
}

onMounted(async () => {
  paymentsKind.value = primaryKind.value
  await loadAssetDetails()
  await loadChartData()
  await loadPayments()
  document.addEventListener('keydown', handleKeydown)
})

onBeforeUnmount(() => {
  chartLoadSeq += 1
  const canvas = chartCanvas.value
  const inst = chartInstance.value || (canvas ? Chart.getChart(canvas) : null)
  if (inst) disposeChart(inst)
  chartInstance.value = null
  if (canvas) disposeChartOnCanvas(canvas)
})

onUnmounted(() => {
  document.removeEventListener('keydown', handleKeydown)
})

watch(
  () => [props.asset.ticker, assetClassLower.value],
  () => {
    marketQuote.value = null
    paymentsKind.value = primaryKind.value
    paymentsPage.value = 0
    loadAssetDetails()
    loadChartData()
    loadPayments()
  }
)
</script>

<style scoped>
.modal-overlay {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: rgba(0, 0, 0, 0.5);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 1000;
  padding: 20px;
  animation: fadeIn 0.2s ease;
}

@keyframes fadeIn {
  from { opacity: 0; }
  to { opacity: 1; }
}

.modal-content {
  background: white;
  border-radius: 20px;
  width: 100%;
  max-width: 700px;
  max-height: 90vh;
  overflow-y: auto;
  position: relative;
  animation: slideUp 0.3s ease;
}

.payments-block {
  margin: 0 24px 20px;
  padding: 16px;
  border: 1px solid #e8e8f0;
  border-radius: 12px;
  background: #fafbfc;
}

.payments-header {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 12px;
}

.payments-header h3 {
  margin: 0;
  font-size: 14px;
  font-weight: 600;
  color: #6b7280;
  text-transform: uppercase;
  letter-spacing: 0.5px;
}

.payments-tabs {
  display: flex;
  gap: 8px;
}

.tab-btn {
  padding: 6px 12px;
  border: none;
  border-radius: 8px;
  font-size: 13px;
  font-weight: 500;
  cursor: pointer;
  background: #e5e7eb;
  color: #4b5563;
}

.tab-btn.active {
  background: #4f46e5;
  color: #fff;
}

.tab-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.payments-table-wrap {
  max-height: 220px;
  overflow: auto;
  border-radius: 8px;
  background: #fff;
  border: 1px solid #e8e8f0;
}

.payments-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 13px;
}

.payments-table th,
.payments-table td {
  padding: 8px 10px;
  text-align: left;
  border-bottom: 1px solid #f3f4f6;
}

.payments-table th {
  position: sticky;
  top: 0;
  background: #f9fafb;
  color: #6b7280;
  font-weight: 600;
}

.payments-table .num {
  text-align: right;
  white-space: nowrap;
}

.payments-muted {
  padding: 16px;
  color: #6b7280;
  font-size: 14px;
}

.payments-error {
  padding: 12px;
  color: #b91c1c;
  font-size: 13px;
}

.payments-pager {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-top: 12px;
  gap: 12px;
}

.pager-btn {
  padding: 8px 14px;
  border: none;
  border-radius: 8px;
  background: #e5e7eb;
  font-size: 13px;
  font-weight: 500;
  cursor: pointer;
  color: #374151;
}

.pager-btn:hover:not(:disabled) {
  background: #d1d5db;
}

.pager-btn:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.pager-info {
  font-size: 13px;
  color: #6b7280;
}

@keyframes slideUp {
  from { 
    opacity: 0;
    transform: translateY(20px);
  }
  to { 
    opacity: 1;
    transform: translateY(0);
  }
}

.close-btn {
  position: absolute;
  top: 16px;
  right: 16px;
  width: 36px;
  height: 36px;
  border: none;
  background: #f3f4f6;
  border-radius: 50%;
  font-size: 24px;
  color: #6b7280;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  transition: all 0.2s;
  z-index: 10;
}

.close-btn:hover {
  background: #e5e7eb;
  color: #1a1a2e;
}

.modal-header {
  padding: 24px 24px 0;
}

.asset-title h2 {
  font-size: 28px;
  font-weight: 700;
  color: #1a1a2e;
}

.asset-full-name {
  font-size: 14px;
  color: #6b7280;
}

.asset-price {
  margin-top: 12px;
}

.price-row {
  display: flex;
  align-items: baseline;
  gap: 12px;
}

.price {
  font-size: 32px;
  font-weight: 700;
  color: #1a1a2e;
}

.price-change {
  font-size: 16px;
  font-weight: 600;
}

.price-change.positive {
  color: #16a34a;
}

.price-change.negative {
  color: #dc2626;
}

.chart-container {
  padding: 24px;
  position: relative;
}

.chart-area {
  position: relative;
  width: 100%;
  height: 280px;
}

.chart-area canvas {
  max-height: 280px;
}

.chart-data-message {
  position: absolute;
  inset: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #6b7280;
  font-size: 14px;
  background: rgba(255, 255, 255, 0.82);
}

.chart-filters {
  display: flex;
  gap: 8px;
  margin-top: 16px;
  justify-content: center;
}

.filter-btn {
  padding: 6px 14px;
  border: none;
  background: #f3f4f6;
  border-radius: 6px;
  font-size: 13px;
  font-weight: 500;
  color: #6b7280;
  cursor: pointer;
  transition: all 0.2s;
}

.filter-btn.active {
  background: #4f46e5;
  color: white;
}

.filter-btn:not(.active):hover {
  background: #e5e7eb;
}

.modal-sections {
  padding: 0 24px 24px;
}

.info-section {
  margin-bottom: 24px;
}

.info-section h3 {
  font-size: 14px;
  font-weight: 600;
  color: #6b7280;
  margin-bottom: 8px;
  text-transform: uppercase;
  letter-spacing: 0.5px;
}

.section-hint {
  font-size: 12px;
  color: #9ca3af;
  margin: -4px 0 10px;
  line-height: 1.4;
}

.description {
  font-size: 14px;
  line-height: 1.6;
  color: #4b5563;
}

.company-about {
  white-space: pre-wrap;
}

.details-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 16px;
}

.detail-item {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.detail-label {
  font-size: 12px;
  color: #9ca3af;
}

.detail-value {
  font-size: 16px;
  font-weight: 600;
  color: #1a1a2e;
}

.detail-value.positive {
  color: #16a34a;
}

.detail-value.negative {
  color: #dc2626;
}
</style>