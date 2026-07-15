<template>
  <section class="section">
    <div class="section-header">
      <h2>Предстоящие дивиденды</h2>
      <select v-model="year" @change="$emit('yearChange', year)" class="year-select">
        <option :value="2026">2026</option>
        <option :value="2025">2025</option>
        <option :value="2024">2024</option>
      </select>
    </div>
    
    <div class="payments-summary">
      <div class="summary-card">
        <span class="summary-label">Ожидаемая сумма</span>
        <span class="summary-value">{{ formatNumber(data.total_dividends) }} ₽</span>
      </div>
      <div class="summary-card">
        <span class="summary-label">Количество выплат</span>
        <span class="summary-value">{{ data.count }}</span>
      </div>
    </div>

    <div class="payments-list">
      <div v-for="(dividend, idx) in data.dividends" :key="idx" class="payment-item">
        <div class="payment-info">
          <span class="payment-ticker">{{ dividend.ticker }}</span>
          <span class="payment-name">{{ dividend.name }}</span>
        </div>
        <div class="payment-date">{{ formatDate(dividend.date) }}</div>
        <div class="payment-amount">
          {{ formatNumber(dividend.total_amount) }} {{ dividend.currency }}
        </div>
      </div>
      
      <div v-if="!data.dividends?.length" class="empty-state">
        <p>Нет предстоящих дивидендов за выбранный год по вашим акциям (или данные ещё не загружены в БД).</p>
      </div>
    </div>
  </section>
</template>

<script setup>
import { ref, watch } from 'vue'
import { formatNumber, formatPaymentDate } from '../../utils/analyticsFormatters'

const props = defineProps({
  data: {
    type: Object,
    default: () => ({})
  },
  selectedYear: {
    type: Number,
    default: 2026
  }
})

const emit = defineEmits(['yearChange'])

const year = ref(props.selectedYear)

watch(() => props.selectedYear, (newVal) => {
  year.value = newVal
})

const formatDate = formatPaymentDate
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

.year-select {
  padding: 8px 12px;
  border: 2px solid #e8e8f0;
  border-radius: 8px;
  font-size: 14px;
}

.payments-summary {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 16px;
  margin-bottom: 24px;
}

.summary-card {
  background: #fafbfc;
  border-radius: 12px;
  padding: 20px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.summary-label {
  font-size: 13px;
  color: #6b7280;
}

.summary-value {
  font-size: 24px;
  font-weight: 700;
  color: #1a1a2e;
}

.payments-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.payment-item {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 180px 160px;
  gap: 16px;
  align-items: center;
  padding: 16px;
  background: #fafbfc;
  border-radius: 8px;
}

.payment-info {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.payment-ticker {
  font-weight: 600;
  color: #1a1a2e;
}

.payment-name {
  font-size: 13px;
  color: #6b7280;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.payment-date {
  font-size: 14px;
  color: #6b7280;
  text-align: left;
}

.payment-amount {
  font-size: 16px;
  font-weight: 600;
  color: #16a34a;
  text-align: right;
  white-space: nowrap;
}

@media (max-width: 720px) {
  .payment-item {
    grid-template-columns: 1fr;
    gap: 8px;
  }

  .payment-name {
    white-space: normal;
  }

  .payment-date,
  .payment-amount {
    text-align: left;
  }
}

.empty-state {
  text-align: center;
  padding: 40px;
  color: #6b7280;
}
</style>
