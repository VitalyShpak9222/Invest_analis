<template>
  <div class="auth-page">
    <div class="auth-container">
      <div class="auth-card">
        <h1 class="auth-title">Подтверждение email</h1>

        <p v-if="status === 'loading'" class="auth-message">Проверяем ссылку…</p>
        <div v-else-if="status === 'ok'" class="form-success">{{ message }}</div>
        <div v-else-if="status === 'error'" class="form-error">{{ message }}</div>

        <div v-if="status === 'error' && showResend" class="resend-block">
          <p class="hint">Можно запросить новое письмо на ваш email.</p>
          <form @submit.prevent="handleResend" class="auth-form">
            <div class="form-group">
              <label for="resendEmail">Email</label>
              <input
                id="resendEmail"
                v-model="resendEmail"
                type="email"
                required
                placeholder="example@mail.ru"
              />
            </div>
            <div class="form-error" v-if="resendError">{{ resendError }}</div>
            <div class="form-success" v-if="resendOk">{{ resendOk }}</div>
            <button type="submit" class="btn-primary" :disabled="resendLoading">
              {{ resendLoading ? 'Отправка…' : 'Отправить письмо снова' }}
            </button>
          </form>
        </div>

        <div class="auth-links">
          <router-link to="/login">Войти</router-link>
          <span class="divider">|</span>
          <router-link to="/register">Регистрация</router-link>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, computed } from 'vue'
import { useRoute } from 'vue-router'
import { useAuthStore } from '../stores/auth'

const route = useRoute()
const authStore = useAuthStore()

const status = ref('loading')
const message = ref('')
const resendEmail = ref('')
const resendError = ref('')
const resendOk = ref('')
const resendLoading = ref(false)

const showResend = computed(() => {
  const m = message.value || ''
  return m.includes('Срок') || m.includes('истек') || m.includes('Неверная')
})

onMounted(async () => {
  const token = typeof route.query.token === 'string' ? route.query.token : ''
  if (!token) {
    status.value = 'error'
    message.value = 'В ссылке нет токена. Откройте письмо из почты и перейдите по кнопке ещё раз.'
    return
  }
  try {
    const data = await authStore.verifyEmail(token)
    status.value = 'ok'
    message.value = data.message || 'Email подтверждён.'
  } catch (err) {
    status.value = 'error'
    message.value = err.response?.data?.detail || 'Не удалось подтвердить email.'
  }
})

async function handleResend() {
  resendError.value = ''
  resendOk.value = ''
  resendLoading.value = true
  try {
    const data = await authStore.resendVerification(resendEmail.value)
    resendOk.value = data.message || 'Если email найден, письмо отправлено.'
  } catch (err) {
    resendError.value = err.response?.data?.detail || 'Ошибка отправки'
  } finally {
    resendLoading.value = false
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
  margin-bottom: 24px;
  text-align: center;
}

.auth-message {
  text-align: center;
  color: #4a4a68;
  margin-bottom: 16px;
}

.form-success {
  background: #ecfdf5;
  color: #047857;
  padding: 12px 16px;
  border-radius: 8px;
  font-size: 14px;
  margin-bottom: 20px;
}

.form-error {
  background: #fef2f2;
  color: #dc2626;
  padding: 12px 16px;
  border-radius: 8px;
  font-size: 14px;
  margin-bottom: 20px;
}

.hint {
  font-size: 14px;
  color: #4a4a68;
  margin-bottom: 16px;
}

.resend-block {
  margin-top: 8px;
}

.form-group {
  margin-bottom: 16px;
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

.divider {
  margin: 0 12px;
  color: #9ca3af;
}
</style>
