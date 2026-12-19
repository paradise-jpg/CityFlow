<script setup lang="ts">
import { computed, ref, onMounted, onBeforeUnmount, watch } from 'vue'
import { ArrowLeftRight, Download, ArrowRight } from 'lucide-vue-next'
import { fmt, modes, offline, signed } from './types'
import type { Candidate, Roads, Geo, Data } from './types'
const props = defineProps<{ roads: Roads; data: Data; geo: Geo; pair: number[] }>()
const emit = defineEmits<{ apply: [r: Candidate]; pair: [pair: number[]] }>()
const sites = props.data.stations
const net = props.roads
const stats = net.summary
const study = props.data.road_study
const base = study.recost
const models = props.data.forecast.models
const a = computed(() => props.pair[0]),
  b = computed(() => props.pair[1])
const index = computed(() => a.value * sites.length + b.value)
const length = computed(() => net.distance[a.value][b.value])
const back = computed(() => net.distance[b.value][a.value])
const legacy = computed(() => {
  const x = sites[a.value],
    y = sites[b.value]
  return Math.round(Math.hypot((x.lon - y.lon) * 84400, (x.lat - y.lat) * 111100) * 1.25)
})
const budget = ref(study.budget),
  limit = ref(6)
const best = computed(() =>
  modes.map(
    (_, mode) =>
      study.rows
        .filter((r) => r.routing === mode && r.trucks <= limit.value && r.km <= budget.value)
        .sort((x, y) => x.score - y.score || x.km - y.km)[0],
  ),
)
const map = ref<HTMLCanvasElement>()
let observer: ResizeObserver
function draw() {
  const canvas = map.value!
  const { width: w, height: h } = canvas.getBoundingClientRect()
  if (!w || !h) return
  const ratio = Math.min(devicePixelRatio, 2)
  canvas.width = w * ratio
  canvas.height = h * ratio
  const c = canvas.getContext('2d')!
  c.scale(ratio, ratio)
  const forward = net.routes[index.value].map((i) => net.points[i])
  const reverse = net.routes[b.value * sites.length + a.value].map((i) => net.points[i])
  const coords = forward.concat(reverse)
  const xs = coords.map((p) => p[0]),
    ys = coords.map((p) => p[1])
  const west = Math.min(...xs),
    east = Math.max(...xs),
    north = Math.max(...ys),
    south = Math.min(...ys)
  const scale = Math.min(
    (w - 74) / Math.max(0.002, (east - west) * 0.76),
    (h - 108) / Math.max(0.002, north - south),
  )
  function point([x, y]: number[]): [number, number] {
    return [w / 2 + (x - (west + east) / 2) * scale * 0.76, h / 2 - (y - (north + south) / 2) * scale]
  }
  function line(path: number[][]) {
    path.forEach((p, i) => {
      const [x, y] = point(p)
      if (i) c.lineTo(x, y)
      else c.moveTo(x, y)
    })
  }
  for (const key of ['water', 'minor', 'major']) {
    c.strokeStyle = key === 'major' ? '#42617b' : '#2c4963'
    c.lineWidth = key === 'major' ? 2 : 1
    c.fillStyle = '#081c2d'
    for (const feature of props.geo[key]) {
      c.beginPath()
      feature.forEach(line)
      if (key === 'water') c.fill('evenodd')
      else c.stroke()
    }
  }
  for (const [i, path] of [forward, reverse].entries()) {
    c.beginPath()
    line(path)
    c.strokeStyle = i ? '#ffb967' : '#46ecd1'
    c.lineWidth = i ? 3 : 5
    c.lineJoin = 'round'
    c.setLineDash(i ? [6, 5] : [])
    c.stroke()
  }
  c.setLineDash([])
  for (const [i, p] of [forward[0], reverse[0]].entries()) {
    const [x, y] = point(p)
    c.beginPath()
    c.arc(x, y, 13, 0, 2 * Math.PI)
    c.fillStyle = i ? '#ffb967' : '#46ecd1'
    c.fill()
    c.strokeStyle = '#0f243c'
    c.lineWidth = 3
    c.stroke()
    c.fillStyle = '#0f243c'
    c.textAlign = 'center'
    c.font = 'bold 14px Arial'
    c.fillText(i ? 'B' : 'A', x, y + 5)
  }
}
watch(index, draw)
onMounted(() => {
  observer = new ResizeObserver(draw)
  observer.observe(map.value!)
  draw()
})
onBeforeUnmount(() => observer.disconnect())
function download() {
  const link = document.createElement('a')
  link.download = 'CityFlow-OSM-ODbL.json'
  link.href = URL.createObjectURL(new Blob([JSON.stringify(net)], { type: 'application/json' }))
  link.click()
  setTimeout(() => URL.revokeObjectURL(link.href), 5000)
}
</script>
<template>
  <section class="box section">
    <div class="row between routeTitle">
      <h2>站间路线核查</h2>
      <small>{{ fmt(stats.pairs) }} 条有向路线　·　{{ fmt(stats.asymmetric) }} 对站点往返里程不同</small>
    </div>
    <div class="choose">
      <select
        aria-label="出发站"
        :value="a"
        @change="emit('pair', [+($event.target as HTMLSelectElement).value, b])"
      >
        <option v-for="(s, i) in sites" :value="i" :disabled="i === b">
          A　{{ s.name }} · {{ s.id }}
        </option>
      </select>
      <button aria-label="交换起终点" @click="emit('pair', [b, a])"><ArrowLeftRight /></button>
      <select
        aria-label="到达站"
        :value="b"
        @change="emit('pair', [a, +($event.target as HTMLSelectElement).value])"
      >
        <option v-for="(s, i) in sites" :value="i" :disabled="i === a">
          B　{{ s.name }} · {{ s.id }}
        </option>
      </select>
    </div>
    <div class="routeView">
      <div class="roadCanvas">
        <canvas ref="map" aria-label="去程与返程的道路轨迹"></canvas>
        <span>━　A → B　 <b>┅　B → A</b></span
        ><a class="osm" href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener"
          >© OpenStreetMap contributors · ODbL</a
        >
      </div>
      <div class="readout">
        <small>去程 A → B　/　道路里程</small>
        <div>
          <strong>{{ fmt(length) }}</strong> 米　·　行驶约 {{ Math.ceil(length / 350) }} 分钟
        </div>
        <div class="row between">
          <span>返程 B → A</span><b>{{ fmt(back) }} 米</b>
        </div>
        <div class="row between">
          <span>直线距离 × 1.25</span><b>{{ fmt(legacy) }} 米</b>
        </div>
        <div class="row between">
          <span>去程较估算</span><b>{{ signed(length - legacy) }} 米</b>
        </div>
        <div class="pathNames">{{ net.ways[index].join(' → ') }}</div>
        <p>
          两站距道路节点分别为 {{ net.access[a] }} 米和
          {{ net.access[b] }} 米，接驳距离未计入行车里程。车速固定为 21 km/h，行驶时间不含装卸。
        </p>
      </div>
    </div>
  </section>
  <section class="box section">
    <h2>原派单能在道路上跑完吗？</h2>
    <p>
      9 月基准方案使用 3 辆车和四周同期均值。保持
      {{ fmt(base.tasks) }} 个任务的车辆与站序不变，逐段替换里程。
    </p>
    <div v-for="(v, i) in [base.legacy, base.km]" class="kmbar">
      <span>{{ i ? '道路复核' : '系数估算' }}</span>
      <div>
        <div :style="{ width: v / 140 + '%', background: i ? '#ec9860' : '#0da990' }"></div>
        <i :style="{ left: study.budget / 140 + '%' }"></i>
      </div>
      <b>{{ fmt(v) }} km</b>
    </div>
    <p>
      竖线表示月预算 {{ fmt(study.budget) }} km。复核后超出 {{ fmt(base.km - study.budget) }} km，其中
      {{ base.late }} 单超过 29 分钟。这里只复核里程和耗时，以下实验重新派单并模拟库存。
    </p>
  </section>
  <section class="box section">
    <h2>协调车数和班次</h2>
    <p>
      9 月 30 天，3 个模型 × 6 档车队 × 3 种模式。每车限载 10 辆，初始库存
      50%。在预算内最小化拒借次数加上满桩次数的一半，同分取里程更短的方案。
    </p>
    <div class="constraints">
      <label
        >月里程预算　<b>{{ fmt(budget) }} km</b
        ><input type="range" v-model.number="budget" min="2000" max="24000" step="250" /></label
      ><label
        >最多可用　<b>{{ limit }} 辆车</b><input type="range" v-model.number="limit" min="1" max="6"
      /></label>
    </div>
    <div class="scroll">
      <table>
        <thead>
          <tr>
            <th>模式</th>
            <th>模型</th>
            <th>车辆</th>
            <th>可用车时</th>
            <th>里程 km</th>
            <th>拒借</th>
            <th>满桩</th>
            <th>加权损失 ↓</th>
            <th v-if="!offline"></th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="(r, i) in best">
            <td>{{ modes[i] }}</td>
            <template v-if="r"
              ><td>{{ models[r.model].name }}</td>
              <td>{{ r.trucks }}</td>
              <td>{{ fmt(r.hours) }}</td>
              <td>{{ fmt(r.km) }}</td>
              <td>{{ fmt(r.miss) }}</td>
              <td>{{ fmt(r.blocked) }}</td>
              <td>
                <b>{{ fmt(r.score) }}</b>
              </td>
              <td v-if="!offline">
                <button class="link" @click="emit('apply', r)">复算 <ArrowRight /></button></td
            ></template>
            <td v-else colspan="8">没有满足预算的方案</td>
          </tr>
        </tbody>
      </table>
    </div>
    <p>
      全天可派车 24 小时。双峰只在 06–10 和 16–20
      派车，间歇时保留车位和载货。可用车时等于车辆数乘以排班时长，未核算购车、人员和回库成本。
    </p>
  </section>
  <section class="box section">
    <h2>固定方案跨月复查　<small>2025 年 10 月</small></h2>
    <p>
      固定 9 月预算 11,000 km、最多 6 辆车时各模式选出的方案，10 月按 31 天折算预算
      {{ fmt(data.holdout.budget) }} km。此表不随滑块改变。路网实验是在查看过 10
      月基准结果后追加的回顾性分析。
    </p>
    <div class="scroll">
      <table>
        <thead>
          <tr>
            <th>模式</th>
            <th>9 月选定方案</th>
            <th>10 月里程 km</th>
            <th>拒借</th>
            <th>满桩</th>
            <th>加权损失 ↓</th>
            <th>里程预算</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="(c, i) in study.checks">
            <td>{{ modes[i] }}</td>
            <td>{{ study.winners[i].trucks }} 辆 · {{ models[study.winners[i].model].name }}</td>
            <td>{{ fmt(c.km) }}</td>
            <td>{{ fmt(c.miss) }}</td>
            <td>{{ fmt(c.blocked) }}</td>
            <td>{{ fmt(c.score) }}</td>
            <td>{{ c.within ? '通过' : '超支' }}</td>
          </tr>
        </tbody>
      </table>
    </div>
    <p>
      数据来自 <a :href="stats.url">Geofabrik · 新泽西州 2025-01-01</a>。站点所在连通分量有
      {{ fmt(stats.nodes) }} 个节点、{{ fmt(stats.edges) }} 条有向边。提取区域记录
      {{ fmt(stats.oneway) }} 条单行道路，{{ stats.forbidden }} 组禁止转向、{{
        stats.only
      }}
      组指定转向，跳过 {{ stats.skipped }} 条限制关系。未覆盖全部通行条件、施工与交通变化，仅用于模拟。
    </p>
    <button @click="download"><Download />导出路网数据 · ODbL 1.0</button>
  </section>
</template>
<style scoped>
.routeTitle {
  flex-wrap: wrap;
}
.choose,
.routeView,
.constraints {
  display: grid;
  gap: 12px;
  grid-template-columns: minmax(0, 1fr) auto minmax(0, 1fr);
  margin-top: 16px;
}
.choose select {
  min-width: 0;
  width: 100%;
}
.routeView {
  grid-template-columns: minmax(0, 1.65fr) minmax(260px, 1fr);
  gap: 22px;
}
.roadCanvas {
  position: relative;
  min-height: 310px;
  border-radius: 12px;
  overflow: hidden;
  background: #122941;
}
.roadCanvas canvas {
  width: 100%;
  height: 100%;
  position: absolute;
  inset: 0;
}
.roadCanvas span {
  position: absolute;
  top: 10px;
  left: 12px;
  background: #0a2034ed;
  padding: 5px 12px;
  color: #46ecd1;
  font-size: 12px;
  border-radius: 6px;
}
.roadCanvas span b {
  color: #ffb967;
}
.readout strong {
  font-size: 32px;
  color: var(--teal);
}
.readout .row {
  border-bottom: 1px solid var(--line);
  padding: 8px 0;
  font-size: 13px;
}
.pathNames {
  font-size: 13px;
  line-height: 1.7;
  margin-top: 13px;
  font-weight: 550;
  max-height: 88px;
  overflow: auto;
}
.readout p {
  font-size: 12px;
  margin-bottom: 0;
}
.kmbar {
  display: grid;
  grid-template-columns: 64px 1fr 101px;
  align-items: center;
  font-size: 13px;
  gap: 9px;
  margin: 16px 0;
}
.kmbar > div {
  position: relative;
  background: #eff3f7;
}
.kmbar div {
  height: 12px;
  border-radius: 6px;
}
.kmbar i {
  position: absolute;
  top: -4px;
  height: 20px;
  width: 2px;
  background: var(--ink);
}
.kmbar b {
  text-align: right;
}
.constraints {
  grid-template-columns: 1fr 1fr;
  padding: 16px;
  background: #f4f8fa;
  border-radius: 10px;
  margin-bottom: 12px;
  gap: 24px;
}
.constraints b {
  color: var(--teal);
}
.constraints input {
  display: block;
  width: 100%;
  accent-color: var(--teal);
  margin-top: 12px;
}
@media (max-width: 850px) {
  .routeView {
    grid-template-columns: 1fr;
  }
  .roadCanvas {
    min-height: 270px;
  }
}
@media (max-width: 610px) {
  .choose {
    grid-template-columns: minmax(0, 1fr) auto;
    gap: 6px;
  }
  .choose button {
    grid-area: 1/2/3/3;
  }
  .constraints {
    grid-template-columns: 1fr;
  }
  .kmbar {
    font-size: 11px;
    grid-template-columns: 48px 1fr 84px;
  }
}
</style>
