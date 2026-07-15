<template>
  <div class="tabs">
    <button 
      v-for="tab in tabs" 
      :key="tab.id"
      :class="['tab-btn', { active: modelValue === tab.id }]"
      @click="$emit('update:modelValue', tab.id)"
    >
      {{ tab.label }}
    </button>
  </div>
</template>

<script setup>
defineProps({
  modelValue: {
    type: String,
    default: 'overview'
  }
})

defineEmits(['update:modelValue'])

const tabs = [
  { id: 'overview', label: 'Обзор' },
  { id: 'risk', label: 'Риски' },
  { id: 'diversification', label: 'Диверсификация' },
  { id: 'income', label: 'Доходность' },
  { id: 'performance', label: 'Производительность' },
  { id: 'dividends', label: 'Дивиденды' },
  { id: 'coupons', label: 'Купоны' },
  { id: 'chart', label: 'График' },
]
</script>

<style scoped>
.tabs {
  display: flex;
  gap: 8px;
  margin-bottom: 24px;
  background: white;
  padding: 8px;
  border-radius: 12px;
}

.tab-btn {
  padding: 12px 24px;
  border: none;
  background: none;
  border-radius: 8px;
  font-size: 14px;
  font-weight: 500;
  color: #6b7280;
  cursor: pointer;
  transition: all 0.2s;
}

.tab-btn:hover {
  background: #f5f7fa;
}

.tab-btn.active {
  background: #4f46e5;
  color: white;
}
</style>
