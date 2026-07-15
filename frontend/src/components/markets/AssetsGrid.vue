<template>
  <section class="assets-list">
    <div v-if="loading" class="loading">Загрузка...</div>
    
    <div v-else-if="error" class="error-message">{{ error }}</div>
    
    <div v-else-if="assets.length === 0" class="empty-state">
      <p>Нет активов для отображения</p>
    </div>
    
    <div v-else class="assets-grid">
      <AssetCard 
        v-for="asset in assets" 
        :key="asset.ticker"
        :asset="asset"
        :is-bond="isBond"
        :in-portfolio="isInPortfolio(asset.ticker)"
        @click="$emit('assetClick', asset)"
      />
      
      <!-- Sentinel element for infinite scroll -->
      <div ref="loadMoreTrigger" class="load-more-trigger">
        <div v-if="loadingMore" class="loading-more">
          Загрузка дополнительных активов...
        </div>
        <div v-else-if="!hasMore && assets.length > 0" class="no-more">
          Все активы загружены
        </div>
      </div>
    </div>
  </section>
</template>

<script setup>
import { ref, watch, onMounted, nextTick, onUnmounted } from 'vue'
import AssetCard from './AssetCard.vue'

const props = defineProps({
  assets: {
    type: Array,
    default: () => []
  },
  loading: {
    type: Boolean,
    default: false
  },
  loadingMore: {
    type: Boolean,
    default: false
  },
  error: {
    type: String,
    default: ''
  },
  hasMore: {
    type: Boolean,
    default: true
  },
  isBond: {
    type: Boolean,
    default: false
  },
  portfolioTickers: {
    type: Set,
    default: () => new Set()
  }
})

const emit = defineEmits(['loadMore', 'assetClick'])

const loadMoreTrigger = ref(null)
let observer = null

function isInPortfolio(ticker) {
  return props.portfolioTickers.has(ticker)
}

function setupObserver() {
  if (observer) observer.disconnect()
  
  observer = new IntersectionObserver((entries) => {
    if (entries[0].isIntersecting && props.hasMore && !props.loadingMore) {
      emit('loadMore')
    }
  }, {
    rootMargin: '100px'
  })
  
  if (loadMoreTrigger.value) {
    observer.observe(loadMoreTrigger.value)
  }
}

// Перенастраиваем observer при изменении assets
watch(() => props.assets, () => {
  nextTick(() => {
    setupObserver()
  })
}, { deep: true })

onMounted(() => {
  nextTick(() => {
    setupObserver()
  })
})

onUnmounted(() => {
  if (observer) {
    observer.disconnect()
  }
})
</script>

<style scoped>
.loading {
  text-align: center;
  padding: 40px;
  color: #6b7280;
}

.error-message {
  text-align: center;
  padding: 20px;
  color: #dc2626;
  background: #fee2e2;
  border-radius: 8px;
  margin-bottom: 16px;
}

.empty-state {
  text-align: center;
  padding: 40px;
  color: #6b7280;
}

.assets-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
  gap: 16px;
}

.load-more-trigger {
  grid-column: 1 / -1;
  padding: 20px;
  text-align: center;
}

.loading-more {
  color: #6b7280;
  font-size: 14px;
}

.no-more {
  color: #9ca3af;
  font-size: 14px;
}
</style>
