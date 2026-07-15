<template>
  <section class="asset-class-tabs">
    <button 
      v-for="assetClass in assetClasses" 
      :key="assetClass.value"
      :class="['tab-btn', { active: modelValue === assetClass.value }]"
      @click="$emit('update:modelValue', assetClass.value)"
    >
      {{ assetClass.label }}
    </button>
  </section>
</template>

<script setup>
defineProps({
  modelValue: {
    type: String,
    default: 'stock'
  }
})

defineEmits(['update:modelValue'])

const assetClasses = [
  { value: 'stock', label: 'Акции' },
  { value: 'bond', label: 'Облигации' },
  { value: 'etf', label: 'ETF' },
  { value: 'futures', label: 'Фьючерсы' },
  { value: 'options', label: 'Опционы' },
  { value: 'currency', label: 'Валюты' },
]
</script>

<style scoped>
.asset-class-tabs {
  display: flex;
  gap: 12px;
  margin-bottom: 24px;
  flex-wrap: wrap;
}

.tab-btn {
  padding: 12px 24px;
  background: white;
  border: 2px solid #e8e8f0;
  border-radius: 10px;
  font-size: 14px;
  font-weight: 500;
  color: #6b7280;
  cursor: pointer;
  transition: all 0.2s;
}

.tab-btn:hover {
  border-color: #4f46e5;
  color: #4f46e5;
}

.tab-btn.active {
  background: #4f46e5;
  border-color: #4f46e5;
  color: white;
}
</style>
