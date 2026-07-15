<template>
  <div class="modal-overlay" v-if="show" @click.self="$emit('close')">
    <div class="modal-content">
      <button class="close-btn" @click="$emit('close')">×</button>
      <h2>Добавить актив</h2>
      
      <form @submit.prevent="handleSubmit" class="add-form">
        <!-- Тикер с автодополнением -->
        <div class="form-group autocomplete-group">
          <label>Тикер актива (например: SBER, GAZP)</label>
          <div class="autocomplete-wrapper">
            <input 
              v-model="form.ticker" 
              type="text" 
              placeholder="SBER"
              @input="handleTickerInput"
              @focus="showTickerSuggestions = true"
              @keydown.escape="showTickerSuggestions = false"
              required 
            />
            <div class="autocomplete-dropdown" v-if="showTickerSuggestions && tickerSuggestions.length > 0">
              <div 
                v-for="item in tickerSuggestions" 
                :key="item.ticker"
                class="autocomplete-item"
                @click="selectTickerSuggestion(item)"
              >
                <span class="item-ticker">{{ item.ticker }}</span>
                <span class="item-name">{{ item.name }}</span>
                <span class="item-class">{{ formatAssetClass(item.asset_class) }}</span>
              </div>
            </div>
          </div>
        </div>
        
        <!-- Название с автодополнением -->
        <div class="form-group autocomplete-group">
          <label>Название</label>
          <div class="autocomplete-wrapper">
            <input 
              v-model="form.name" 
              type="text" 
              placeholder="Сбербанк"
              @input="handleNameInput"
              @focus="showNameSuggestions = true"
              @keydown.escape="showNameSuggestions = false"
              required 
            />
            <div class="autocomplete-dropdown" v-if="showNameSuggestions && nameSuggestions.length > 0">
              <div 
                v-for="item in nameSuggestions" 
                :key="item.ticker"
                class="autocomplete-item"
                @click="selectNameSuggestion(item)"
              >
                <span class="item-ticker">{{ item.ticker }}</span>
                <span class="item-name">{{ item.name }}</span>
                <span class="item-class">{{ formatAssetClass(item.asset_class) }}</span>
              </div>
            </div>
          </div>
        </div>
        
        <div class="form-group">
          <label>Класс актива</label>
          <select v-model="form.asset_class" required>
            <option value="stock">Акции</option>
            <option value="bond">Облигации</option>
            <option value="etf">ETF</option>
            <option value="fund">Фонды</option>
            <option value="futures">Фьючерсы</option>
            <option value="options">Опционы</option>
            <option value="currency">Валюты</option>
          </select>
        </div>
        
        <div class="form-group">
          <label>Количество</label>
          <input v-model.number="form.quantity" type="number" step="0.01" min="0" placeholder="10" required />
        </div>
        
        <div class="form-group">
          <label>Средняя цена за единицу (₽)</label>
          <input v-model.number="form.average_price" type="number" step="0.01" min="0" placeholder="250.50" required />
        </div>
        
        <div class="form-group">
          <label>Валюта</label>
          <select v-model="form.currency">
            <option value="RUB">RUB</option>
            <option value="USD">USD</option>
            <option value="EUR">EUR</option>
          </select>
        </div>

        <div class="form-group">
          <label>Дата и время добавления</label>
          <input v-model="form.added_at" type="datetime-local" />
        </div>
        
        <button type="submit" class="submit-btn" :disabled="loading">
          {{ loading ? 'Добавление...' : 'Добавить' }}
        </button>
      </form>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted, onUnmounted, watch } from 'vue'
import api from '../../services/api'

const props = defineProps({
  show: Boolean,
  portfolioId: Number
})

const emit = defineEmits(['close', 'added'])

const loading = ref(false)
const form = reactive({
  ticker: '',
  name: '',
  asset_class: 'stock',
  quantity: 0,
  average_price: 0,
  currency: 'RUB',
  added_at: ''
})

// Автодополнение
const tickerSuggestions = ref([])
const nameSuggestions = ref([])
const showTickerSuggestions = ref(false)
const showNameSuggestions = ref(false)
let tickerSearchTimer = null
let nameSearchTimer = null

function formatAssetClass(assetClass) {
  const classMap = {
    'STOCK': 'Акция', 'BOND': 'Облигация', 'ETF': 'ETF',
    'FUTURES': 'Фьючерс', 'OPTIONS': 'Опцион', 'FUND': 'Фонд', 'CURRENCY': 'Валюта',
    'stock': 'Акция', 'bond': 'Облигация', 'etf': 'ETF',
    'futures': 'Фьючерс', 'options': 'Опцион', 'fund': 'Фонд', 'currency': 'Валюта',
  }
  return classMap[assetClass?.toUpperCase()] || assetClass
}

async function handleTickerInput() {
  const query = form.ticker.trim()
  if (query.length < 1) {
    tickerSuggestions.value = []
    showTickerSuggestions.value = false
    return
  }
  if (tickerSearchTimer) clearTimeout(tickerSearchTimer)
  tickerSearchTimer = setTimeout(async () => {
    try {
      const response = await api.get('/market/search', { params: { q: query, limit: 10 } })
      tickerSuggestions.value = response.data.securities || []
      showTickerSuggestions.value = true
    } catch (err) {
      tickerSuggestions.value = []
    }
  }, 300)
}

async function handleNameInput() {
  const query = form.name.trim()
  if (query.length < 1) {
    nameSuggestions.value = []
    showNameSuggestions.value = false
    return
  }
  if (nameSearchTimer) clearTimeout(nameSearchTimer)
  nameSearchTimer = setTimeout(async () => {
    try {
      const response = await api.get('/market/search', { params: { q: query, limit: 10 } })
      nameSuggestions.value = response.data.securities || []
      showNameSuggestions.value = true
    } catch (err) {
      nameSuggestions.value = []
    }
  }, 300)
}

function selectTickerSuggestion(item) {
  form.ticker = item.ticker
  if (item.name) form.name = item.name
  if (item.asset_class) form.asset_class = item.asset_class.toLowerCase()
  tickerSuggestions.value = []
  showTickerSuggestions.value = false
}

function selectNameSuggestion(item) {
  form.name = item.name
  if (item.ticker) form.ticker = item.ticker
  if (item.asset_class) form.asset_class = item.asset_class.toLowerCase()
  nameSuggestions.value = []
  showNameSuggestions.value = false
}

function handleClickOutside(event) {
  if (!event.target.closest('.autocomplete-group')) {
    showTickerSuggestions.value = false
    showNameSuggestions.value = false
  }
}

async function handleSubmit() {
  if (!props.portfolioId) {
    alert('Сначала выберите портфель')
    return
  }
  
  loading.value = true
  try {
    await api.post('/portfolio/assets', {
      portfolio_id: props.portfolioId,
      ticker: form.ticker.trim().toUpperCase(),
      name: form.name,
      asset_class: form.asset_class,
      quantity: form.quantity,
      average_price: form.average_price,
      currency: form.currency,
      added_at: form.added_at ? new Date(form.added_at).toISOString() : new Date().toISOString(),
    })
    
    emit('added')
    resetForm()
    emit('close')
  } catch (error) {
    alert('Ошибка при добавлении актива: ' + (error.response?.data?.detail || error.message))
  } finally {
    loading.value = false
  }
}

function resetForm() {
  form.ticker = ''
  form.name = ''
  form.asset_class = 'stock'
  form.quantity = 0
  form.average_price = 0
  form.currency = 'RUB'
  form.added_at = toDatetimeLocal(new Date())
  tickerSuggestions.value = []
  nameSuggestions.value = []
}

function toDatetimeLocal(date) {
  const pad = (n) => String(n).padStart(2, '0')
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`
}

watch(() => props.show, (newVal) => {
  if (newVal) {
    form.added_at = toDatetimeLocal(new Date())
  }
})

onMounted(() => document.addEventListener('click', handleClickOutside))
onUnmounted(() => {
  document.removeEventListener('click', handleClickOutside)
  if (tickerSearchTimer) clearTimeout(tickerSearchTimer)
  if (nameSearchTimer) clearTimeout(nameSearchTimer)
})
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
}

.modal-content {
  background: white;
  border-radius: 20px;
  width: 100%;
  max-width: 500px;
  padding: 24px;
  position: relative;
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
}

h2 {
  margin-bottom: 24px;
  color: #1a1a2e;
}

.add-form {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.form-group {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.form-group label {
  font-size: 14px;
  font-weight: 500;
  color: #4a4a68;
}

.form-group input,
.form-group select {
  padding: 12px 16px;
  border: 2px solid #e8e8f0;
  border-radius: 10px;
  font-size: 15px;
}

.form-group input:focus,
.form-group select:focus {
  outline: none;
  border-color: #4f46e5;
}

.submit-btn {
  padding: 14px;
  background: #4f46e5;
  color: white;
  border: none;
  border-radius: 10px;
  font-size: 16px;
  font-weight: 600;
  cursor: pointer;
  margin-top: 8px;
}

.submit-btn:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

/* Autocomplete */
.autocomplete-group {
  position: relative;
}

.autocomplete-wrapper {
  position: relative;
}

.autocomplete-dropdown {
  position: absolute;
  top: 100%;
  left: 0;
  right: 0;
  background: white;
  border: 2px solid #e8e8f0;
  border-top: none;
  border-radius: 0 0 10px 10px;
  max-height: 200px;
  overflow-y: auto;
  z-index: 100;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.1);
}

.autocomplete-item {
  display: flex;
  align-items: center;
  padding: 10px 16px;
  cursor: pointer;
  gap: 12px;
  border-bottom: 1px solid #f0f0f0;
}

.autocomplete-item:hover {
  background: #f5f7fa;
}

.autocomplete-item .item-ticker {
  font-weight: 600;
  color: #1a1a2e;
  min-width: 80px;
}

.autocomplete-item .item-name {
  flex: 1;
  color: #6b7280;
  font-size: 13px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.autocomplete-item .item-class {
  font-size: 11px;
  padding: 2px 8px;
  background: #e8e8f0;
  border-radius: 4px;
  color: #6b7280;
}
</style>
