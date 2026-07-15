<template>
  <div class="modal-overlay" v-if="show" @click.self="$emit('close')">
    <div class="modal-content">
      <button class="close-btn" @click="$emit('close')">×</button>
      <h2>Создать портфель</h2>
      
      <form @submit.prevent="handleSubmit" class="add-form">
        <div class="form-group">
          <label>Название портфеля</label>
          <input v-model="form.name" type="text" placeholder="Мой портфель" required />
        </div>
        
        <div class="form-group">
          <label>Описание (необязательно)</label>
          <input v-model="form.description" type="text" placeholder="Описание портфеля" />
        </div>
        
        <div class="form-group checkbox-group">
          <label class="checkbox-label">
            <input v-model="form.is_default" type="checkbox" />
            <span>Сделать основным портфелем</span>
          </label>
        </div>
        
        <button type="submit" class="submit-btn" :disabled="loading">
          {{ loading ? 'Создание...' : 'Создать' }}
        </button>
      </form>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive } from 'vue'
import { usePortfolioStore } from '../../stores/portfolio'

const props = defineProps({
  show: Boolean
})

const emit = defineEmits(['close', 'created'])

const portfolioStore = usePortfolioStore()
const loading = ref(false)

const form = reactive({
  name: '',
  description: '',
  is_default: false
})

async function handleSubmit() {
  if (!form.name.trim()) {
    alert('Введите название портфеля')
    return
  }
  
  loading.value = true
  try {
    await portfolioStore.createPortfolio({
      name: form.name.trim(),
      description: form.description?.trim() || null,
      is_default: form.is_default,
    })
    
    form.name = ''
    form.description = ''
    form.is_default = false
    emit('created')
    emit('close')
  } catch (error) {
    alert('Ошибка при создании портфеля: ' + (error.response?.data?.detail || error.message))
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

.add-form {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.form-group {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.form-group label {
  font-size: 14px;
  font-weight: 500;
  color: #4a4a68;
}

.form-group input[type="text"] {
  padding: 12px 16px;
  border: 2px solid #e8e8f0;
  border-radius: 10px;
  font-size: 15px;
}

.form-group input[type="text"]:focus {
  outline: none;
  border-color: #4f46e5;
}

.checkbox-group {
  flex-direction: row;
  align-items: center;
}

.checkbox-label {
  display: flex;
  align-items: center;
  gap: 10px;
  cursor: pointer;
}

.checkbox-label input {
  width: 18px;
  height: 18px;
  cursor: pointer;
}

.checkbox-label span {
  font-size: 14px;
  color: #4a4a68;
}

.submit-btn {
  padding: 14px;
  background: #4f46e5;
  color: white;
  border: none;
  border-radius: 10px;
  font-size: 16px;
  font-weight: 600;
  cursor: pointer;
  margin-top: 8px;
}

.submit-btn:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}
</style>
