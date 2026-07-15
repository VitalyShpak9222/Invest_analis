<template>
  <Teleport to="body">
    <Transition name="modal-fade">
      <div v-if="show" class="modal-overlay" @click="handleBackdropClick">
        <div class="modal-container" @click.stop>
          <div class="modal-header">
            <h3>Удаление актива</h3>
          </div>
          
          <div class="modal-body">
            <div class="confirm-message">
              <div class="icon warning">⚠️</div>
              <p>Вы уверены, что хотите удалить актив из портфеля?</p>
            </div>
            
            <div class="asset-info" v-if="asset">
              <div class="asset-ticker">{{ asset.ticker }}</div>
              <div class="asset-name">{{ asset.name }}</div>
              <div class="asset-details">
                <span class="detail-item">
                  <span class="label">Количество:</span>
                  {{ asset.quantity }}
                </span>
                <span class="detail-item">
                  <span class="label">Средняя цена:</span>
                  {{ formatNumber(asset.average_price) }} ₽
                </span>
                <span class="detail-item">
                  <span class="label">Текущая стоимость:</span>
                  {{ formatNumber(asset.current_value) }} ₽
                </span>
                <span class="detail-item">
                  <span class="label">Прибыль/Убыток:</span>
                  <span :class="profitClass">
                    {{ asset.profit_loss >= 0 ? '+' : '' }}{{ formatNumber(asset.profit_loss) }} ₽
                  </span>
                </span>
              </div>
            </div>
            
            <p
              v-if="asset?.source_ids?.length > 1"
              class="merge-hint"
            >
              Эта плашка объединяет {{ asset.source_ids.length }} записей по одному тикеру — при удалении из портфеля уберутся все.
            </p>
            <p class="warning-text">
              Это действие нельзя отменить. Актив будет полностью удалён из портфеля.
            </p>
          </div>
          
          <div class="modal-footer">
            <button class="btn btn-cancel" @click="handleCancel">
              Отмена
            </button>
            <button class="btn btn-delete" @click="handleConfirm">
              Удалить
            </button>
          </div>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  show: {
    type: Boolean,
    default: false
  },
  asset: {
    type: Object,
    default: null
  }
})

const emit = defineEmits(['close', 'confirm'])

function handleBackdropClick() {
  emit('close')
}

function handleCancel() {
  emit('close')
}

function handleConfirm() {
  emit('confirm', props.asset)
}

function formatNumber(num) {
  if (num === null || num === undefined) return '0'
  return new Intl.NumberFormat('ru-RU', {
    minimumFractionDigits: 0,
    maximumFractionDigits: 2,
  }).format(num)
}

const profitClass = computed(() => ({
  positive: props.asset?.profit_loss >= 0,
  negative: props.asset?.profit_loss < 0
}))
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
  z-index: 10000;
}

.modal-container {
  background: white;
  border-radius: 16px;
  width: 90%;
  max-width: 500px;
  box-shadow: 0 20px 60px rgba(0, 0, 0, 0.3);
  overflow: hidden;
}

.modal-header {
  padding: 20px 24px;
  border-bottom: 1px solid #e8e8f0;
}

.modal-header h3 {
  margin: 0;
  font-size: 18px;
  font-weight: 600;
  color: #1a1a2e;
}

.merge-hint {
  font-size: 13px;
  color: #6b7280;
  margin: 0 0 12px;
  line-height: 1.45;
}

.modal-body {
  padding: 24px;
}

.confirm-message {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 16px;
  margin-bottom: 24px;
}

.icon.warning {
  width: 64px;
  height: 64px;
  background: #fef3c7;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 32px;
}

.confirm-message p {
  margin: 0;
  font-size: 16px;
  color: #4b5563;
  text-align: center;
}

.asset-info {
  background: #f9fafb;
  border-radius: 12px;
  padding: 20px;
  margin-bottom: 20px;
}

.asset-ticker {
  font-size: 20px;
  font-weight: 700;
  color: #1a1a2e;
  margin-bottom: 4px;
}

.asset-name {
  font-size: 14px;
  color: #6b7280;
  margin-bottom: 16px;
}

.asset-details {
  display: grid;
  grid-template-columns: 1fr;
  gap: 12px;
}

.detail-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 8px 0;
  border-bottom: 1px solid #e8e8f0;
}

.detail-item:last-child {
  border-bottom: none;
}

.detail-item .label {
  font-size: 13px;
  color: #6b7280;
}

.detail-item span:last-child {
  font-size: 14px;
  font-weight: 600;
  color: #1a1a2e;
}

.positive {
  color: #16a34a !important;
}

.negative {
  color: #dc2626 !important;
}

.warning-text {
  font-size: 13px;
  color: #dc2626;
  text-align: center;
  margin: 0;
  padding: 12px;
  background: #fef2f2;
  border-radius: 8px;
}

.modal-footer {
  display: flex;
  gap: 12px;
  justify-content: flex-end;
  padding: 16px 24px;
  border-top: 1px solid #e8e8f0;
}

.btn {
  padding: 12px 24px;
  border-radius: 10px;
  font-size: 14px;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.2s;
  border: none;
}

.btn-cancel {
  background: #f5f7fa;
  color: #6b7280;
}

.btn-cancel:hover {
  background: #e8e8f0;
}

.btn-delete {
  background: #dc2626;
  color: white;
}

.btn-delete:hover {
  background: #b91c1c;
}

.modal-fade-enter-active,
.modal-fade-leave-active {
  transition: opacity 0.3s ease;
}

.modal-fade-enter-from,
.modal-fade-leave-to {
  opacity: 0;
}
</style>
