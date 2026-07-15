<template>
  <div class="search-box">
    <input 
      type="text" 
      :value="modelValue"
      placeholder="Поиск активов..."
      @input="$emit('update:modelValue', $event.target.value)"
      @keyup.enter="$emit('search')"
    />
  </div>
</template>

<script setup>
defineProps({
  modelValue: {
    type: String,
    default: ''
  }
})

defineEmits(['update:modelValue', 'search'])
</script>

<style scoped>
.search-box input {
  padding: 10px 16px;
  border: 2px solid #e8e8f0;
  border-radius: 10px;
  font-size: 14px;
  width: 220px;
}

.search-box input:focus {
  outline: none;
  border-color: #4f46e5;
}
</style>
