import { defineStore } from 'pinia'
import { ref } from 'vue'
import api from '../services/api'

export const useMarketStore = defineStore('market', () => {
  const currentAsset = ref(null)
  const assetHistory = ref([])
  const assetCandles = ref([])
  const loading = ref(false)

  async function fetchAssetData(ticker) {
    loading.value = true
    try {
      const response = await api.get(`/market/securities/${ticker}`)
      currentAsset.value = response.data
      return response.data
    } finally {
      loading.value = false
    }
  }

  async function fetchAssetHistory(ticker, fromDate, toDate) {
    const params = {}
    if (fromDate) params.from_date = fromDate
    if (toDate) params.to_date = toDate
    
    const response = await api.get(`/market/securities/${ticker}/history`, { params })
    assetHistory.value = response.data
    return response.data
  }

  async function fetchAssetCandles(ticker, interval = 'day', fromDate, toDate) {
    const params = { interval }
    if (fromDate) params.from_date = fromDate
    if (toDate) params.to_date = toDate
    
    const response = await api.get(`/market/securities/${ticker}/candles`, { params })
    assetCandles.value = response.data
    return response.data
  }

  /** Дневные цены из БД (security_daily_prices), period: 1d | 1m | 3m | 6m | 1y */
  async function fetchSecurityDailyPrices(ticker, period = '1y') {
    const response = await api.get(`/market/securities/${ticker}/daily-prices`, {
      params: { period },
    })
    return response.data
  }

  function clearCurrentAsset() {
    currentAsset.value = null
    assetHistory.value = []
    assetCandles.value = []
  }

  return {
    currentAsset,
    assetHistory,
    assetCandles,
    loading,
    fetchAssetData,
    fetchAssetHistory,
    fetchAssetCandles,
    fetchSecurityDailyPrices,
    clearCurrentAsset,
  }
})