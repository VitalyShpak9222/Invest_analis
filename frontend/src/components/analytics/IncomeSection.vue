<template>
  <section class="section">
    <div class="section-header">
      <h2>Анализ доходности</h2>
    </div>

    <div class="metrics-grid-large">
      <div class="metric-card primary">
        <span class="metric-label">Годовой доход</span>
        <span class="metric-value positive">{{ formatNumber(data.total_income?.annual) }} ₽</span>
      </div>
      <div class="metric-card">
        <span class="metric-label">Ежемесячный доход</span>
        <span class="metric-value">{{ formatNumber(data.total_income?.monthly) }} ₽</span>
      </div>
      <div class="metric-card">
        <span class="metric-label">Доходность портфеля</span>
        <span class="metric-value positive">{{ data.total_income?.portfolio_yield }}%</span>
      </div>
    </div>

    <h3 class="subsection-title">Дивиденды ({{ data.dividends?.count }} акций)</h3>
    <div class="income-list">
      <div 
        v-for="div in data.dividends?.assets" 
        :key="div.ticker"
        class="income-item"
      >
        <div class="income-info">
          <span class="income-ticker">{{ div.ticker }}</span>
          <span class="income-name">{{ div.name }}</span>
        </div>
        <div class="income-details">
          <span class="income-yield">Доходность: {{ div.yield }}%</span>
          <span class="income-amount">+{{ formatNumber(div.annual_income) }} ₽/год</span>
        </div>
      </div>
      <div v-if="!data.dividends?.assets?.length" class="empty-state">
        <p>Нет акций с дивидендами</p>
      </div>
    </div>

    <h3 class="subsection-title">Купоны ({{ data.coupons?.count }} облигаций)</h3>
    <div class="income-list">
      <div 
        v-for="coupon in data.coupons?.assets" 
        :key="coupon.ticker"
        class="income-item"
      >
        <div class="income-info">
          <span class="income-ticker">{{ coupon.ticker }}</span>
          <span class="income-name">{{ coupon.name }}</span>
        </div>
        <div class="income-details">
          <span class="income-yield">Доходность: {{ coupon.yield }}%</span>
          <span class="income-amount">+{{ formatNumber(coupon.annual_income) }} ₽/год</span>
        </div>
      </div>
      <div v-if="!data.coupons?.assets?.length" class="empty-state">
        <p>Нет облигаций с купонами</p>
      </div>
    </div>
  </section>
</template>

<script setup>
defineProps({
  data: {
    type: Object,
    default: () => ({})
  }
})

function formatNumber(num) {
  if (num === null || num === undefined) return '0'
  return new Intl.NumberFormat('ru-RU', {
    minimumFractionDigits: 0,
    maximumFractionDigits: 2,
  }).format(num)
}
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

.metrics-grid-large {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 16px;
  margin-bottom: 32px;
}

.metric-card {
  background: #fafbfc;
  border-radius: 12px;
  padding: 20px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.metric-card.primary {
  background: linear-gradient(135deg, #16a34a 0%, #059669 100%);
  color: white;
}

.metric-card.primary .metric-label {
  color: rgba(255, 255, 255, 0.8);
}

.metric-card.primary .metric-value {
  color: white;
}

.metric-label {
  font-size: 13px;
  color: #6b7280;
}

.metric-value {
  font-size: 24px;
  font-weight: 700;
  color: #1a1a2e;
}

.positive {
  color: #16a34a;
}

.negative {
  color: #dc2626;
}

.subsection-title {
  font-size: 16px;
  font-weight: 600;
  color: #1a1a2e;
  margin-bottom: 16px;
  margin-top: 24px;
}

.income-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.income-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 16px;
  background: #fafbfc;
  border-radius: 8px;
}

.income-info {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.income-ticker {
  font-weight: 600;
  color: #1a1a2e;
}

.income-name {
  font-size: 13px;
  color: #6b7280;
}

.income-details {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 2px;
}

.income-yield {
  font-size: 13px;
  color: #6b7280;
}

.income-amount {
  font-size: 15px;
  font-weight: 600;
  color: #16a34a;
}

.empty-state {
  text-align: center;
  padding: 20px;
  color: #6b7280;
}
</style>
