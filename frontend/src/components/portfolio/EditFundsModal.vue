<template>
  <div class="modal-overlay" v-if="show" @click.self="$emit('close')">
    <div class="modal-content">
      <button class="close-btn" @click="$emit('close')">×</button>
      <h2>Редактировать свободные средства</h2>
      
      <form @submit.prevent="handleSubmit" class="add-form">
        <div class="form-group">
          <label>Валюта</label>
          <select v-model="form.currency">
            <option v-for="currency in availableCurrencies" :key="currency" :value="currency">
              {{ currency }}
            </option>
          </select>
        </div>

        <div class="form-group">
          <label>Сумма</label>
          <input v-model.number="form.amount" type="number" step="0.01" min="0" placeholder="0" />
        </div>

        <div class="form-group">
          <label>Дата добавления</label>
          <input v-model="form.added_at" type="datetime-local" />
        </div>
        
        <button type="submit" class="submit-btn" :disabled="loading">
          {{ loading ? 'Сохранение...' : 'Сохранить' }}
        </button>
      </form>

      <div class="entries-block" v-if="entries.length">
        <h3>Последние пополнения</h3>
        <div class="entry-row" v-for="entry in entries" :key="entry.id">
          <span>{{ entry.currency }}</span>
          <span>{{ formatAmount(entry.amount) }}</span>
          <span>{{ formatDate(entry.added_at) }}</span>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, watch } from 'vue'
import { usePortfolioStore } from '../../stores/portfolio'
import api from '../../services/api'

const props = defineProps({
  show: Boolean,
  portfolioId: Number,
  funds: Array
})

const emit = defineEmits(['close', 'updated'])

const portfolioStore = usePortfolioStore()
const loading = ref(false)
const entries = ref([])
const availableCurrencies = ref(['RUB', 'USD', 'EUR'])

const form = reactive({
  currency: 'RUB',
  amount: 0,
  added_at: ''
})

watch(() => props.show, (newVal) => {
  if (newVal) {
    form.currency = availableCurrencies.value[0] || 'RUB'
    form.amount = 0
    form.added_at = toDatetimeLocal(new Date())
    loadEntriesAndCurrencies()
  }
})

async function loadEntriesAndCurrencies() {
  await Promise.all([loadEntries(), loadAvailableCurrencies()])
}

async function loadEntries() {
  if (!props.portfolioId) return
  entries.value = await portfolioStore.fetchFreeFundsEntries(props.portfolioId)
}

async function loadAvailableCurrencies() {
  try {
    const { data } = await api.get('/market/currency-rates')
    const items = Array.isArray(data?.items) ? data.items : []
    const set = new Set(['RUB', 'USD', 'EUR'])
    for (const item of items) {
      if (item?.base_currency) set.add(String(item.base_currency).toUpperCase())
      if (item?.quote_currency) set.add(String(item.quote_currency).toUpperCase())
    }
    for (const fund of props.funds || []) {
      if (fund?.currency) set.add(String(fund.currency).toUpperCase())
    }
    availableCurrencies.value = Array.from(set).sort((a, b) => a.localeCompare(b))
    if (!availableCurrencies.value.includes(form.currency)) {
      form.currency = availableCurrencies.value[0] || 'RUB'
    }
  } catch {
    availableCurrencies.value = ['RUB', 'USD', 'EUR']
  }
}

async function handleSubmit() {
  if (!props.portfolioId) {
    alert('Выберите портфель')
    return
  }
  
  loading.value = true
  try {
    const currency = String(form.currency || '').toUpperCase()
    await portfolioStore.addFreeFundsEntry(props.portfolioId, {
      currency,
      amount: Number(form.amount || 0),
      added_at: form.added_at ? new Date(form.added_at).toISOString() : new Date().toISOString(),
    })
    
    emit('updated')
    emit('close')
  } catch (error) {
    alert('Ошибка при сохранении: ' + (error.response?.data?.detail || error.message))
  } finally {
    loading.value = false
  }
}

function toDatetimeLocal(date) {
  const pad = (n) => String(n).padStart(2, '0')
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`
}

function formatDate(dateValue) {
  return new Intl.DateTimeFormat('ru-RU', {
    dateStyle: 'short',
    timeStyle: 'short',
  }).format(new Date(dateValue))
}

function formatAmount(value) {
  return new Intl.NumberFormat('ru-RU', { maximumFractionDigits: 2 }).format(value || 0)
}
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
  background: white;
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

.entries-block {
  margin-top: 20px;
  border-top: 1px solid #e5e7eb;
  padding-top: 14px;
}

.entries-block h3 {
  font-size: 14px;
  margin-bottom: 10px;
  color: #374151;
}

.entry-row {
  display: grid;
  grid-template-columns: 56px 1fr auto;
  gap: 10px;
  font-size: 13px;
  padding: 6px 0;
  color: #4b5563;
}
</style>
