<template>
  <section class="widget funds-widget">
    <div class="widget-header">
      <h2>Свободные средства</h2>
      <button class="edit-funds-btn" @click="$emit('edit')">
        Изменить
      </button>
    </div>
    
    <div class="funds-total">
      <span class="currency">{{ getCurrencySymbol(selectedCurrency) }}</span>
      <span class="value">{{ formatNumber(totalFreeFunds) }}</span>
    </div>
    
    <div class="funds-by-currency">
      <div 
        v-for="fund in availableFunds" 
        :key="fund.currency"
        class="fund-item"
      >
        <span class="fund-currency">{{ fund.currency }}</span>
        <span class="fund-amount">
          {{ getCurrencySymbol(fund.currency) }}{{ formatNumber(fund.amount) }}
        </span>
      </div>
    </div>
  </section>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  funds: {
    type: Array,
    default: () => []
  },
  selectedCurrency: {
    type: String,
    default: 'RUB'
  },
  totalFreeFunds: {
    type: Number,
    default: 0
  }
})

defineEmits(['edit'])

const availableFunds = computed(() => props.funds)

function formatNumber(num) {
  if (num === null || num === undefined) return '0'
  return new Intl.NumberFormat('ru-RU', {
    minimumFractionDigits: 0,
    maximumFractionDigits: 2,
  }).format(num)
}

function getCurrencySymbol(currency) {
  const symbols = { RUB: '₽', USD: '$', EUR: '€' }
  return symbols[currency] || currency
}
</script>

<style scoped>
.widget {
  background: white;
  border-radius: 16px;
  padding: 24px;
  margin-bottom: 24px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.04);
}

.widget-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 20px;
}

.widget-header h2 {
  font-size: 16px;
  font-weight: 600;
  color: #6b7280;
}

.edit-funds-btn {
  padding: 8px 16px;
  background: #f0f9ff;
  color: #0284c7;
  border: 1px solid #bae6fd;
  border-radius: 8px;
  font-size: 13px;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.2s;
}

.edit-funds-btn:hover {
  background: #e0f2fe;
}

.funds-total {
  display: flex;
  align-items: baseline;
  gap: 4px;
  margin-bottom: 20px;
}

.funds-total .currency {
  font-size: 20px;
  color: #6b7280;
}

.funds-total .value {
  font-size: 32px;
  font-weight: 700;
  color: #1a1a2e;
}

.funds-by-currency {
  display: flex;
  gap: 24px;
}

.fund-item {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.fund-currency {
  font-size: 12px;
  font-weight: 600;
  color: #9ca3af;
  text-transform: uppercase;
}

.fund-amount {
  font-size: 18px;
  font-weight: 600;
  color: #4b5563;
}
</style>
