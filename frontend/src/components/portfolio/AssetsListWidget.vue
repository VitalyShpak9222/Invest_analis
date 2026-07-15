<template>
  <section class="widget assets-widget">
    <div class="widget-header">
      <h2>Активы</h2>
      <button 
        class="refresh-btn" 
        @click="$emit('refresh')"
        :disabled="loading"
      >
        {{ loading ? 'Обновление...' : 'Обновить цены' }}
      </button>
    </div>
    
    <div v-if="Object.keys(assetsByClass).length === 0" class="empty-state">
      <p>У вас пока нет активов</p>
      <p class="empty-hint">Добавьте активы, чтобы отслеживать свой портфель</p>
    </div>
    
    <div class="asset-classes" v-else>
      <div 
        v-for="(classData, assetClass) in assetsByClass" 
        :key="assetClass"
        class="asset-class-section"
      >
        <div class="asset-class-header"
          @click="toggleClassSection(assetClass)"
        >
          <div class="class-header-left">
            <span class="collapse-icon">{{ collapsedClasses[assetClass] ? '▶' : '▼' }}</span>
            <h3>{{ getAssetClassName(assetClass) }}</h3>
            <span class="asset-count">({{ classData.assets.length }})</span>
          </div>
          <div class="class-header-right">
            <span class="class-yield">
              {{ getClassChange(classData) >= 0 ? '+' : '' }}{{ getClassChange(classData)?.toFixed(2) }}%
            </span>
            <span class="class-value">
              {{ formatNumber(classData.total_value) }} ₽
            </span>
          </div>
        </div>
        
        <div class="asset-list" v-show="!collapsedClasses[assetClass]">
          <div 
            v-for="asset in classData.assets" 
            :key="`${assetClass}-${asset.id}-${(asset.source_ids || []).join('-')}`"
            class="asset-item"
            @click="$emit('assetClick', asset)"
          >
            <div class="asset-left">
              <div class="asset-info">
                <span class="asset-ticker">{{ asset.ticker }}</span>
                <span class="asset-name">{{ asset.name }}</span>
                <span class="asset-qty" v-if="asset.quantity != null">
                  {{ formatNumber(asset.quantity) }} шт · ср. {{ formatNumber(asset.average_price) }} ₽
                </span>
              </div>
            </div>
            
            <div class="asset-center">
              <div class="asset-price">{{ formatNumber(asset.current_value) }} ₽</div>
            </div>
            
            <div class="asset-right">
              <div class="asset-yield">
                <span 
                  class="yield-percent"
                  :class="{ positive: getAssetChange(asset) >= 0, negative: getAssetChange(asset) < 0 }"
                >
                  {{ getAssetChange(asset) >= 0 ? '+' : '' }}{{ getAssetChange(asset)?.toFixed(2) }}%
                </span>
                <span 
                  class="yield-amount"
                  :class="{ positive: asset.profit_loss >= 0, negative: asset.profit_loss < 0 }"
                >
                  {{ asset.profit_loss >= 0 ? '+' : '' }}{{ formatNumber(asset.profit_loss) }} ₽
                </span>
              </div>
              <button 
                class="delete-btn" 
                @click.stop="$emit('delete', asset)"
                title="Удалить актив"
              >
                ×
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  </section>
</template>

<script setup>
import { ref, computed } from 'vue'
import { usePortfolioStore } from '../../stores/portfolio'

const props = defineProps({
  assetsByClass: {
    type: Object,
    default: () => ({})
  },
  loading: {
    type: Boolean,
    default: false
  }
})

const emit = defineEmits(['refresh', 'assetClick', 'delete'])

const portfolioStore = usePortfolioStore()
const selectedPeriod = computed(() => portfolioStore.selectedPeriod)

const collapsedClasses = ref({})

// Map period to asset data field
const periodFieldMap = {
  '1d': 'change_1d',
  '1m': 'change_1m', 
  '1y': 'change_1y',
  'all': 'profit_loss_percent'
}

function getAssetChange(asset) {
  const field = periodFieldMap[selectedPeriod.value] || 'profit_loss_percent'
  return asset[field] || asset.profit_loss_percent || 0
}

function getClassChange(classData) {
  const field = periodFieldMap[selectedPeriod.value] || 'profit_loss_percent'
  return classData[field] || classData.profit_loss_percent || 0
}

function toggleClassSection(assetClass) {
  collapsedClasses.value[assetClass] = !collapsedClasses.value[assetClass]
}

function getAssetClassName(assetClass) {
  const names = {
    stock: 'Акции', bond: 'Облигации', etf: 'ETF', fund: 'Фонды',
    futures: 'Фьючерсы', options: 'Опционы', currency: 'Валюты',
    crypto: 'Криптовалюта', commodity: 'Товары',
  }
  return names[assetClass] || assetClass
}

function formatNumber(num) {
  if (num === null || num === undefined) return '0'
  return new Intl.NumberFormat('ru-RU', {
    minimumFractionDigits: 0,
    maximumFractionDigits: 2,
  }).format(num)
}
</script>

<style scoped>
.widget {
  background: white;
  border-radius: 16px;
  padding: 24px;
  margin-bottom: 24px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.04);
}

.widget-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 20px;
}

.widget-header h2 {
  font-size: 16px;
  font-weight: 600;
  color: #6b7280;
}

.refresh-btn {
  padding: 8px 16px;
  background: #f0f9ff;
  color: #0284c7;
  border: 1px solid #bae6fd;
  border-radius: 8px;
  font-size: 13px;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.2s;
}

.refresh-btn:hover:not(:disabled) {
  background: #e0f2fe;
}

.refresh-btn:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.empty-state {
  text-align: center;
  padding: 40px;
  color: #6b7280;
}

.empty-hint {
  font-size: 14px;
  color: #9ca3af;
  margin-top: 8px;
}

.asset-classes {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.asset-class-section {
  border: 1px solid #e8e8f0;
  border-radius: 12px;
  overflow: hidden;
}

.asset-class-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 16px;
  background: #fafbfc;
  cursor: pointer;
}

.class-header-left {
  display: flex;
  align-items: center;
  gap: 12px;
}

.collapse-icon {
  font-size: 10px;
  color: #9ca3af;
}

.asset-class-header h3 {
  font-size: 15px;
  font-weight: 600;
  color: #1a1a2e;
}

.asset-count {
  font-size: 13px;
  color: #9ca3af;
}

.class-header-right {
  display: flex;
  align-items: center;
  gap: 16px;
}

.class-yield {
  font-size: 14px;
  font-weight: 600;
  color: #6b7280;
}

.class-value {
  font-size: 14px;
  font-weight: 600;
  color: #1a1a2e;
}

.asset-list {
  border-top: 1px solid #e8e8f0;
}

.asset-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 16px 16px;
  cursor: pointer;
  transition: background 0.2s;
}

.asset-item:hover {
  background: #f9fafb;
}

.asset-item:not(:last-child) {
  border-bottom: 1px solid #f3f4f6;
}

.asset-left {
  flex: 1;
  min-width: 0;
}

.asset-info {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.asset-ticker {
  font-weight: 700;
  color: #1a1a2e;
  font-size: 15px;
  letter-spacing: 0.3px;
}

.asset-name {
  font-size: 13px;
  color: #9ca3af;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.asset-qty {
  font-size: 12px;
  color: #6b7280;
}

.asset-center {
  padding: 0 24px;
  text-align: center;
  transition: transform 0.25s cubic-bezier(0.4, 0, 0.2, 1);
}

.asset-price {
  font-weight: 600;
  color: #1a1a2e;
  font-size: 15px;
  white-space: nowrap;
}

.asset-item:hover .asset-center {
  transform: translateX(-36px);
}

.asset-right {
  display: flex;
  align-items: center;
  gap: 16px;
  transition: transform 0.25s cubic-bezier(0.4, 0, 0.2, 1);
}

.asset-item:hover .asset-right {
  transform: translateX(-36px);
}

.asset-yield {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 2px;
}

.yield-percent {
  font-weight: 700;
  font-size: 14px;
  letter-spacing: 0.3px;
}

.yield-percent.positive {
  color: #16a34a;
}

.yield-percent.negative {
  color: #dc2626;
}

.yield-amount {
  font-size: 12px;
  font-weight: 500;
  color: #6b7280;
}

.yield-amount.positive {
  color: #16a34a;
}

.yield-amount.negative {
  color: #dc2626;
}

.delete-btn {
  width: 32px;
  height: 32px;
  border: none;
  background: #fee2e2;
  color: #dc2626;
  border-radius: 8px;
  font-size: 20px;
  font-weight: 600;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  transition: all 0.25s cubic-bezier(0.4, 0, 0.2, 1);
  opacity: 0;
  transform: translateX(8px);
}

.asset-item:hover .delete-btn {
  opacity: 1;
  transform: translateX(0);
}

.delete-btn:hover {
  background: #dc2626;
  color: white;
  transform: scale(1.05);
}
</style>
