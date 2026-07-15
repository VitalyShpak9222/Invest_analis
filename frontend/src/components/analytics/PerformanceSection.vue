<template>
  <section class="section">
    <div class="section-header">
      <h2>Производительность активов</h2>
      <div class="header-controls">
        <select v-model="viewMode" class="sort-select">
          <option value="heatmap">Тепловая карта</option>
          <option value="table">Таблица</option>
          <option value="distribution">Распределение</option>
        </select>
        <select v-model="sortBy" class="sort-select">
          <option value="profit_loss_percent">Сортировка: доходность %</option>
          <option value="profit_loss">Сортировка: P/L ₽</option>
          <option value="current_value">Сортировка: стоимость</option>
          <option value="price_change_percent">Сортировка: дневной %</option>
        </select>
        <button class="toggle-btn" @click="sortDesc = !sortDesc">
          {{ sortDesc ? 'По убыванию' : 'По возрастанию' }}
        </button>
        <button class="toggle-btn" @click="exportCurrentViewCsv">
          Экспорт CSV
        </button>
      </div>
    </div>

    <div class="quick-kpis">
      <div class="kpi-item">
        <span>Активов</span>
        <strong>{{ sortedAssets.length }}</strong>
      </div>
      <div class="kpi-item">
        <span>Плюсовых</span>
        <strong class="positive">{{ winners }}</strong>
      </div>
      <div class="kpi-item">
        <span>Минусовых</span>
        <strong class="negative">{{ losers }}</strong>
      </div>
      <div class="kpi-item">
        <span>Median P/L %</span>
        <strong>{{ medianReturn.toFixed(2) }}%</strong>
      </div>
    </div>
    
    <div v-if="viewMode === 'heatmap'" ref="heatmapContainerRef" class="heatmap-container viz-panel">
      <div
        v-for="tile in heatmapTiles"
        :key="`${tile.asset.portfolio_id ?? ''}-${tile.asset.ticker}`"
        class="heatmap-cell"
        :class="{ 'is-small': tile.w < 160 || tile.h < 84, 'is-tiny': tile.w < 110 || tile.h < 60 }"
        :style="{
          left: tile.x + 'px',
          top: tile.y + 'px',
          width: tile.w + 'px',
          height: tile.h + 'px',
          backgroundColor: getHeatmapColor(tile.asset.profit_loss_percent),
        }"
        @click="!tile.asset.is_aggregated && $emit('assetClick', tile.asset)"
      >
        <div class="cell-ticker">{{ tile.asset.ticker }}</div>
        <div class="cell-name">{{ tile.asset.name }}</div>
        <div class="cell-value" :class="tile.asset.profit_loss >= 0 ? 'positive' : 'negative'">
          {{ tile.asset.profit_loss >= 0 ? '+' : '' }}{{ formatNumber(tile.asset.profit_loss) }} ₽
        </div>
        <div class="cell-percent" :class="tile.asset.profit_loss_percent >= 0 ? 'positive' : 'negative'">
          {{ tile.asset.profit_loss_percent >= 0 ? '+' : '' }}{{ tile.asset.profit_loss_percent.toFixed(2) }}%
        </div>
      </div>
      
      <div v-if="assets.length === 0" class="empty-state">
        <p>Нет данных о производительности</p>
        <p class="empty-hint">Добавьте активы в портфель</p>
      </div>
    </div>

    <div v-else-if="viewMode === 'table'" class="table-wrap viz-panel">
      <table class="perf-table">
        <thead>
          <tr>
            <th>Тикер</th>
            <th>Название</th>
            <th>Класс</th>
            <th>Стоимость</th>
            <th>P/L ₽</th>
            <th>P/L %</th>
            <th>День %</th>
          </tr>
        </thead>
        <tbody>
          <tr
            v-for="asset in sortedAssets"
            :key="'tbl-' + `${asset.portfolio_id ?? ''}-${asset.ticker}`"
            @click="$emit('assetClick', asset)"
          >
            <td>{{ asset.ticker }}</td>
            <td>{{ asset.name }}</td>
            <td>{{ asset.asset_class }}</td>
            <td>{{ formatNumber(asset.current_value) }} ₽</td>
            <td :class="asset.profit_loss >= 0 ? 'positive' : 'negative'">
              {{ asset.profit_loss >= 0 ? '+' : '' }}{{ formatNumber(asset.profit_loss) }}
            </td>
            <td :class="asset.profit_loss_percent >= 0 ? 'positive' : 'negative'">
              {{ asset.profit_loss_percent >= 0 ? '+' : '' }}{{ asset.profit_loss_percent.toFixed(2) }}%
            </td>
            <td :class="asset.price_change_percent >= 0 ? 'positive' : 'negative'">
              {{ asset.price_change_percent >= 0 ? '+' : '' }}{{ Number(asset.price_change_percent || 0).toFixed(2) }}%
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <div v-else class="distribution-wrap viz-panel">
      <h3 class="mini-title">Распределение доходности по классам</h3>
      <div class="class-bars">
        <div class="class-row" v-for="row in classDistribution" :key="row.asset_class">
          <span class="class-name">{{ row.asset_class }}</span>
          <div class="class-track">
            <div class="class-fill" :style="{ width: row.weight.toFixed(1) + '%' }"></div>
          </div>
          <span class="class-val">{{ row.weight.toFixed(1) }}%</span>
          <span :class="row.returnPct >= 0 ? 'positive' : 'negative'">{{ row.returnPct.toFixed(2) }}%</span>
        </div>
      </div>
      <h3 class="mini-title">Гистограмма P/L %</h3>
      <div class="histogram">
        <div class="hist-col" v-for="b in returnBuckets" :key="b.label">
          <div class="hist-bar-wrap">
            <div class="hist-bar" :style="{ height: b.height + '%' }"></div>
          </div>
          <span class="hist-label">{{ b.label }}</span>
        </div>
      </div>
    </div>

    <div class="heatmap-legend">
      <span class="legend-label">Падение</span>
      <div class="legend-gradient"></div>
      <span class="legend-label">Рост</span>
    </div>
  </section>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'

const props = defineProps({
  assets: {
    type: Array,
    default: () => []
  }
})

defineEmits(['assetClick'])
const sortBy = ref('profit_loss_percent')
const sortDesc = ref(true)
const viewMode = ref('heatmap')
const PERF_PREFS_KEY = 'analytics.performance.prefs.v1'
const heatmapContainerRef = ref(null)
const heatmapSize = ref({ width: 0, height: 0 })
let resizeObserver = null

try {
  const raw = localStorage.getItem(PERF_PREFS_KEY)
  if (raw) {
    const saved = JSON.parse(raw)
    if (saved?.sortBy) sortBy.value = saved.sortBy
    if (typeof saved?.sortDesc === 'boolean') sortDesc.value = saved.sortDesc
    if (saved?.viewMode) viewMode.value = saved.viewMode
  }
} catch (_) {
  /* ignore storage errors */
}

watch([sortBy, sortDesc, viewMode], () => {
  try {
    localStorage.setItem(
      PERF_PREFS_KEY,
      JSON.stringify({
        sortBy: sortBy.value,
        sortDesc: sortDesc.value,
        viewMode: viewMode.value,
      })
    )
  } catch (_) {
    /* ignore storage errors */
  }
})

const sortedAssets = computed(() => {
  const data = [...(props.assets || [])]
  data.sort((a, b) => {
    const av = Number(a?.[sortBy.value] || 0)
    const bv = Number(b?.[sortBy.value] || 0)
    return sortDesc.value ? bv - av : av - bv
  })
  return data
})

const winners = computed(() => sortedAssets.value.filter((a) => Number(a.profit_loss || 0) > 0).length)
const losers = computed(() => sortedAssets.value.filter((a) => Number(a.profit_loss || 0) < 0).length)
const medianReturn = computed(() => {
  const arr = sortedAssets.value.map((a) => Number(a.profit_loss_percent || 0)).sort((a, b) => a - b)
  if (!arr.length) return 0
  const mid = Math.floor(arr.length / 2)
  return arr.length % 2 ? arr[mid] : (arr[mid - 1] + arr[mid]) / 2
})

const classDistribution = computed(() => {
  const total = sortedAssets.value.reduce((s, a) => s + Number(a.current_value || 0), 0)
  const by = {}
  for (const a of sortedAssets.value) {
    const k = a.asset_class || 'other'
    if (!by[k]) by[k] = { asset_class: k, value: 0, cost: 0 }
    by[k].value += Number(a.current_value || 0)
    by[k].cost += Number(a.cost || 0)
  }
  return Object.values(by).map((x) => ({
    ...x,
    weight: total ? (x.value / total) * 100 : 0,
    returnPct: x.cost ? ((x.value - x.cost) / x.cost) * 100 : 0,
  })).sort((a, b) => b.weight - a.weight)
})

const returnBuckets = computed(() => {
  const bins = [
    { label: '< -20%', min: -Infinity, max: -20, count: 0 },
    { label: '-20..-5', min: -20, max: -5, count: 0 },
    { label: '-5..0', min: -5, max: 0, count: 0 },
    { label: '0..5', min: 0, max: 5, count: 0 },
    { label: '5..20', min: 5, max: 20, count: 0 },
    { label: '> 20%', min: 20, max: Infinity, count: 0 },
  ]
  for (const a of sortedAssets.value) {
    const v = Number(a.profit_loss_percent || 0)
    const b = bins.find((x) => v >= x.min && v < x.max) || bins[bins.length - 1]
    b.count += 1
  }
  const maxCount = Math.max(1, ...bins.map((b) => b.count))
  return bins.map((b) => ({ ...b, height: (b.count / maxCount) * 100 }))
})

const heatmapTiles = computed(() => {
  const width = Math.max(0, Number(heatmapSize.value.width || 0))
  const height = Math.max(0, Number(heatmapSize.value.height || 0))
  if (!width || !height || !sortedAssets.value.length) return []

  const weighted = sortedAssets.value
    .map((asset) => ({ asset, value: Math.max(0, Number(asset.current_value || 0)) }))
    .filter((item) => item.value > 0)
    .sort((a, b) => b.value - a.value)

  if (!weighted.length) return []

  const grouped = groupSmallAssetsForHeatmap(weighted, width * height)
  return squarifyTreemap(grouped, 0, 0, width, height)
})

function groupSmallAssetsForHeatmap(weightedAssets, totalArea) {
  const totalValue = weightedAssets.reduce((sum, item) => sum + item.value, 0)
  if (!totalValue || weightedAssets.length <= 3) return weightedAssets

  const minTileAreaPx = Math.max(1800, totalArea * 0.008) // ~0.8% карты или минимум в пикселях
  const minValueForOwnTile = (minTileAreaPx / totalArea) * totalValue

  const regular = []
  const tiny = []
  for (const item of weightedAssets) {
    if (item.value < minValueForOwnTile) tiny.push(item)
    else regular.push(item)
  }

  // Если группировать нечего или почти всё попадет в "остальное" — оставляем как есть.
  if (!tiny.length || regular.length < 2) return weightedAssets

  const aggregated = aggregateAsOtherTile(tiny)
  return [...regular, aggregated]
}

function aggregateAsOtherTile(items) {
  const currentValue = items.reduce((s, i) => s + Number(i.asset.current_value || i.value || 0), 0)
  const profitLoss = items.reduce((s, i) => s + Number(i.asset.profit_loss || 0), 0)
  const cost = items.reduce((s, i) => s + Number(i.asset.cost || 0), 0)
  const weightedPriceChange = currentValue
    ? items.reduce((s, i) => s + Number(i.asset.price_change_percent || 0) * Number(i.asset.current_value || i.value || 0), 0) / currentValue
    : 0

  return {
    value: currentValue,
    asset: {
      ticker: 'OTHER',
      name: 'Остальное',
      asset_class: 'other',
      current_value: currentValue,
      cost,
      profit_loss: profitLoss,
      profit_loss_percent: cost > 0 ? (profitLoss / cost) * 100 : 0,
      price_change_percent: weightedPriceChange,
      is_aggregated: true,
    },
  }
}

function squarifyTreemap(items, x, y, width, height) {
  if (!items.length || width <= 0 || height <= 0) return []
  const totalValue = items.reduce((sum, item) => sum + item.value, 0)
  if (totalValue <= 0) return []

  const totalArea = width * height
  const nodes = items.map((item) => ({
    asset: item.asset,
    area: (item.value / totalValue) * totalArea,
  }))

  const rects = []
  squarify(nodes, [], Math.min(width, height), { x, y, w: width, h: height }, rects)
  return rects
}

function squarify(nodes, row, shortSide, rect, out) {
  if (!nodes.length) {
    if (row.length) layoutRow(row, rect, out)
    return
  }

  const next = nodes[0]
  const newRow = [...row, next]

  if (!row.length || worstAspectRatio(newRow, shortSide) <= worstAspectRatio(row, shortSide)) {
    squarify(nodes.slice(1), newRow, shortSide, rect, out)
    return
  }

  const remainingRect = layoutRow(row, rect, out)
  squarify(nodes, [], Math.min(remainingRect.w, remainingRect.h), remainingRect, out)
}

function worstAspectRatio(row, shortSide) {
  if (!row.length || shortSide <= 0) return Number.POSITIVE_INFINITY
  const areas = row.map((n) => n.area).filter((a) => a > 0)
  if (!areas.length) return Number.POSITIVE_INFINITY
  const sum = areas.reduce((s, a) => s + a, 0)
  const maxA = Math.max(...areas)
  const minA = Math.min(...areas)
  const s2 = shortSide * shortSide
  return Math.max((s2 * maxA) / (sum * sum), (sum * sum) / (s2 * minA))
}

function layoutRow(row, rect, out) {
  const rowArea = row.reduce((s, n) => s + n.area, 0)
  if (rowArea <= 0 || rect.w <= 0 || rect.h <= 0) return rect

  // Для широких областей укладываем "ряд" в колонку, чтобы избежать полос.
  // Это делает плитки визуально ближе к классическим биржевым treemap-блокам.
  const horizontal = rect.w < rect.h
  if (horizontal) {
    const rowHeight = rowArea / rect.w
    let cx = rect.x
    for (let i = 0; i < row.length; i += 1) {
      const isLast = i === row.length - 1
      const rw = isLast ? (rect.x + rect.w - cx) : row[i].area / rowHeight
      out.push({
        asset: row[i].asset,
        x: cx,
        y: rect.y,
        w: Math.max(0, rw),
        h: Math.max(0, rowHeight),
      })
      cx += rw
    }
    return {
      x: rect.x,
      y: rect.y + rowHeight,
      w: rect.w,
      h: Math.max(0, rect.h - rowHeight),
    }
  }

  const rowWidth = rowArea / rect.h
  let cy = rect.y
  for (let i = 0; i < row.length; i += 1) {
    const isLast = i === row.length - 1
    const rh = isLast ? (rect.y + rect.h - cy) : row[i].area / rowWidth
    out.push({
      asset: row[i].asset,
      x: rect.x,
      y: cy,
      w: Math.max(0, rowWidth),
      h: Math.max(0, rh),
    })
    cy += rh
  }
  return {
    x: rect.x + rowWidth,
    y: rect.y,
    w: Math.max(0, rect.w - rowWidth),
    h: rect.h,
  }
}

function updateHeatmapSize() {
  const el = heatmapContainerRef.value
  if (!el) return
  heatmapSize.value = {
    width: Math.max(0, Math.floor(el.clientWidth)),
    height: Math.max(0, Math.floor(el.clientHeight)),
  }
}

onMounted(() => {
  updateHeatmapSize()
  if (typeof ResizeObserver !== 'undefined') {
    resizeObserver = new ResizeObserver(() => updateHeatmapSize())
    if (heatmapContainerRef.value) resizeObserver.observe(heatmapContainerRef.value)
  }
})

onBeforeUnmount(() => {
  if (resizeObserver) {
    resizeObserver.disconnect()
    resizeObserver = null
  }
})

watch(viewMode, () => {
  setTimeout(updateHeatmapSize, 0)
})

function getHeatmapColor(percent) {
  const min = -30
  const max = 30
  const clamped = Math.max(min, Math.min(max, percent))
  
  if (clamped < 0) {
    const ratio = (clamped - min) / (0 - min)
    const r = 255
    const g = Math.round(255 * ratio)
    return `rgb(${r}, ${g}, 0)`
  } else {
    const ratio = clamped / max
    const r = Math.round(255 * (1 - ratio))
    const g = 255
    return `rgb(${r}, ${g}, 0)`
  }
}

function formatNumber(num) {
  if (num === null || num === undefined) return '0'
  return new Intl.NumberFormat('ru-RU', {
    minimumFractionDigits: 0,
    maximumFractionDigits: 2,
  }).format(num)
}

function exportCurrentViewCsv() {
  const headers = ['ticker', 'name', 'asset_class', 'current_value', 'profit_loss', 'profit_loss_percent', 'price_change_percent']
  const lines = [headers.join(';')]
  for (const a of sortedAssets.value) {
    lines.push([
      a.ticker,
      (a.name || '').replaceAll(';', ','),
      a.asset_class || '',
      Number(a.current_value || 0).toFixed(2),
      Number(a.profit_loss || 0).toFixed(2),
      Number(a.profit_loss_percent || 0).toFixed(4),
      Number(a.price_change_percent || 0).toFixed(4),
    ].join(';'))
  }
  const blob = new Blob([`\uFEFF${lines.join('\n')}`], { type: 'text/csv;charset=utf-8;' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = `performance_${viewMode.value}_${new Date().toISOString().slice(0, 10)}.csv`
  document.body.appendChild(a)
  a.click()
  document.body.removeChild(a)
  URL.revokeObjectURL(url)
}
</script>

<style scoped>
.section {
  background: white;
  border-radius: 16px;
  padding: 24px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.04);
}

.section-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 20px;
}

.header-controls {
  display: flex;
  gap: 8px;
}

.quick-kpis {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 10px;
  margin-bottom: 14px;
}

.kpi-item {
  background: #f8fafc;
  border-radius: 10px;
  padding: 10px;
  display: flex;
  justify-content: space-between;
  font-size: 13px;
}

.sort-select,
.toggle-btn {
  border: 1px solid #d1d5db;
  border-radius: 8px;
  background: #fff;
  font-size: 13px;
  padding: 8px 10px;
}

.section-header h2 {
  font-size: 18px;
  font-weight: 600;
  color: #1a1a2e;
}

.heatmap-container {
  position: relative;
  width: 100%;
  height: 680px;
  border-radius: 0;
  overflow: hidden;
}

.heatmap-cell {
  position: absolute;
  box-sizing: border-box;
  border: 1px solid rgba(255, 255, 255, 0.25);
  padding: 16px;
  color: #111827;
  font-family: inherit;
  line-height: 1.2;
  cursor: pointer;
  transition: transform 0.2s, box-shadow 0.2s;
  display: flex;
  flex-direction: column;
  justify-content: center;
  align-items: center;
  text-align: center;
  gap: 4px;
}

.heatmap-cell:hover {
  transform: scale(1.01);
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.2);
  z-index: 1;
}

.heatmap-cell.is-small {
  padding: 10px;
}

.heatmap-cell.is-tiny {
  padding: 6px;
}

.cell-ticker {
  font-weight: 700;
  font-size: 15px;
}

.cell-name {
  max-width: 100%;
  font-size: 12px;
  opacity: 0.9;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.heatmap-cell.is-small .cell-name,
.heatmap-cell.is-tiny .cell-name {
  display: none;
}

.cell-value {
  font-size: 13px;
  font-weight: 600;
}

.cell-percent {
  font-size: 12px;
}

.heatmap-cell.is-tiny .cell-value,
.heatmap-cell.is-tiny .cell-percent {
  display: none;
}

.positive {
  color: #16a34a;
}

.negative {
  color: #dc2626;
}

.heatmap-cell .positive,
.heatmap-cell .negative {
  color: #111827;
  text-shadow: none;
}

.empty-state {
  flex: 1;
  min-width: 100%;
  text-align: center;
  padding: 40px;
  color: #6b7280;
}

.empty-hint {
  font-size: 14px;
  color: #9ca3af;
  margin-top: 8px;
}

.heatmap-legend {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 12px;
  margin-top: 20px;
}

.legend-label {
  font-size: 13px;
  color: #6b7280;
}

.legend-gradient {
  width: 200px;
  height: 12px;
  background: linear-gradient(90deg, rgb(255, 0, 0) 0%, rgb(255, 255, 0) 50%, rgb(0, 255, 0) 100%);
  border-radius: 6px;
}

.table-wrap {
  overflow-x: auto;
}

.perf-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 13px;
}

.perf-table th,
.perf-table td {
  padding: 8px;
  border-bottom: 1px solid #e5e7eb;
  text-align: left;
}

.perf-table tbody tr {
  cursor: pointer;
}

.perf-table tbody tr:hover {
  background: #f9fafb;
}

.distribution-wrap {
  background: #fafafa;
  border-radius: 12px;
  padding: 14px;
}

.mini-title {
  font-size: 14px;
  margin: 8px 0 10px;
}

.class-bars {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.class-row {
  display: grid;
  grid-template-columns: 90px 1fr 56px 56px;
  gap: 8px;
  align-items: center;
  font-size: 12px;
}

.class-track {
  height: 8px;
  background: #e5e7eb;
  border-radius: 6px;
  overflow: hidden;
}

.class-fill {
  height: 100%;
  background: #6366f1;
}

.class-val {
  text-align: right;
}

.histogram {
  display: grid;
  grid-template-columns: repeat(6, 1fr);
  gap: 8px;
  align-items: end;
  height: 140px;
  margin-top: 10px;
}

.hist-col {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 6px;
}

.hist-bar-wrap {
  width: 100%;
  height: 110px;
  display: flex;
  align-items: end;
}

.hist-bar {
  width: 100%;
  background: linear-gradient(180deg, #818cf8, #4f46e5);
  border-radius: 6px 6px 0 0;
  transition: height 0.25s ease;
}

.hist-label {
  font-size: 11px;
  color: #6b7280;
}

.viz-panel {
  animation: fadeSlideIn 0.22s ease;
}

@keyframes fadeSlideIn {
  from {
    opacity: 0;
    transform: translateY(4px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}
</style>
