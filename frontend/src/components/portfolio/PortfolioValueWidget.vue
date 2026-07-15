<template>
  <section class="widget portfolio-widget">
    <div class="widget-header">
      <h2>Стоимость портфеля</h2>
      <div class="portfolio-controls">
        <slot name="controls"></slot>
      </div>
    </div>
      
    <div class="portfolio-value">
      <span class="currency">₽</span>
      <span class="value">{{ formatNumber(summary.total_value) }}</span>
    </div>
    
    <div class="portfolio-breakdown">
      <span class="breakdown-item">
        <span class="breakdown-label">Активы:</span>
        <span class="breakdown-value">{{ formatNumber(summary.assets_value || 0) }} ₽</span>
      </span>
      <span class="breakdown-item">
        <span class="breakdown-label">Свободные средства:</span>
        <span class="breakdown-value">{{ formatNumber(summary.free_funds?.total_rub || 0) }} ₽</span>
      </span>
    </div>
    
    <div class="portfolio-change-block">
      <div class="period-profit-caption">{{ periodProfitCaption }}</div>
      <div class="portfolio-change" :class="changeClass">
        <span class="change-value">
          {{ currentChangeValue >= 0 ? '+' : '' }}{{ formatNumber(currentChangeValue) }} ₽
        </span>
        <span class="change-percent">
          ({{ currentChangePercent >= 0 ? '+' : '' }}{{ currentChangePercent?.toFixed(2) }}%)
        </span>
      </div>
    </div>
    
    <div class="period-switcher">
      <button 
        v-for="period in periods" 
        :key="period.value"
        :class="['period-btn', { active: selectedPeriod === period.value }]"
        @click="$emit('periodChange', period.value)"
      >
        {{ period.label }}
      </button>
    </div>
  </section>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  summary: {
    type: Object,
    default: () => ({})
  },
  selectedPeriod: {
    type: String,
    default: 'all'
  }
})

defineEmits(['periodChange', 'portfolioChange'])

const periods = [
  { value: 'all', label: 'За всё время' },
  { value: '1y', label: 'За год' },
  { value: '1m', label: 'За месяц' },
  { value: '1d', label: 'За день' },
]

const periodProfitCaption = computed(() => {
  const key = props.selectedPeriod || 'all'
  const label = periods.find((p) => p.value === key)?.label || 'За период'
  return `Доходность (${label.toLowerCase()})`
})

function useServerPeriodSlice() {
  const s = props.summary
  const sel = props.selectedPeriod || 'all'
  return (
    s.requested_period === sel &&
    typeof s.period_change_value === 'number' &&
    typeof s.period_change_percent === 'number'
  )
}

const currentChangeValue = computed(() => {
  if (useServerPeriodSlice()) {
    return props.summary.period_change_value
  }
  const periodMap = {
    '1d': props.summary.change_1d_value,
    '1m': props.summary.change_1m_value,
    '1y': props.summary.change_1y_value,
    all: props.summary.profit_loss,
  }
  const key = props.selectedPeriod || 'all'
  const v = periodMap[key]
  return v != null ? v : props.summary.profit_loss || 0
})

const currentChangePercent = computed(() => {
  if (useServerPeriodSlice()) {
    return props.summary.period_change_percent
  }
  const periodMap = {
    '1d': props.summary.change_1d,
    '1m': props.summary.change_1m,
    '1y': props.summary.change_1y,
    all: props.summary.profit_loss_percent,
  }
  const key = props.selectedPeriod || 'all'
  return periodMap[key] ?? props.summary.profit_loss_percent ?? 0
})

const changeClass = computed(() => ({
  positive: currentChangePercent.value >= 0,
  negative: currentChangePercent.value < 0,
}))

function formatNumber(num) {
  if (num === null || num === undefined) return '0'
  return new Intl.NumberFormat('ru-RU', {
    minimumFractionDigits: 0,
    maximumFractionDigits: 2,
  }).format(num)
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

.portfolio-controls {
  display: flex;
  align-items: center;
  gap: 8px;
}

.portfolio-value {
  display: flex;
  align-items: baseline;
  gap: 4px;
}

.portfolio-value .currency {
  font-size: 24px;
  color: #6b7280;
}

.portfolio-value .value {
  font-size: 42px;
  font-weight: 700;
  color: #1a1a2e;
}

.portfolio-breakdown {
  display: flex;
  gap: 20px;
  margin-bottom: 16px;
}

.breakdown-item {
  display: flex;
  gap: 6px;
  font-size: 14px;
}

.breakdown-label {
  color: #9ca3af;
}

.breakdown-value {
  font-weight: 500;
  color: #6b7280;
}

.portfolio-change-block {
  margin-bottom: 20px;
}

.period-profit-caption {
  font-size: 13px;
  color: #6b7280;
  margin-bottom: 6px;
}

.portfolio-change {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
  align-items: baseline;
}

.portfolio-change.positive .change-value,
.portfolio-change.positive .change-percent {
  color: #16a34a;
}

.portfolio-change.negative .change-value,
.portfolio-change.negative .change-percent {
  color: #dc2626;
}

.change-value {
  font-weight: 600;
}

.period-switcher {
  display: flex;
  gap: 8px;
  background: #f5f7fa;
  padding: 4px;
  border-radius: 10px;
  width: fit-content;
}

.period-btn {
  padding: 8px 16px;
  border: none;
  background: none;
  border-radius: 8px;
  font-size: 13px;
  font-weight: 500;
  color: #6b7280;
  cursor: pointer;
}

.period-btn.active {
  background: white;
  color: #1a1a2e;
  box-shadow: 0 2px 4px rgba(0, 0, 0, 0.06);
}
</style>
