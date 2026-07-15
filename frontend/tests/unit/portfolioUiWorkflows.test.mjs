import { readFileSync } from 'node:fs'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import assert from 'node:assert/strict'
import test from 'node:test'

const root = resolve(dirname(fileURLToPath(import.meta.url)), '../..')

function readSource(relativePath) {
  return readFileSync(resolve(root, relativePath), 'utf8')
}

test('protected application routes require authentication and API sends JWT token', () => {
  const router = readSource('src/router/index.js')
  const api = readSource('src/services/api.js')

  assert.match(router, /path:\s*'\/portfolio'[\s\S]*meta:\s*\{\s*requiresAuth:\s*true\s*\}/)
  assert.match(router, /path:\s*'\/markets'[\s\S]*meta:\s*\{\s*requiresAuth:\s*true\s*\}/)
  assert.match(router, /path:\s*'\/analytics'[\s\S]*meta:\s*\{\s*requiresAuth:\s*true\s*\}/)
  assert.match(router, /to\.meta\.requiresAuth\s*&&\s*!authStore\.isAuthenticated/)
  assert.match(router, /next\('\/login'\)/)
  assert.match(router, /to\.meta\.guest\s*&&\s*authStore\.isAuthenticated/)
  assert.match(router, /next\('\/portfolio'\)/)

  assert.match(api, /localStorage\.getItem\('access_token'\)/)
  assert.match(api, /config\.headers\.Authorization\s*=\s*`Bearer \$\{token\}`/)
  assert.match(api, /error\.response\?\.status\s*===\s*401/)
  assert.match(api, /axios\.post\('\/api\/auth\/refresh'/)
})

test('registration and invalid authorization flows call backend auth endpoints', () => {
  const authStore = readSource('src/stores/auth.js')
  const registerView = readSource('src/views/RegisterView.vue')
  const loginView = readSource('src/views/LoginView.vue')

  assert.match(authStore, /api\.post\('\/auth\/register'/)
  assert.match(authStore, /api\.post\('\/auth\/login'/)
  assert.match(authStore, /localStorage\.setItem\('access_token'/)
  assert.match(authStore, /localStorage\.setItem\('refresh_token'/)
  assert.match(authStore, /api\.get\('\/users\/me'\)/)

  assert.match(registerView, /@submit\.prevent="handleRegister"/)
  assert.match(registerView, /await authStore\.register/)
  assert.match(loginView, /@submit\.prevent="handleLogin"/)
  assert.match(loginView, /await authStore\.login/)
  assert.match(loginView, /catch\s*\([^)]*\)\s*\{[\s\S]*error\.value/)
})

test('add asset modal searches instruments and posts normalized asset payload', () => {
  const addAsset = readSource('src/components/portfolio/AddAssetModal.vue')

  assert.match(addAsset, /api\.get\('\/market\/search'/)
  assert.match(addAsset, /api\.post\('\/portfolio\/assets'/)
  assert.match(addAsset, /ticker:\s*form\.ticker\.trim\(\)\.toUpperCase\(\)/)
  assert.match(addAsset, /portfolio_id:\s*props\.portfolioId/)
  assert.match(addAsset, /quantity:\s*form\.quantity/)
  assert.match(addAsset, /average_price:\s*form\.average_price/)
  assert.match(addAsset, /v-model\.number="form\.quantity"[\s\S]*type="number"[\s\S]*min="0"/)
  assert.match(addAsset, /v-model\.number="form\.average_price"[\s\S]*type="number"[\s\S]*min="0"/)
})

test('portfolio store updates market data and recalculates totals after structure changes', () => {
  const portfolioStore = readSource('src/stores/portfolio.js')

  assert.match(portfolioStore, /api\.post\('\/portfolio'/)
  assert.match(portfolioStore, /api\.delete\(`\/portfolio\/\$\{portfolioId\}`\)/)
  assert.match(portfolioStore, /api\.delete\(`\/portfolio\/assets\/\$\{id\}`\)/)
  assert.match(portfolioStore, /api\.patch\(`\/portfolio\/\$\{portfolioId\}\/free-funds`/)
  assert.match(portfolioStore, /api\.post\(`\/portfolio\/\$\{portfolioId\}\/free-funds\/entries`/)
  assert.match(portfolioStore, /api\.get\(`\/market\/securities\/\$\{ticker\}`/)
  assert.match(portfolioStore, /await fetchPortfolioSummary\(selectedPortfolioId\.value/)
  assert.match(portfolioStore, /await fetchAssetsByClass\(selectedPortfolioId\.value/)
  assert.match(portfolioStore, /current_value\s*=\s*newPrice\s*\*\s*quantity/)
})

test('analytics view requests all analytical datasets from backend and reloads on portfolio changes', () => {
  const analytics = readSource('src/views/AnalyticsView.vue')

  for (const endpoint of [
    '/analytics/overview',
    '/analytics/history',
    '/analytics/risk-analysis',
    '/analytics/risk-comparison',
    '/analytics/diversification',
    '/analytics/income',
    '/analytics/performance',
    '/analytics/dividends',
    '/analytics/coupons',
  ]) {
    assert.ok(analytics.includes(endpoint), `${endpoint} is requested`)
  }

  assert.match(analytics, /api\.get\(`\/analytics\/asset\/\$\{selectedAssetTicker\.value\}\/history`/)
  assert.match(analytics, /watch\(selectedPortfolioId,\s*\(\)\s*=>\s*\{[\s\S]*loadAllData\(\)/)
  assert.match(analytics, /@ticker-change="selectedAssetTicker = \$event; loadAssetHistory\(\)"/)
  assert.match(analytics, /@period-change="chartPeriod = \$event; loadAssetHistory\(\)"/)
})

test('portfolio value chart has timeline, scaling, period controls, and sharpe calculation', () => {
  const chart = readSource('src/components/analytics/ChartSection.vue')

  assert.match(chart, /<svg viewBox="0 0 800 300" class="chart-svg">/)
  assert.match(chart, /const normalizedSeries = computed/)
  assert.match(chart, /const linePath = computed/)
  assert.match(chart, /const areaPath = computed/)
  assert.match(chart, /const overlayPath = computed/)
  assert.match(chart, /const sharpeRatio = computed/)
  assert.match(chart, /Math\.sqrt\(252\)/)
  assert.match(chart, /const vals = data\.map\(\(d\) => d\.value\)/)
  assert.match(chart, /const minPrice = Math\.min\(\.\.\.vals\)/)
  assert.match(chart, /const maxPrice = Math\.max\(\.\.\.vals\)/)
  assert.match(chart, /<option value="1D">/)
  assert.match(chart, /<option value="All">/)
})

test('asset allocation donut calculates shares, colors, legend, and click interaction', () => {
  const diversification = readSource('src/components/analytics/DiversificationSection.vue')
  const overview = readSource('src/components/analytics/OverviewSection.vue')

  for (const source of [diversification, overview]) {
    assert.match(source, /const donutSegments = computed/)
    assert.match(source, /const circumference = 2 \* Math\.PI/)
    assert.match(source, /const share = Number\(x\.weight \|\| 0\) \/ 100/)
    assert.match(source, /stroke-dasharray/)
    assert.match(source, /getClassColor/)
    assert.match(source, /class="legend"/)
  }

  assert.match(diversification, /@click="handleDonutSegmentClick\(seg\)"/)
  assert.match(diversification, /emit\('open-chart', ticker\)/)
  assert.match(diversification, /viewMode\.value === 'currency'/)
  assert.match(diversification, /viewMode\.value === 'positions'/)
})

test('risk analytics renders volatility, VaR, diversification risks, and stress scenarios', () => {
  const risk = readSource('src/components/analytics/RiskSection.vue')
  const overview = readSource('src/components/analytics/OverviewSection.vue')

  assert.match(risk, /data\.portfolio_metrics\?\.volatility/)
  assert.match(risk, /data\.portfolio_metrics\?\.var_95/)
  assert.match(risk, /data\.portfolio_metrics\?\.max_loss_95/)
  assert.match(risk, /data\.risk_distribution\?\.very_high/)
  assert.match(risk, /data\.risk_distribution\?\.high/)
  assert.match(risk, /data\.risk_distribution\?\.medium/)
  assert.match(risk, /data\.risk_distribution\?\.low/)
  assert.match(risk, /const radarPolygon = computed/)
  assert.match(risk, /const stressLoss = computed/)
  assert.match(risk, /const stressVar95 = computed/)
  assert.match(risk, /v-model\.number="stressDropPct"/)
  assert.match(risk, /min="0" max="35"/)

  assert.match(overview, /const scenarioImpact = computed/)
  assert.match(overview, /v-model\.number="marketShock"/)
  assert.match(overview, /v-model\.number="fxShock"/)
})
