import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import api from '../services/api'

export const usePortfolioStore = defineStore('portfolio', () => {
  const portfolios = ref([])
  const currentPortfolio = ref(null)
  const assets = ref([])
  const assetsByClass = ref({})
  const summary = ref({
    total_value: 0,
    total_cost: 0,
    profit_loss: 0,
    profit_loss_percent: 0,
    change_1d: 0,
    change_1m: 0,
    change_1y: 0,
    change_all: 0,
    change_1d_value: 0,
    change_1m_value: 0,
    change_1y_value: 0,
    assets_value: 0,
    free_funds: { RUB: 0, USD: 0, EUR: 0, total_rub: 0 },
    requested_period: 'all',
    period_change_value: 0,
    period_change_percent: 0,
  })
  const selectedPeriod = ref('all') // all, year, day
  const selectedPortfolioId = ref(null)
  const loading = ref(false)
  const freeFundsEntries = ref([])
  
  // Free funds (now stored in portfolio)
  const freeFunds = computed(() => {
    const byCurrency = summary.value?.free_funds_by_currency || {}
    const pairs = Object.entries(byCurrency)
      .map(([currency, amount]) => ({ currency, amount: Number(amount) || 0 }))
      .filter(item => item.amount !== 0)
      .sort((a, b) => a.currency.localeCompare(b.currency))
    if (pairs.length) return pairs

    const portfolio = portfolios.value.find(p => p.id === selectedPortfolioId.value)
    if (!portfolio) return []
    return [
      { currency: 'RUB', amount: portfolio.free_funds_rub || 0 },
      { currency: 'USD', amount: portfolio.free_funds_usd || 0 },
      { currency: 'EUR', amount: portfolio.free_funds_eur || 0 },
    ].filter(item => item.amount !== 0)
  })
  
  const selectedCurrency = ref('RUB') // Display currency

  async function fetchPortfolios() {
    const response = await api.get('/portfolio')
    portfolios.value = response.data
    
    // Select default portfolio
    const defaultPortfolio = portfolios.value.find(p => p.is_default)
    if (defaultPortfolio && !selectedPortfolioId.value) {
      selectedPortfolioId.value = defaultPortfolio.id
    }
  }

  async function fetchPortfolioSummary(portfolioId = null, period = null) {
    loading.value = true
    try {
      const periodParam = period || selectedPeriod.value
      const response = await api.get('/portfolio/summary', {
        params: { 
          portfolio_id: portfolioId,
          period: periodParam
        }
      })
      const rp = response.data?.requested_period
      if (
        rp !== undefined &&
        rp !== null &&
        rp !== selectedPeriod.value
      ) {
        return
      }
      summary.value = response.data
    } finally {
      loading.value = false
    }
  }

  async function fetchAssetsByClass(portfolioId = null, period = null) {
    loading.value = true
    try {
      const periodParam = period || selectedPeriod.value
      const response = await api.get('/portfolio/by-class', {
        params: { 
          portfolio_id: portfolioId,
          period: periodParam
        }
      })
      assetsByClass.value = response.data
    } finally {
      loading.value = false
    }
  }

  // Обновить цены активов из MOEX
  async function refreshPricesFromMOEX() {
    loading.value = true
    try {
      // Получаем все тикеры из портфеля
      const tickers = new Set()
      Object.values(assetsByClass.value).forEach(classData => {
        classData.assets?.forEach(asset => {
          tickers.add(asset.ticker)
        })
      })
      
      // Обновляем цены для каждого тикера
      for (const ticker of tickers) {
        try {
          const priceRes = await api.get(`/market/securities/${ticker}`, {
            timeout: 5000
          })
          
          // Обновляем данные в assetsByClass (все строки с этим тикером)
          for (const classData of Object.values(assetsByClass.value)) {
            if (!classData.assets?.length) continue
            classData.assets.forEach((a, idx) => {
              if (a.ticker !== ticker) return
              const raw = priceRes.data.last_price
              const newPrice = Number(raw)
              if (!Number.isFinite(newPrice) || newPrice === 0) return
              const oldPrice = a.current_price || a.average_price
              const quantity = a.quantity
              const row = classData.assets[idx]
              row.current_price = newPrice
              row.current_value = newPrice * quantity
              row.profit_loss = (newPrice - oldPrice) * quantity
              row.profit_loss_percent = oldPrice > 0 ? ((newPrice - oldPrice) / oldPrice) * 100 : 0
              row.last_updated = new Date().toISOString()
            })
          }
        } catch (err) {
          console.warn(`Failed to refresh price for ${ticker}:`, err.message)
        }
        
        // Небольшая пауза между запросами
        await new Promise(resolve => setTimeout(resolve, 100))
      }
      
      // Пересчитываем summary после обновления цен
      await fetchPortfolioSummary(selectedPortfolioId.value)
      
    } catch (err) {
      console.error('Error refreshing prices:', err)
    } finally {
      loading.value = false
    }
  }

  async function fetchAllData() {
    await fetchPortfolios()
    if (selectedPortfolioId.value) {
      await fetchPortfolioSummary(selectedPortfolioId.value, selectedPeriod.value)
      await fetchAssetsByClass(selectedPortfolioId.value, selectedPeriod.value)
      await fetchFreeFundsEntries(selectedPortfolioId.value)
    }
  }

  function setSelectedPeriod(period) {
    selectedPeriod.value = period
    // Reload data with new period
    if (selectedPortfolioId.value) {
      fetchPortfolioSummary(selectedPortfolioId.value, period)
      fetchAssetsByClass(selectedPortfolioId.value, period)
    }
  }

  function setSelectedPortfolio(portfolioId) {
    selectedPortfolioId.value = portfolioId
    fetchAllData()
  }

  function setSelectedCurrency(currency) {
    selectedCurrency.value = currency
  }

  // Calculate total value in selected currency
  const totalValueInSelectedCurrency = computed(() => {
    // In real app would convert currencies
    return summary.value.total_value
  })

  // Get currencies available in free funds
  const availableCurrencies = computed(() => {
    return freeFunds.value.map(f => f.currency)
  })

  // Get total free funds in selected currency
  const totalFreeFunds = computed(() => {
    if (selectedCurrency.value === 'RUB') return Number(summary.value?.free_funds?.total_rub || 0)
    return freeFunds.value.find(f => f.currency === selectedCurrency.value)?.amount || 0
  })

  // Объединяем все активы из всех классов
  const allAssets = computed(() => {
    const result = []
    Object.values(assetsByClass.value).forEach(classData => {
      if (classData.assets) {
        result.push(...classData.assets)
      }
    })
    return result
  })

  async function createPortfolio(portfolioData) {
    const response = await api.post('/portfolio', portfolioData)
    portfolios.value.push(response.data)
    
    // Если новый портфель по умолчанию, обновим остальные
    if (portfolioData.is_default) {
      portfolios.value.forEach(p => {
        if (p.id !== response.data.id) {
          p.is_default = false
        }
      })
    }
    
    // Выбрать созданный портфель
    selectedPortfolioId.value = response.data.id
    await fetchAllData()
    
    return response.data
  }

async function deletePortfolio(portfolioId) {
    await api.delete(`/portfolio/${portfolioId}`)
    
    // Удаляем из списка
    const index = portfolios.value.findIndex(p => p.id === portfolioId)
    if (index !== -1) {
      portfolios.value.splice(index, 1)
    }
    
    // Если удалили выбранный портфель, выбираем первый доступный
    if (selectedPortfolioId.value === portfolioId) {
      if (portfolios.value.length > 0) {
        selectedPortfolioId.value = portfolios.value[0].id
      } else {
        selectedPortfolioId.value = null
      }
      await fetchAllData()
    }
  }

  /** Удаляет все записи портфеля, объединённые в одну плашку (source_ids). */
  async function deleteAsset(assetOrId) {
    const ids =
      typeof assetOrId === 'object' && assetOrId !== null
        ? assetOrId.source_ids ?? [assetOrId.id]
        : [assetOrId]
    for (const id of ids) {
      await api.delete(`/portfolio/assets/${id}`)
    }
  }

  async function updateFreeFunds(portfolioId, freeFundsData) {
    const response = await api.patch(`/portfolio/${portfolioId}/free-funds`, freeFundsData)
    
    // Обновить локальные данные
    const index = portfolios.value.findIndex(p => p.id === portfolioId)
    if (index !== -1) {
      portfolios.value[index] = { ...portfolios.value[index], ...response.data }
    }
    
    return response.data
  }

  async function fetchFreeFundsEntries(portfolioId) {
    const response = await api.get(`/portfolio/${portfolioId}/free-funds`)
    freeFundsEntries.value = response.data || []
    return freeFundsEntries.value
  }

  async function addFreeFundsEntry(portfolioId, payload) {
    const response = await api.post(`/portfolio/${portfolioId}/free-funds/entries`, payload)
    await fetchPortfolioSummary(portfolioId, selectedPeriod.value)
    await fetchFreeFundsEntries(portfolioId)
    return response.data
  }

return {
    portfolios,
    currentPortfolio,
    assets,
    assetsByClass,
    allAssets,
    summary,
    selectedPeriod,
    selectedPortfolioId,
    selectedCurrency,
    loading,
    freeFunds,
    freeFundsEntries,
    fetchPortfolios,
    fetchPortfolioSummary,
    fetchAssetsByClass,
    fetchAllData,
    refreshPricesFromMOEX,
    setSelectedPeriod,
    setSelectedPortfolio,
    setSelectedCurrency,
    totalValueInSelectedCurrency,
    availableCurrencies,
    totalFreeFunds,
    createPortfolio,
    deletePortfolio,
    deleteAsset,
    updateFreeFunds,
    fetchFreeFundsEntries,
    addFreeFundsEntry,
  }
})