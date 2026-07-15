<template>
  <div class="analytics-page">
    <AppHeader active-nav="analytics">
      <template #extra>
        <HeaderPortfolioSelect 
          v-model="selectedPortfolioId" 
          show-all-option
          @change="handlePortfolioChange" 
        />
      </template>
    </AppHeader>

    <main class="main-content">
      <!-- Tabs -->
      <AnalyticsTabs v-model="activeTab" />

      <!-- Overview -->
      <OverviewSection
        v-if="activeTab === 'overview'"
        :data="overview"
        :history="overviewHistory"
        :income="income"
      />

      <!-- Risk -->
      <RiskSection
        v-if="activeTab === 'risk'"
        :data="riskAnalysis"
        :comparison="riskComparison"
        :portfolios="portfolioStore.portfolios"
        :selected-portfolio-id="selectedPortfolioId"
        @compare-change="handleRiskCompareChange"
      />

      <!-- Diversification -->
      <DiversificationSection
        v-if="activeTab === 'diversification'"
        :data="diversification"
        @open-chart="openChartByTicker"
      />

      <!-- Income -->
      <IncomeSection v-if="activeTab === 'income'" :data="income" />

      <section class="analysis-lab">
        <div class="analysis-controls">
          <div class="control-group">
            <label>Класс актива</label>
            <select v-model="assetClassFilter">
              <option value="all">Все</option>
              <option value="stock">Акции</option>
              <option value="bond">Облигации</option>
              <option value="etf">ETF</option>
              <option value="fund">Фонды</option>
              <option value="futures">Фьючерсы</option>
              <option value="options">Опционы</option>
              <option value="currency">Валюта</option>
            </select>
          </div>
          <div class="control-group">
            <label>Результат</label>
            <select v-model="resultFilter">
              <option value="all">Любой</option>
              <option value="profit">Только прибыльные</option>
              <option value="loss">Только убыточные</option>
            </select>
          </div>
          <div class="control-group control-group--wide">
            <label>Поиск тикера / названия</label>
            <input
              v-model.trim="assetSearch"
              type="text"
              placeholder="Например, SBER или Лукойл"
            />
          </div>
        </div>
        <div class="analysis-metrics">
          <div class="metric-card">
            <span class="metric-label">Отобрано активов</span>
            <span class="metric-value">{{ filteredPerformanceData.length }}</span>
          </div>
          <div class="metric-card">
            <span class="metric-label">Текущая стоимость</span>
            <span class="metric-value">{{ formatNumber(filteredPortfolioValue) }} ₽</span>
          </div>
          <div class="metric-card">
            <span class="metric-label">Итог P/L</span>
            <span class="metric-value" :class="filteredProfitLoss >= 0 ? 'positive' : 'negative'">
              {{ filteredProfitLoss >= 0 ? '+' : '' }}{{ formatNumber(filteredProfitLoss) }} ₽
            </span>
          </div>
          <div class="metric-card">
            <span class="metric-label">Средневзв. доходность</span>
            <span class="metric-value" :class="weightedReturn >= 0 ? 'positive' : 'negative'">
              {{ weightedReturn >= 0 ? '+' : '' }}{{ weightedReturn.toFixed(2) }}%
            </span>
          </div>
          <div class="metric-card">
            <span class="metric-label">Топ‑концентрация (3)</span>
            <span class="metric-value">{{ top3Concentration.toFixed(1) }}%</span>
          </div>
          <div class="metric-card">
            <span class="metric-label">Средняя волатильность*</span>
            <span class="metric-value">{{ avgAssetVolatility.toFixed(2) }}%</span>
          </div>
        </div>
      </section>

      <!-- Performance -->
      <PerformanceSection 
        v-if="activeTab === 'performance'" 
        :key="activeTab"
        :assets="filteredPerformanceData"
        @asset-click="handleAssetClick"
      />

      <!-- Dividends -->
      <DividendsSection 
        v-if="activeTab === 'dividends'" 
        :data="dividendData"
        :selected-year="dividendYear"
        @year-change="dividendYear = $event; loadDividends()"
      />

      <!-- Coupons -->
      <CouponsSection 
        v-if="activeTab === 'coupons'" 
        :data="couponData"
        :selected-year="couponYear"
        @year-change="couponYear = $event; loadCoupons()"
      />

      <!-- Chart -->
      <ChartSection 
        v-if="activeTab === 'chart'" 
        :key="activeTab + '-chart'"
        :assets="filteredPerformanceData"
        :history="assetHistory"
        :selected-ticker="selectedAssetTicker"
        :selected-period="chartPeriod"
        @ticker-change="selectedAssetTicker = $event; loadAssetHistory()"
        @period-change="chartPeriod = $event; loadAssetHistory()"
      />
    </main>
  </div>
</template>

<script setup>
import { ref, onMounted, watch, computed } from 'vue'
import { usePortfolioStore } from '../stores/portfolio'
import AppHeader from '../components/AppHeader.vue'
import HeaderPortfolioSelect from '../components/HeaderPortfolioSelect.vue'

// Analytics Components
import AnalyticsTabs from '../components/analytics/AnalyticsTabs.vue'
import OverviewSection from '../components/analytics/OverviewSection.vue'
import RiskSection from '../components/analytics/RiskSection.vue'
import DiversificationSection from '../components/analytics/DiversificationSection.vue'
import IncomeSection from '../components/analytics/IncomeSection.vue'
import PerformanceSection from '../components/analytics/PerformanceSection.vue'
import DividendsSection from '../components/analytics/DividendsSection.vue'
import CouponsSection from '../components/analytics/CouponsSection.vue'
import ChartSection from '../components/analytics/ChartSection.vue'

import api from '../services/api'

const portfolioStore = usePortfolioStore()

const activeTab = ref('overview')
const selectedPortfolioId = ref(null)
const selectedAssetTicker = ref('')
const chartPeriod = ref('1M')
const dividendYear = ref(2026)
const couponYear = ref(2026)

const performanceData = ref([])
const dividendData = ref({ dividends: [], total_dividends: 0, count: 0 })
const couponData = ref({ coupons: [], total_coupons: 0, count: 0 })
const assetHistory = ref({})

const overview = ref({})
const overviewHistory = ref({ history: [], metrics: {} })
const riskAnalysis = ref({})
const riskComparison = ref({ items: [], selected_portfolio_ids: [], available_portfolios: [] })
const diversification = ref({})
const income = ref({})
const assetClassFilter = ref('all')
const resultFilter = ref('all')
const assetSearch = ref('')

const filteredPerformanceData = computed(() => {
  const q = assetSearch.value.toLowerCase()
  return (performanceData.value || []).filter((a) => {
    if (assetClassFilter.value !== 'all' && (a.asset_class || '').toLowerCase() !== assetClassFilter.value) {
      return false
    }
    if (resultFilter.value === 'profit' && !(Number(a.profit_loss) > 0)) return false
    if (resultFilter.value === 'loss' && !(Number(a.profit_loss) < 0)) return false
    if (q) {
      const target = `${a.ticker || ''} ${a.name || ''}`.toLowerCase()
      if (!target.includes(q)) return false
    }
    return true
  })
})

const filteredPortfolioValue = computed(() =>
  filteredPerformanceData.value.reduce((s, a) => s + Number(a.current_value || 0), 0)
)

const filteredProfitLoss = computed(() =>
  filteredPerformanceData.value.reduce((s, a) => s + Number(a.profit_loss || 0), 0)
)

const weightedReturn = computed(() => {
  const totalCost = filteredPerformanceData.value.reduce((s, a) => s + Number(a.cost || 0), 0)
  if (!totalCost) return 0
  return (filteredProfitLoss.value / totalCost) * 100
})

const top3Concentration = computed(() => {
  const total = filteredPortfolioValue.value
  if (!total) return 0
  const top = [...filteredPerformanceData.value]
    .map((a) => Number(a.current_value || 0))
    .sort((a, b) => b - a)
    .slice(0, 3)
    .reduce((s, v) => s + v, 0)
  return (top / total) * 100
})

const avgAssetVolatility = computed(() => {
  const rows = filteredPerformanceData.value
  if (!rows.length) return 0
  // Проксируем волатильность через модуль дневного % изменения (как быстрый индикатор).
  const vals = rows.map((a) => Math.abs(Number(a.price_change_percent || 0)))
  return vals.reduce((s, v) => s + v, 0) / vals.length
})

function handlePortfolioChange() {
  loadAllData()
}

function loadAllData() {
  loadOverview()
  loadRiskAnalysis()
  loadRiskComparison()
  loadDiversification()
  loadIncome()
  loadPerformance()
  loadDividends()
  loadCoupons()
}

async function loadOverview() {
  try {
    const params = selectedPortfolioId.value ? { portfolio_id: selectedPortfolioId.value } : {}
    const res = await api.get('/analytics/overview', { params })
    overview.value = res.data
    const h = await api.get('/analytics/history', { params: { ...params, period: '1M' } })
    overviewHistory.value = h.data || { history: [], metrics: {} }
  } catch (err) {
    console.error('Error loading overview:', err)
  }
}

async function loadRiskAnalysis() {
  try {
    const params = selectedPortfolioId.value ? { portfolio_id: selectedPortfolioId.value } : {}
    const res = await api.get('/analytics/risk-analysis', { params })
    riskAnalysis.value = res.data
  } catch (err) {
    console.error('Error loading risk analysis:', err)
  }
}

async function loadRiskComparison(portfolioIds = []) {
  try {
    const params = {}
    if (portfolioIds.length) params.portfolio_ids = portfolioIds
    const res = await api.get('/analytics/risk-comparison', { params })
    riskComparison.value = res.data || { items: [], selected_portfolio_ids: [], available_portfolios: [] }
  } catch (err) {
    console.error('Error loading risk comparison:', err)
    riskComparison.value = { items: [], selected_portfolio_ids: [], available_portfolios: [] }
  }
}

function handleRiskCompareChange(ids) {
  loadRiskComparison(ids || [])
}

async function loadDiversification() {
  try {
    const params = selectedPortfolioId.value ? { portfolio_id: selectedPortfolioId.value } : {}
    const res = await api.get('/analytics/diversification', { params })
    diversification.value = res.data
  } catch (err) {
    console.error('Error loading diversification:', err)
  }
}

async function loadIncome() {
  try {
    const params = selectedPortfolioId.value ? { portfolio_id: selectedPortfolioId.value } : {}
    const res = await api.get('/analytics/income', { params })
    income.value = res.data
  } catch (err) {
    console.error('Error loading income:', err)
  }
}

async function loadPerformance() {
  try {
    const params = selectedPortfolioId.value ? { portfolio_id: selectedPortfolioId.value } : {}
    const res = await api.get('/analytics/performance', { params })
    performanceData.value = res.data.assets || []
  } catch (err) {
    console.error('Error loading performance:', err)
    performanceData.value = []
  }
}

async function loadDividends() {
  try {
    const params = { year: dividendYear.value }
    if (selectedPortfolioId.value) params.portfolio_id = selectedPortfolioId.value
    const res = await api.get('/analytics/dividends', { params })
    dividendData.value = res.data
  } catch (err) {
    console.error('Error loading dividends:', err)
  }
}

async function loadCoupons() {
  try {
    const params = { year: couponYear.value }
    if (selectedPortfolioId.value) params.portfolio_id = selectedPortfolioId.value
    const res = await api.get('/analytics/coupons', { params })
    couponData.value = res.data
  } catch (err) {
    console.error('Error loading coupons:', err)
  }
}

async function loadAssetHistory() {
  if (!selectedAssetTicker.value) {
    assetHistory.value = {}
    return
  }
  try {
    const res = await api.get(`/analytics/asset/${selectedAssetTicker.value}/history`, {
      params: { period: chartPeriod.value }
    })
    assetHistory.value = res.data
  } catch (err) {
    console.error('Error loading asset history:', err)
    assetHistory.value = {}
  }
}

function handleAssetClick(asset) {
  selectedAssetTicker.value = asset.ticker
  activeTab.value = 'chart'
  loadAssetHistory()
}

function openChartByTicker(ticker) {
  if (!ticker) return
  selectedAssetTicker.value = ticker
  activeTab.value = 'chart'
  loadAssetHistory()
}

function formatNumber(num) {
  if (num === null || num === undefined) return '0'
  return new Intl.NumberFormat('ru-RU', {
    minimumFractionDigits: 0,
    maximumFractionDigits: 2,
  }).format(num)
}

// Загрузка данных при переключении табов
watch(activeTab, (newTab) => {
  switch (newTab) {
    case 'overview':
      loadOverview()
      break
    case 'risk':
      loadRiskAnalysis()
      loadRiskComparison()
      break
    case 'diversification':
      loadDiversification()
      break
    case 'income':
      loadIncome()
      break
    case 'performance':
      loadPerformance()
      break
    case 'dividends':
      loadDividends()
      break
    case 'coupons':
      loadCoupons()
      break
    case 'chart':
      if (performanceData.value.length > 0 && !selectedAssetTicker.value) {
        // Выбираем первый актив по умолчанию
      } else if (selectedAssetTicker.value) {
        loadAssetHistory()
      }
      break
  }
})

onMounted(async () => {
  await portfolioStore.fetchPortfolios()
  if (!selectedPortfolioId.value && portfolioStore.portfolios.length > 0) {
    selectedPortfolioId.value = portfolioStore.portfolios[0].id
  }
  loadOverview()
  loadPerformance()
})

// Следим за изменением портфеля
watch(selectedPortfolioId, () => {
  loadAllData()
})
</script>

<style scoped>
.analytics-page {
  min-height: 100vh;
  background: #f5f7fa;
}

.main-content {
  padding: 24px 32px;
  max-width: 1400px;
  margin: 0 auto;
}

.analysis-lab {
  background: white;
  border-radius: 14px;
  padding: 16px;
  margin-bottom: 20px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.04);
}

.analysis-controls {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 10px;
  margin-bottom: 12px;
}

.control-group {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.control-group--wide {
  grid-column: span 1;
}

.control-group label {
  font-size: 12px;
  color: #6b7280;
}

.control-group select,
.control-group input {
  border: 1px solid #d1d5db;
  border-radius: 8px;
  padding: 8px 10px;
  font-size: 14px;
}

.analysis-metrics {
  display: grid;
  grid-template-columns: repeat(6, minmax(0, 1fr));
  gap: 10px;
}

.metric-card {
  background: #f9fafb;
  border-radius: 10px;
  padding: 10px;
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
  color: #111827;
}

.positive {
  color: #16a34a;
}

.negative {
  color: #dc2626;
}
</style>
