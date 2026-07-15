<template>
  <div class="portfolio-page">
    <!-- Header -->
    <AppHeader active-nav="portfolio">
      <template #extra>
        <HeaderSearch @select="handleSearchSelect" />
      </template>
    </AppHeader>

    <!-- Main Content -->
    <main class="main-content">
      <!-- Portfolio Value Widget -->
      <PortfolioValueWidget 
        :summary="summary" 
        :selected-period="selectedPeriod"
        @period-change="setSelectedPeriod"
      >
        <template #controls>
          <select 
            v-model="selectedPortfolioId" 
            @change="handlePortfolioChange"
            class="portfolio-select"
          >
            <option 
              v-for="portfolio in portfolios" 
              :key="portfolio.id" 
              :value="portfolio.id"
            >
              {{ portfolio.name }}
            </option>
          </select>
          <button class="icon-btn" @click="showCreatePortfolioModal = true" title="Создать портфель">
            +
          </button>
          <button 
            v-if="portfolios.length > 1" 
            class="icon-btn delete" 
            @click="confirmDeletePortfolio" 
            title="Удалить портфель"
          >
            ×
          </button>
        </template>
      </PortfolioValueWidget>

      <!-- Free Funds Widget -->
      <FreeFundsWidget 
        :funds="availableFunds"
        :selected-currency="selectedCurrency"
        :total-free-funds="summary?.free_funds?.total_rub || totalFreeFunds"
        @edit="showEditFundsModal = true"
      />
          
      <!-- Add Asset Button -->
      <AddAssetButton @click="showAddAssetModal = true" />

      <!-- Assets List Widget -->
      <AssetsListWidget 
        :assets-by-class="assetsByClass"
        :loading="portfolioStore.loading"
        @refresh="handleRefreshPrices"
        @asset-click="openAssetModal"
        @delete="handleDeleteAsset"
      />
    </main>

    <!-- Modals -->
    <AddAssetModal 
      :show="showAddAssetModal" 
      :portfolio-id="selectedPortfolioId"
      @close="showAddAssetModal = false"
      @added="onAssetAdded"
    />

    <CreatePortfolioModal 
      :show="showCreatePortfolioModal"
      @close="showCreatePortfolioModal = false"
      @created="onPortfolioCreated"
    />

    <DeletePortfolioModal 
      :show="showDeletePortfolioModal"
      :portfolio-id="portfolioToDelete?.id"
      :portfolio-name="portfolioToDelete?.name"
      @close="showDeletePortfolioModal = false"
      @deleted="onPortfolioDeleted"
    />

    <EditFundsModal 
      :show="showEditFundsModal"
      :portfolio-id="selectedPortfolioId"
      :funds="availableFunds"
      @close="showEditFundsModal = false"
      @updated="onFundsUpdated"
    />

    <DeleteAssetModal 
      :show="showDeleteAssetModal"
      :asset="assetToDelete"
      @close="showDeleteAssetModal = false"
      @confirm="confirmDeleteAsset"
    />

    <!-- Asset Modal -->
    <AssetModal 
      v-if="showAssetModal" 
      :asset="selectedAsset"
      @close="closeAssetModal"
    />
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '../stores/auth'
import { usePortfolioStore } from '../stores/portfolio'
import AssetModal from '../components/AssetModal.vue'
import AppHeader from '../components/AppHeader.vue'
import HeaderSearch from '../components/HeaderSearch.vue'

// Components
import PortfolioValueWidget from '../components/portfolio/PortfolioValueWidget.vue'
import FreeFundsWidget from '../components/portfolio/FreeFundsWidget.vue'
import AssetsListWidget from '../components/portfolio/AssetsListWidget.vue'
import AddAssetButton from '../components/portfolio/AddAssetButton.vue'
import AddAssetModal from '../components/portfolio/AddAssetModal.vue'
import CreatePortfolioModal from '../components/portfolio/CreatePortfolioModal.vue'
import DeletePortfolioModal from '../components/portfolio/DeletePortfolioModal.vue'
import DeleteAssetModal from '../components/DeleteAssetModal.vue'
import EditFundsModal from '../components/portfolio/EditFundsModal.vue'

const router = useRouter()
const authStore = useAuthStore()
const portfolioStore = usePortfolioStore()

const showAssetModal = ref(false)
const showAddAssetModal = ref(false)
const showCreatePortfolioModal = ref(false)
const showDeletePortfolioModal = ref(false)
const showDeleteAssetModal = ref(false)
const showEditFundsModal = ref(false)
const selectedAsset = ref(null)
const portfolioToDelete = ref(null)
const assetToDelete = ref(null)

// Computed
const portfolios = computed(() => portfolioStore.portfolios)
const summary = computed(() => portfolioStore.summary)
const assetsByClass = computed(() => portfolioStore.assetsByClass)
const selectedPortfolioId = computed({
  get: () => portfolioStore.selectedPortfolioId,
  set: (val) => portfolioStore.setSelectedPortfolio(val)
})
const selectedPeriod = computed({
  get: () => portfolioStore.selectedPeriod,
  set: (val) => portfolioStore.setSelectedPeriod(val)
})
const selectedCurrency = computed({
  get: () => portfolioStore.selectedCurrency,
  set: (val) => portfolioStore.setSelectedCurrency(val)
})
const totalFreeFunds = computed(() => portfolioStore.totalFreeFunds)
const availableFunds = computed(() => portfolioStore.freeFunds)

// Handlers
function handleSearchSelect(asset) {
  // Open asset modal with selected asset from search
  openAssetModal({
    ...asset,
    quantity: 0,
    average_price: asset.last_price,
    current_price: asset.last_price,
    current_value: 0,
    profit_loss: 0,
    profit_loss_percent: 0,
  })
}

function openAssetModal(asset) {
  selectedAsset.value = asset
  showAssetModal.value = true
}

function closeAssetModal() {
  showAssetModal.value = false
  selectedAsset.value = null
}

function handlePortfolioChange() {
  portfolioStore.setSelectedPortfolio(selectedPortfolioId.value)
}

function setSelectedPeriod(period) {
  portfolioStore.setSelectedPeriod(period)
}

function confirmDeletePortfolio() {
  const currentPortfolio = portfolios.value.find(p => p.id === selectedPortfolioId.value)
  if (!currentPortfolio) return
  if (portfolios.value.length <= 1) {
    alert('Нельзя удалить единственный портфель')
    return
  }
  portfolioToDelete.value = currentPortfolio
  showDeletePortfolioModal.value = true
}

async function handleRefreshPrices() {
  await portfolioStore.refreshPricesFromMOEX()
}

async function handleDeleteAsset(asset) {
  // Open confirmation modal instead of using alert
  assetToDelete.value = asset
  showDeleteAssetModal.value = true
}

async function confirmDeleteAsset(asset) {
  try {
    await portfolioStore.deleteAsset(asset)
    showDeleteAssetModal.value = false
    assetToDelete.value = null
    // Refresh data after deletion
    await portfolioStore.fetchAllData()
  } catch (err) {
    console.error('Error deleting asset:', err)
    alert('Не удалось удалить актив')
  }
}

async function handleLogout() {
  authStore.logout()
  router.push('/login')
}

// Modal callbacks
async function onAssetAdded() {
  await portfolioStore.fetchAllData()
}

function onPortfolioCreated() {
  // Portfolio already created in modal
}

function onPortfolioDeleted() {
  portfolioToDelete.value = null
}

function onFundsUpdated() {
  // Funds already updated in modal
}

onMounted(async () => {
  await portfolioStore.fetchAllData()
})
</script>

<style scoped>
.portfolio-page {
  min-height: 100vh;
  background: #f5f7fa;
}

.main-content {
  padding: 24px 32px;
  max-width: 1400px;
  margin: 0 auto;
}

.portfolio-select {
  padding: 8px 12px;
  border: 2px solid #e8e8f0;
  border-radius: 8px;
  font-size: 14px;
}

.icon-btn {
  width: 32px;
  height: 32px;
  border: 2px solid #e8e8f0;
  background: white;
  border-radius: 8px;
  font-size: 18px;
  color: #4f46e5;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  transition: all 0.2s;
}

.icon-btn:hover {
  background: #4f46e5;
  border-color: #4f46e5;
  color: white;
}

.icon-btn.delete {
  color: #dc2626;
  border-color: #fecaca;
}

.icon-btn.delete:hover {
  background: #dc2626;
  border-color: #dc2626;
  color: white;
}
</style>
