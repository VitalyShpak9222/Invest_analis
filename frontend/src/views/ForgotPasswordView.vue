<template>
  <div class="auth-page">
    <div class="auth-container">
      <div class="auth-card">
        <h1 class="auth-title">Восстановление пароля</h1>
        
        <template v-if="!tokenSent">
          <p class="auth-description">
            Введите ваш email, и мы отправим вам ссылку для сброса пароля.
          </p>
          
          <form @submit.prevent="handleRequestReset" class="auth-form">
            <div class="form-group">
              <label for="email">Email</label>
              <input
                id="email"
                v-model="form.email"
                type="email"
                required
                placeholder="example@mail.ru"
              />
            </div>
            
            <div class="form-error" v-if="error">{{ error }}</div>
            
            <button type="submit" class="btn-primary" :disabled="loading">
              {{ loading ? 'Отправка...' : 'Отправить ссылку' }}
            </button>
          </form>
        </template>
        
        <template v-else-if="!passwordReset">
          <p class="auth-description">
            На ваш email отправлена ссылка для сброса пароля.
            Проверьте почту и перейдите по ссылке.
          </p>
          
          <form @submit.prevent="handleResetPassword" class="auth-form">
            <div class="form-group">
              <label for="token">Токен из письма</label>
              <input
                id="token"
                v-model="form.token"
                type="text"
                required
                placeholder="Введите токен из письма"
              />
            </div>
            
            <div class="form-group">
              <label for="newPassword">Новый пароль</label>
              <input
                id="newPassword"
                v-model="form.newPassword"
                type="password"
                required
                minlength="8"
                placeholder="Минимум 8 символов"
              />
            </div>
            
            <div class="form-error" v-if="error">{{ error }}</div>
            <div class="form-success" v-if="success">{{ success }}</div>
            
            <button type="submit" class="btn-primary" :disabled="loading">
              {{ loading ? 'Сброс...' : 'Сбросить пароль' }}
            </button>
          </form>
        </template>
        
        <div class="auth-links">
          <router-link to="/login">Вернуться ко входу</router-link>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { useAuthStore } from '../stores/auth'

const router = useRouter()
const route = useRoute()
const authStore = useAuthStore()

const form = reactive({
  email: '',
  token: '',
  newPassword: '',
})

const loading = ref(false)
const error = ref('')
const success = ref('')
const tokenSent = ref(false)
const passwordReset = ref(false)

onMounted(() => {
  const t = route.query.token
  if (typeof t === 'string' && t) {
    form.token = t
    tokenSent.value = true
  }
})

async function handleRequestReset() {
  loading.value = true
  error.value = ''
  
  try {
    await authStore.requestPasswordReset(form.email)
    tokenSent.value = true
  } catch (err) {
    error.value = err.response?.data?.detail || 'Ошибка отправки'
  } finally {
    loading.value = false
  }
}

async function handleResetPassword() {
  loading.value = true
  error.value = ''
  success.value = ''
  
  try {
    await authStore.resetPassword(form.token, form.newPassword)
    success.value = 'Пароль успешно сброшен!'
    passwordReset.value = true
    setTimeout(() => router.push('/login'), 2000)
  } catch (err) {
    error.value = err.response?.data?.detail || 'Ошибка сброса пароля'
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.auth-page {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%);
  padding: 20px;
}

.auth-card {
  background: white;
  border-radius: 16px;
  padding: 40px;
  width: 100%;
  max-width: 420px;
  box-shadow: 0 20px 60px rgba(0, 0, 0, 0.3);
}

.auth-title {
  font-size: 28px;
  font-weight: 700;
  color: #1a1a2e;
  margin-bottom: 16px;
  text-align: center;
}

.auth-description {
  color: #6b7280;
  text-align: center;
  margin-bottom: 24px;
  line-height: 1.5;
}

.form-group {
  margin-bottom: 20px;
}

.form-group label {
  display: block;
  font-size: 14px;
  font-weight: 500;
  color: #4a4a68;
  margin-bottom: 8px;
}

.form-group input {
  width: 100%;
  padding: 14px 16px;
  border: 2px solid #e8e8f0;
  border-radius: 10px;
  font-size: 15px;
  transition: border-color 0.2s, box-shadow 0.2s;
}

.form-group input:focus {
  outline: none;
  border-color: #4f46e5;
  box-shadow: 0 0 0 3px rgba(79, 70, 229, 0.1);
}

.form-error {
  background: #fef2f2;
  color: #dc2626;
  padding: 12px 16px;
  border-radius: 8px;
  font-size: 14px;
  margin-bottom: 20px;
}

.form-success {
  background: #f0fdf4;
  color: #16a34a;
  padding: 12px 16px;
  border-radius: 8px;
  font-size: 14px;
  margin-bottom: 20px;
}

.btn-primary {
  width: 100%;
  padding: 14px;
  background: #4f46e5;
  color: white;
  border: none;
  border-radius: 10px;
  font-size: 16px;
  font-weight: 600;
  cursor: pointer;
  transition: background 0.2s, transform 0.1s;
}

.btn-primary:hover:not(:disabled) {
  background: #4338ca;
}

.btn-primary:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.auth-links {
  margin-top: 24px;
  text-align: center;
  font-size: 14px;
}

.auth-links a {
  color: #4f46e5;
  text-decoration: none;
  font-weight: 500;
}

.auth-links a:hover {
  text-decoration: underline;
}
</style>