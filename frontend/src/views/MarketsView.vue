<template>
  <div class="markets-page">
    <!-- Header -->
    <AppHeader active-nav="markets">
      <template #extra>
        <HeaderSearch @select="handleSearchSelect" />
      </template>
    </AppHeader>

    <!-- Main Content -->
    <main class="main-content">
      <!-- Asset Class Tabs -->
      <AssetClassTabs 
        v-model="selectedClass" 
        @update:modelValue="handleClassChange"
      />

      <!-- Assets Grid -->
      <AssetsGrid 
        :assets="filteredAssets"
        :loading="loading"
        :loading-more="loadingMore"
        :error="error"
        :has-more="hasMore"
        :is-bond="selectedClass === 'bond'"
        :portfolio-tickers="portfolioTickers"
        @load-more="loadMore"
        @asset-click="openAssetModal"
      />
    </main>

    <!-- Asset Modal -->
    <AssetModal 
      v-if="showAssetModal" 
      :asset="selectedAsset"
      @close="closeAssetModal"
    />
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { usePortfolioStore } from '../stores/portfolio'
import AssetModal from '../components/AssetModal.vue'
import AppHeader from '../components/AppHeader.vue'
import HeaderSearch from '../components/HeaderSearch.vue'

// Components
import AssetClassTabs from '../components/markets/AssetClassTabs.vue'
import AssetsGrid from '../components/markets/AssetsGrid.vue'

import api from '../services/api'

const portfolioStore = usePortfolioStore()

const searchQuery = ref('')
const showAssetModal = ref(false)
const selectedAsset = ref(null)
const selectedClass = ref('stock')
const assets = ref([])
const loading = ref(false)
const loadingMore = ref(false)
const error = ref('')

// Pagination
const pageSize = 48
const currentOffset = ref(0)
const hasMore = ref(true)
/** Смещения для объединённой вкладки ETF (etf + fund из API) */
const etfFundOffsets = ref({ etf: 0, fund: 0 })

// Get user's portfolio tickers
const portfolioTickers = computed(() => {
  const tickers = new Set()
  Object.values(portfolioStore.assetsByClass).forEach(classData => {
    classData.assets?.forEach(asset => {
      tickers.add(asset.ticker)
    })
  })
  return tickers
})

// Фильтрация - показываем все найденные при поиске
const filteredAssets = computed(() => {
  if (searchQuery.value && searchQuery.value.length > 0) {
    return assets.value
  }
  return assets.value.filter(asset => {
    const assetClass = (asset.asset_class || getAssetClass(asset.ticker) || '').toLowerCase()
    if (selectedClass.value === 'etf') {
      return assetClass === 'etf' || assetClass === 'fund'
    }
    return assetClass === selectedClass.value ||
           (selectedClass.value === 'stock' && !asset.asset_class)
  })
})

function getAssetClass(ticker) {
  if (ticker.startsWith('RU000') && ticker.length >= 12) {
    return 'bond'
  }
  return 'stock'
}

// Handle class change
function handleClassChange(assetClass) {
  selectedClass.value = assetClass
  currentOffset.value = 0
  etfFundOffsets.value = { etf: 0, fund: 0 }
  hasMore.value = true
  assets.value = []
  fetchAssetsByClass(assetClass, true)
}

function mergeSecuritiesByTicker(existing, additions) {
  const map = new Map()
  for (const a of existing) {
    if (a?.ticker) map.set(a.ticker, a)
  }
  for (const a of additions) {
    if (a?.ticker) map.set(a.ticker, a)
  }
  return [...map.values()]
}

/** Вкладка ETF: подгружаем биржевые ETF и ПИФ/фонды одним списком */
async function fetchEtfAndFundsCombined(isInitial = false) {
  if (isInitial) {
    loading.value = true
    error.value = ''
    etfFundOffsets.value = { etf: 0, fund: 0 }
  } else {
    loadingMore.value = true
  }

  const half = Math.max(12, Math.floor(pageSize / 2))

  try {
    const [etfRes, fundRes] = await Promise.all([
      api.get('/market/by-class/etf', {
        params: { limit: half, offset: etfFundOffsets.value.etf },
      }),
      api.get('/market/by-class/fund', {
        params: { limit: half, offset: etfFundOffsets.value.fund },
      }),
    ])

    const etfSec = etfRes.data.securities || []
    const fundSec = fundRes.data.securities || []
    const etfHas = etfRes.data.has_more
    const fundHas = fundRes.data.has_more

    etfFundOffsets.value = {
      etf: etfFundOffsets.value.etf + etfSec.length,
      fund: etfFundOffsets.value.fund + fundSec.length,
    }

    hasMore.value = Boolean(etfHas || fundHas)

    const batch = mergeSecuritiesByTicker([], [...etfSec, ...fundSec])

    if (isInitial) {
      assets.value = batch
    } else {
      assets.value = mergeSecuritiesByTicker(assets.value, batch)
    }

    currentOffset.value = assets.value.length

    if (etfSec.length === 0 && fundSec.length === 0) {
      hasMore.value = false
    }
  } catch (err) {
    console.error('Error fetching ETF+fund:', err)
    error.value = 'Не удалось загрузить данные'
    if (isInitial) {
      assets.value = getMockAssets('etf')
    }
  } finally {
    loading.value = false
    loadingMore.value = false
  }
}

// Загрузка активов по классу
async function fetchAssetsByClass(assetClass, isInitial = false) {
  if (assetClass === 'etf') {
    await fetchEtfAndFundsCombined(isInitial)
    return
  }

  if (isInitial) {
    loading.value = true
    error.value = ''
  } else {
    loadingMore.value = true
  }
  
  try {
    const response = await api.get(`/market/by-class/${assetClass}`, {
      params: { 
        limit: pageSize,
        offset: currentOffset.value
      }
    })
    
    const newSecurities = response.data.securities || []
    hasMore.value = response.data.has_more || false
    
    if (isInitial) {
      assets.value = newSecurities
    } else {
      assets.value = [...assets.value, ...newSecurities]
    }
    
    currentOffset.value += newSecurities.length
    
    if (newSecurities.length === 0) {
      hasMore.value = false
    }
    
  } catch (err) {
    console.error('Error fetching assets by class:', err)
    error.value = 'Не удалось загрузить данные'
    if (isInitial) {
      assets.value = getMockAssets(assetClass)
    }
  } finally {
    loading.value = false
    loadingMore.value = false
  }
}

// Загрузка следующей страницы при скролле
async function loadMore() {
  if (loadingMore.value || !hasMore.value) return
  await fetchAssetsByClass(selectedClass.value, false)
}

// Fetch assets
async function fetchAssets() {
  loading.value = true
  error.value = ''
  
  try {
    const response = await api.get('/market/by-class/stock', {
      params: { limit: pageSize, offset: 0 }
    })
    
    let securities = response.data.securities || []
    
    if (securities.length === 0) {
      assets.value = getMockAssets(selectedClass.value)
      loading.value = false
      return
    }
    
    const portfolioTickers = portfolioStore.allAssets?.map(a => a.ticker) || []
    assets.value = securities.map(asset => {
      if (portfolioTickers.includes(asset.ticker)) {
        const portfolioAsset = portfolioStore.allAssets?.find(a => a.ticker === asset.ticker)
        if (portfolioAsset) {
          return {
            ...asset,
            quantity: portfolioAsset.quantity,
            average_price: portfolioAsset.average_price,
            inPortfolio: true,
          }
        }
      }
      return { ...asset, inPortfolio: false }
    })
    
    currentOffset.value = securities.length
    hasMore.value = response.data.has_more || false
    
  } catch (err) {
    console.error('Error fetching assets:', err)
    error.value = 'Не удалось загрузить данные. Показаны тестовые данные.'
    assets.value = getMockAssets(selectedClass.value)
  } finally {
    loading.value = false
  }
}

function getMockAssets(assetClass) {
  const mockData = {
    stock: [
      { ticker: 'SBER', name: 'Сбербанк', last_price: 325.50, change: 1.2 },
      { ticker: 'GAZP', name: 'Газпром', last_price: 158.20, change: -0.5 },
      { ticker: 'LKOH', name: 'Лукойл', last_price: 8950.00, change: 0.8 },
      { ticker: 'YNDX', name: 'Яндекс', last_price: 4200.00, change: 2.1 },
    ],
    bond: [
      { ticker: 'RU000A0JXVC1', name: 'ОФЗ 26207', last_price: 98.5, change: 0.05 },
    ],
    etf: [
      { ticker: 'SBERP', name: 'Сбербанк Индекс Мосбиржи', last_price: 3200.00, change: 0.9, asset_class: 'etf' },
      { ticker: 'TMOS', name: 'Тинькофф Вечный портфель', last_price: 15.2, change: 0.1, asset_class: 'fund' },
    ],
    futures: [],
    options: [],
    currency: [
      { ticker: 'USD/RUB', name: 'Доллар/Рубль', last_price: 92.50, change: 0.3 },
    ],
  }
  return mockData[assetClass] || []
}

function openAssetModal(asset) {
  const cls = (asset.asset_class || selectedClass.value || 'stock').toLowerCase()
  selectedAsset.value = {
    ...asset,
    asset_class: cls,
    quantity: 0,
    average_price: asset.last_price,
    current_price: asset.last_price,
    current_value: 0,
    profit_loss: 0,
    profit_loss_percent: 0,
  }
  showAssetModal.value = true
}

function closeAssetModal() {
  showAssetModal.value = false
  selectedAsset.value = null
}

function handleSearchSelect(asset) {
  const cls = (asset.asset_class || selectedClass.value || 'stock').toLowerCase()
  openAssetModal({
    ...asset,
    asset_class: cls,
    quantity: 0,
    average_price: asset.last_price,
    current_price: asset.last_price,
    current_value: 0,
    profit_loss: 0,
    profit_loss_percent: 0,
  })
}

onMounted(async () => {
  await portfolioStore.fetchAllData()
  await fetchAssets()
})
</script>

<style scoped>
.markets-page {
  min-height: 100vh;
  background: #f5f7fa;
}

.main-content {
  padding: 24px 32px;
  max-width: 1400px;
  margin: 0 auto;
}
</style>
