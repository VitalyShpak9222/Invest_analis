<template>
  <section class="widget add-asset-widget">
    <button class="add-asset-btn" @click="$emit('click')">
      + Добавить актив
    </button>
  </section>
</template>

<script setup>
defineEmits(['click'])
</script>

<style scoped>
.widget {
  background: white;
  border-radius: 16px;
  padding: 24px;
  margin-bottom: 24px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.04);
}

.add-asset-widget {
  text-align: center;
}

.add-asset-btn {
  padding: 14px 32px;
  background: #4f46e5;
  color: white;
  border: none;
  border-radius: 10px;
  font-size: 16px;
  font-weight: 600;
  cursor: pointer;
  transition: background 0.2s;
}

.add-asset-btn:hover {
  background: #4338ca;
}
</style>
