import { readFileSync } from 'node:fs'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import assert from 'node:assert/strict'
import test from 'node:test'

const root = resolve(dirname(fileURLToPath(import.meta.url)), '../..')

function readSource(relativePath) {
  return readFileSync(resolve(root, relativePath), 'utf8')
}

test('create portfolio modal validates non-empty name and sends clean portfolio fields', () => {
  const source = readSource('src/components/portfolio/CreatePortfolioModal.vue')

  assert.match(source, /@submit\.prevent="handleSubmit"/)
  assert.match(source, /v-model="form\.name"/)
  assert.match(source, /v-model="form\.description"/)
  assert.match(source, /v-model="form\.is_default"/)
  assert.match(source, /if \(!form\.name\.trim\(\)\)/)
  assert.match(source, /await portfolioStore\.createPortfolio\(\{/)
  assert.match(source, /name:\s*form\.name\.trim\(\)/)
  assert.match(source, /description:\s*form\.description\?\.trim\(\) \|\| null/)
  assert.match(source, /is_default:\s*form\.is_default/)
  assert.match(source, /emit\('created'\)/)
})

test('free funds modal loads currency rates and rejects negative amounts at input level', () => {
  const source = readSource('src/components/portfolio/EditFundsModal.vue')

  assert.match(source, /api\.get\('\/market\/currency-rates'\)/)
  assert.match(source, /portfolioStore\.fetchFreeFundsEntries\(props\.portfolioId\)/)
  assert.match(source, /portfolioStore\.addFreeFundsEntry\(props\.portfolioId,\s*\{/)
  assert.match(source, /const currency = String\(form\.currency \|\| ''\)\.toUpperCase\(\)/)
  assert.match(source, /await portfolioStore\.addFreeFundsEntry\(props\.portfolioId,\s*\{[\s\S]*currency,/)
  assert.match(source, /amount:\s*Number\(form\.amount \|\| 0\)/)
  assert.match(source, /type="number" step="0\.01" min="0"/)
  assert.match(source, /emit\('updated'\)/)
})

test('assets list displays quantities, average price, value, P/L and supports refresh/delete events', () => {
  const source = readSource('src/components/portfolio/AssetsListWidget.vue')

  assert.match(source, /@click="\$emit\('refresh'\)"/)
  assert.match(source, /@click="\$emit\('assetClick', asset\)"/)
  assert.match(source, /@click\.stop="\$emit\('delete', asset\)"/)
  assert.match(source, /asset\.quantity/)
  assert.match(source, /asset\.average_price/)
  assert.match(source, /asset\.current_value/)
  assert.match(source, /asset\.profit_loss/)
  assert.match(source, /periodFieldMap/)
  assert.match(source, /'1d': 'change_1d'/)
  assert.match(source, /'all': 'profit_loss_percent'/)
  assert.match(source, /toggleClassSection/)
})

test('asset modal loads market quote, daily prices, payments and interactive chart tooltips', () => {
  const source = readSource('src/components/AssetModal.vue')

  assert.match(source, /marketStore\.fetchAssetData\(props\.asset\.ticker\)/)
  assert.match(source, /marketStore\.fetchSecurityDailyPrices\(props\.asset\.ticker, period\)/)
  assert.match(source, /api\.get\(`\/market\/securities\/\$\{encodeURIComponent\(props\.asset\.ticker\)\}\/payments`/)
  assert.match(source, /params:\s*\{[\s\S]*kind,[\s\S]*limit:\s*PAYMENTS_PAGE_SIZE,[\s\S]*offset:/)
  assert.match(source, /new Chart\(ctx,\s*\{/)
  assert.match(source, /type:\s*'line'/)
  assert.match(source, /tooltip:\s*\{[\s\S]*callbacks:/)
  assert.match(source, /formatXAxisTick\(labels, idx, period\)/)
  assert.match(source, /changeChartPeriod\(period\)/)
  assert.match(source, /chartInstance\.value\.destroy|disposeChart/)
})

test('markets view filters classes, searches instruments, paginates and marks portfolio tickers', () => {
  const source = readSource('src/views/MarketsView.vue')

  assert.match(source, /selectedClass = ref\('stock'\)/)
  assert.match(source, /api\.get\(`\/market\/by-class\/\$\{assetClass\}`/)
  assert.match(source, /api\.get\('\/market\/by-class\/etf'/)
  assert.match(source, /api\.get\('\/market\/by-class\/fund'/)
  assert.match(source, /offset:\s*currentOffset\.value/)
  assert.match(source, /hasMore\.value/)
  assert.match(source, /portfolioTickers = computed/)
  assert.match(source, /handleSearchSelect\(asset\)/)
  assert.match(source, /openAssetModal\(asset\)/)
})

test('analytics tabs cover overview, risk, diversification, income, performance, dividends and coupons', () => {
  const tabs = readSource('src/components/analytics/AnalyticsTabs.vue')

  for (const id of ['overview', 'risk', 'diversification', 'income', 'performance', 'dividends', 'coupons']) {
    assert.ok(tabs.includes(`id: '${id}'`), `${id} tab exists`)
  }

  assert.match(tabs, /modelValue/)
  assert.match(tabs, /emit\('update:modelValue', tab\.id\)/)
})

test('performance section supports heatmap, table, distribution, sorting and export', () => {
  const source = readSource('src/components/analytics/PerformanceSection.vue')

  assert.match(source, /viewMode" class="sort-select"/)
  assert.match(source, /<option value="heatmap">/)
  assert.match(source, /<option value="table">/)
  assert.match(source, /<option value="distribution">/)
  assert.match(source, /sortBy/)
  assert.match(source, /profit_loss_percent/)
  assert.match(source, /getHeatmapColor/)
  assert.match(source, /squarifyTreemap/)
  assert.match(source, /classDistribution = computed/)
  assert.match(source, /returnBuckets = computed/)
  assert.match(source, /exportCurrentViewCsv/)
})

test('income, dividends and coupons sections render expected yields and payment calendars', () => {
  const income = readSource('src/components/analytics/IncomeSection.vue')
  const dividends = readSource('src/components/analytics/DividendsSection.vue')
  const coupons = readSource('src/components/analytics/CouponsSection.vue')

  assert.match(income, /data\.total_income\?\.annual/)
  assert.match(income, /data\.total_income\?\.monthly/)
  assert.match(income, /data\.total_income\?\.portfolio_yield/)
  assert.match(income, /data\.dividends\?\.assets/)
  assert.match(income, /data\.coupons\?\.assets/)

  assert.match(dividends, /formatPaymentDate/)
  assert.match(dividends, /data\.total_dividends/)
  assert.match(dividends, /@change="\$emit\('yearChange', year\)"/)
  assert.match(dividends, /v-for="\(dividend, idx\) in data\.dividends"/)

  assert.match(coupons, /formatPaymentDate/)
  assert.match(coupons, /data\.total_coupons/)
  assert.match(coupons, /@change="\$emit\('yearChange', year\)"/)
  assert.match(coupons, /v-for="\(coupon, idx\) in data\.coupons"/)
})

test('portfolio page wires modals and refresh actions to store operations', () => {
  const source = readSource('src/views/PortfolioView.vue')

  assert.match(source, /CreatePortfolioModal/)
  assert.match(source, /AddAssetModal/)
  assert.match(source, /DeletePortfolioModal/)
  assert.match(source, /DeleteAssetModal/)
  assert.match(source, /EditFundsModal/)
  assert.match(source, /PortfolioValueWidget/)
  assert.match(source, /FreeFundsWidget/)
  assert.match(source, /AssetsListWidget/)
  assert.match(source, /portfolioStore\.refreshPricesFromMOEX\(\)/)
  assert.match(source, /portfolioStore\.deleteAsset\(asset\)/)
  assert.match(source, /portfolioStore\.fetchAllData\(\)/)
  assert.match(source, /portfolioStore\.setSelectedPortfolio/)
  assert.match(source, /portfolioStore\.setSelectedPeriod/)
})
