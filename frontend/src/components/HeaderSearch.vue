<template>
  <div class="search-box" ref="searchBoxRef">
    <input 
      type="text" 
      v-model="searchQuery" 
      placeholder="Поиск активов..."
      @input="handleSearchInput"
      @focus="showSearchResults = true"
      @keydown.escape="showSearchResults = false"
    />
    <div class="search-results" v-if="showSearchResults && searchResults.length > 0">
      <div 
        v-for="result in searchResults" 
        :key="result.ticker"
        class="search-result-item"
        @click="selectSearchResult(result)"
      >
        <span class="result-ticker">{{ result.ticker }}</span>
        <span class="result-name">{{ result.name }}</span>
        <span class="result-class">{{ formatAssetClass(result.asset_class) }}</span>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted } from 'vue'
import api from '../services/api'

const emit = defineEmits(['select'])

const searchQuery = ref('')
const searchResults = ref([])
const showSearchResults = ref(false)
const searchBoxRef = ref(null)

let searchDebounceTimer = null

function formatAssetClass(assetClass) {
  const classMap = {
    'STOCK': 'Акция',
    'BOND': 'Облигация',
    'ETF': 'ETF',
    'FUTURES': 'Фьючерс',
    'OPTIONS': 'Опцион',
    'FUND': 'Фонд',
    'CURRENCY': 'Валюта',
  }
  return classMap[assetClass?.toUpperCase()] || assetClass
}

async function handleSearchInput() {
  const query = searchQuery.value.trim()
  
  if (query.length < 1) {
    searchResults.value = []
    showSearchResults.value = false
    return
  }
  
  if (searchDebounceTimer) {
    clearTimeout(searchDebounceTimer)
  }
  
  searchDebounceTimer = setTimeout(async () => {
    try {
      const response = await api.get('/market/search', {
        params: { q: query, limit: 10 }
      })
      searchResults.value = response.data.securities || []
      showSearchResults.value = true
    } catch (err) {
      console.error('Search error:', err)
      searchResults.value = []
    }
  }, 300)
}

async function selectSearchResult(result) {
  try {
    const response = await api.get(`/market/securities/${result.ticker}`)
    const fullData = response.data
    
    emit('select', {
      ...result,
      ...fullData,
      quantity: 0,
      average_price: fullData.last_price || result.last_price,
      current_price: fullData.last_price || result.last_price,
      current_value: 0,
      profit_loss: 0,
      profit_loss_percent: 0,
    })
  } catch (err) {
    console.error('Error fetching full asset data:', err)
    emit('select', result)
  }
  
  searchQuery.value = ''
  searchResults.value = []
  showSearchResults.value = false
}

function handleClickOutside(event) {
  if (searchBoxRef.value && !searchBoxRef.value.contains(event.target)) {
    showSearchResults.value = false
  }
}

onMounted(() => {
  document.addEventListener('click', handleClickOutside)
})

onUnmounted(() => {
  document.removeEventListener('click', handleClickOutside)
  if (searchDebounceTimer) {
    clearTimeout(searchDebounceTimer)
  }
})
</script>

<style scoped>
.search-box {
  position: relative;
}

.search-box input {
  padding: 10px 16px;
  border: 2px solid #e8e8f0;
  border-radius: 10px;
  font-size: 14px;
  width: 220px;
}

.search-box input:focus {
  outline: none;
  border-color: #4f46e5;
}

.search-results {
  position: absolute;
  top: 100%;
  left: 0;
  right: 0;
  background: white;
  border-radius: 10px;
  box-shadow: 0 10px 40px rgba(0, 0, 0, 0.15);
  max-height: 300px;
  overflow-y: auto;
  z-index: 1000;
  margin-top: 4px;
}

.search-result-item {
  display: flex;
  align-items: center;
  padding: 12px 16px;
  cursor: pointer;
  border-bottom: 1px solid #f0f0f0;
}

.search-result-item:last-child {
  border-bottom: none;
}

.search-result-item:hover {
  background: #f5f7fa;
}

.result-ticker {
  font-weight: 600;
  color: #1a1a2e;
  min-width: 80px;
}

.result-name {
  flex: 1;
  color: #6b7280;
  font-size: 13px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  margin-right: 8px;
}

.result-class {
  font-size: 11px;
  padding: 2px 8px;
  background: #e8e8f0;
  border-radius: 4px;
  color: #6b7280;
}
</style>
