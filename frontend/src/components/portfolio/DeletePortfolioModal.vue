<template>
  <div class="modal-overlay" v-if="show" @click.self="$emit('close')">
    <div class="modal-content">
      <button class="close-btn" @click="$emit('close')">×</button>
      <h2>Удалить портфель</h2>
      
      <div class="confirm-text">
        <p>Вы уверены, что хотите удалить портфель <strong>"{{ portfolioName }}"</strong>?</p>
        <p class="warning">Все активы этого портфеля будут удалены безвозвратно.</p>
      </div>
      
      <div class="confirm-buttons">
        <button class="cancel-btn" @click="$emit('close')">Отмена</button>
        <button class="delete-confirm-btn" @click="handleDelete" :disabled="loading">
          {{ loading ? 'Удаление...' : 'Удалить' }}
        </button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { usePortfolioStore } from '../../stores/portfolio'

const props = defineProps({
  show: Boolean,
  portfolioId: Number,
  portfolioName: String
})

const emit = defineEmits(['close', 'deleted'])

const portfolioStore = usePortfolioStore()
const loading = ref(false)

async function handleDelete() {
  if (!props.portfolioId) return
  
  loading.value = true
  try {
    await portfolioStore.deletePortfolio(props.portfolioId)
    emit('deleted')
    emit('close')
  } catch (error) {
    alert('Ошибка при удалении портфеля: ' + (error.response?.data?.detail || error.message))
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.modal-overlay {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: rgba(0, 0, 0, 0.5);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 1000;
}

.modal-content {
  background: white;
  border-radius: 20px;
  width: 100%;
  max-width: 500px;
  padding: 24px;
  position: relative;
}

.close-btn {
  position: absolute;
  top: 16px;
  right: 16px;
  width: 36px;
  height: 36px;
  border: none;
  background: #f3f4f6;
  border-radius: 50%;
  font-size: 24px;
  color: #6b7280;
  cursor: pointer;
}

h2 {
  margin-bottom: 24px;
  color: #1a1a2e;
}

.confirm-text {
  text-align: center;
  padding: 20px 0;
}

.confirm-text p {
  margin-bottom: 12px;
  color: #1a1a2e;
}

.confirm-text .warning {
  color: #dc2626;
  font-size: 14px;
}

.confirm-buttons {
  display: flex;
  gap: 12px;
  justify-content: center;
  margin-top: 20px;
}

.cancel-btn {
  padding: 12px 24px;
  background: #f3f4f6;
  color: #4a4a68;
  border: none;
  border-radius: 10px;
  font-size: 15px;
  font-weight: 500;
  cursor: pointer;
}

.delete-confirm-btn {
  padding: 12px 24px;
  background: #dc2626;
  color: white;
  border: none;
  border-radius: 10px;
  font-size: 15px;
  font-weight: 500;
  cursor: pointer;
}

.delete-confirm-btn:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}
</style>
