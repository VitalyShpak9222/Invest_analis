<template>
  <select 
    v-model="selectedValue" 
    @change="handleChange"
    class="portfolio-select"
  >
    <option v-if="showAllOption" :value="null">Все портфели</option>
    <option 
      v-for="portfolio in portfolios" 
      :key="portfolio.id" 
      :value="portfolio.id"
    >
      {{ portfolio.name }}
    </option>
  </select>
</template>

<script setup>
import { computed } from 'vue'
import { usePortfolioStore } from '../stores/portfolio'

const props = defineProps({
  modelValue: {
    type: [Number, String],
    default: null
  },
  showAllOption: {
    type: Boolean,
    default: false
  }
})

const emit = defineEmits(['update:modelValue', 'change'])

const portfolioStore = usePortfolioStore()

const portfolios = computed(() => portfolioStore.portfolios)
const selectedValue = computed({
  get: () => props.modelValue,
  set: (val) => emit('update:modelValue', val)
})

function handleChange() {
  emit('change', selectedValue.value)
}
</script>

<style scoped>
.portfolio-select {
  padding: 8px 12px;
  border: 2px solid #e8e8f0;
  border-radius: 8px;
  font-size: 14px;
  background: white;
  cursor: pointer;
}

.portfolio-select:focus {
  outline: none;
  border-color: #4f46e5;
}
</style>
