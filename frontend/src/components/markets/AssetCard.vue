<template>
  <div 
    class="asset-card"
    @click="$emit('click', asset)"
  >
    <div class="asset-header">
      <span class="asset-ticker">{{ asset.ticker }}</span>
      <span 
        v-if="inPortfolio" 
        class="in-portfolio-badge"
      >
        В портфеле
      </span>
    </div>
    <div class="asset-name">{{ asset.name }}</div>
    <div class="asset-price">
      <span class="price" :class="{ 'price-percent': isBond }">
        {{ formatNumber(asset.last_price) }}{{ isBond ? '%' : ' ₽' }}
      </span>
      <span 
        :class="['price-change', { positive: dayChangePercent >= 0, negative: dayChangePercent < 0 }]"
        title="Изменение к текущей цене: от открытия сессии или, если открытия нет, от последней цены закрытия"
      >
        {{ dayChangePercent >= 0 ? '+' : '' }}{{ formatChange(dayChangePercent) }}%
      </span>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  asset: {
    type: Object,
    required: true
  },
  isBond: {
    type: Boolean,
    default: false
  },
  inPortfolio: {
    type: Boolean,
    default: false
  }
})

defineEmits(['click'])

function referenceBaseForChange(obj) {
  if (!obj) return null
  const open = obj.open_price
  if (open != null && Number(open) > 0) return Number(open)
  const pc = obj.prev_close
  if (pc != null && Number(pc) > 0) return Number(pc)
  const cl = obj.close_price
  if (cl != null && Number(cl) > 0) return Number(cl)
  return null
}

/** Дневное изменение: от открытия к last; без открытия — от цены закрытия (prev_close / close). */
const dayChangePercent = computed(() => {
  const a = props.asset
  if (a.change != null && a.change !== '') return Number(a.change)
  if (a.change_percent != null && a.change_percent !== '') return Number(a.change_percent)
  const last = a.last_price ?? a.current_price
  const base = referenceBaseForChange(a)
  if (last != null && base != null && base > 0) {
    return ((Number(last) / base) - 1) * 100
  }
  return 0
})

function formatNumber(num) {
  if (num === null || num === undefined) return '0'
  return new Intl.NumberFormat('ru-RU', {
    minimumFractionDigits: 0,
    maximumFractionDigits: 2,
  }).format(num)
}

function formatChange(change) {
  if (change === null || change === undefined) return '0.00'
  return change.toFixed(2)
}
</script>

<style scoped>
.asset-card {
  background: white;
  border-radius: 12px;
  padding: 20px;
  cursor: pointer;
  transition: all 0.2s;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.04);
}

.asset-card:hover {
  transform: translateY(-2px);
  box-shadow: 0 8px 24px rgba(0, 0, 0, 0.1);
}

.asset-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 8px;
}

.asset-ticker {
  font-size: 18px;
  font-weight: 700;
  color: #1a1a2e;
}

.in-portfolio-badge {
  font-size: 11px;
  padding: 4px 8px;
  background: #dcfce7;
  color: #16a34a;
  border-radius: 6px;
  font-weight: 500;
}

.asset-name {
  font-size: 14px;
  color: #6b7280;
  margin-bottom: 10px;
  line-height: 1.4;
  white-space: normal;
  word-break: break-word;
}

.asset-price {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.price {
  font-size: 20px;
  font-weight: 600;
  color: #1a1a2e;
}

.price-percent {
  /* Для облигаций */
}

.price-change {
  font-size: 14px;
  font-weight: 600;
}

.price-change.positive {
  color: #16a34a;
}

.price-change.negative {
  color: #dc2626;
}
</style>
