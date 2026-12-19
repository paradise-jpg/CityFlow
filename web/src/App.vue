<script setup lang="ts">
import { ref, computed, shallowRef, watch, onMounted, onBeforeUnmount } from 'vue'
import {
  LayoutDashboard,
  CalendarDays,
  ArrowRight,
  ChevronRight,
  ChartNoAxesCombined,
  Play,
  Pause,
  Database,
  Download,
  Bookmark,
  Activity,
  RefreshCw,
  Route,
  MapPin,
  SlidersHorizontal,
  FlaskConical,
  Layers3,
  Truck,
  X,
  Menu,
  TrendingUp,
  History,
  AlertTriangle,
  ExternalLink,
  PanelLeftClose,
} from 'lucide-vue-next'
import Guide from './Guide.vue'
import RoadLab from './RoadLab.vue'
import type { Roads, Candidate } from './types'
import { modes, api, fmt, time, pad, signed, offline } from './types'
import type { Data, Geo, Settings, Run, Month, History as Saved, OD } from './types'
import CityMap from './Map.vue'
import Spark from './Spark.vue'
import Research from './Research.vue'
const roads = shallowRef<Roads>()
const pair = ref([81, 32])
function routeJob(j: number[]) {
  pair.value = [j[3], j[4]]
  navigate(7)
}
async function replayCandidate(r: Candidate) {
  await calculate({
    ...data.value!.default,
    day: settings.value.day,
    model: r.model,
    trucks: r.trucks,
    routing: r.routing,
  })
  strategy.value = 2
  navigate(4)
}
const data = shallowRef<Data>(),
  geo = shallowRef<Geo>(),
  run = shallowRef<Run>(),
  month = shallowRef<Month>()
const settings = ref<Settings>({
  day: 18,
  trucks: 3,
  limit: 10,
  model: 2,
  fill: 50,
  shock: 0,
  routing: 1,
})
const draft = ref({ ...settings.value }),
  tab = ref(0),
  step = ref(33),
  strategy = ref(2),
  station = ref(81),
  layer = ref(0),
  playing = ref(false),
  drawer = ref(''),
  busy = ref(false),
  toast = ref(''),
  collapsed = ref(false),
  fatal = ref('')
const saved = ref<Saved>({ runs: [], diffs: [] }),
  title = ref(''),
  search = ref(''),
  odData = shallowRef<OD>(),
  odDay = ref(0),
  filter = ref(''),
  sweepID = ref(2),
  side = ref(0),
  jobsPage = ref(1),
  odPage = ref(1),
  speed = ref(1)
let interval: number, timer: number
const tabs = [
  ['城市回放', LayoutDashboard],
  ['供需分析', ChartNoAxesCombined],
  ['需求预测', TrendingUp],
  ['调度任务', Truck],
  ['策略实验', FlaskConical],
  ['实验档案', History],
  ['数据与方法', Database],
  ['路网与排班', Route],
] as const
const shocks = ['历史回放', '早高峰加压', '晚高峰加压']
const outcome = computed(() => run.value!.policies[strategy.value]),
  frame = computed(() => outcome.value.frames[step.value])
const minute = computed(() => step.value * 15 + 14)
const status = computed(() => outcome.value.sites[step.value])
const sites = computed(() => data.value!.stations),
  site = computed(() => sites.value[station.value])
const risks = computed(() =>
  status.value
    .map((s, i) => ({ i, s, loss: s[2] + s[3] }))
    .sort((a, b) => b.loss - a.loss || b.s[1] - a.s[1]),
)
const hours = computed(() => run.value!.actual.map((row) => row[station.value][side.value]))
const prediction = computed(() => run.value!.forecast.map((row) => row[station.value][side.value]))
const models = computed(() => data.value!.forecast.models)
const days = computed(() => Array.from({ length: 30 }, (_, i) => i + 1))
const jobs = computed(() =>
  outcome.value.jobs.filter(
    (j) => !search.value || j.slice(2, 5).some((k) => key(k).includes(search.value.toLowerCase())),
  ),
)
const odRows = computed(
  () =>
    odData.value?.rows.filter(
      (row) =>
        !filter.value ||
        [row[0], row[1]].some((id) => byId.value[id].includes(filter.value.toLowerCase())),
    ) || [],
)
const byId = computed(() => Object.fromEntries(sites.value.map((s, i) => [s.id, key(i)])))
const nameById = computed(() => Object.fromEntries(sites.value.map((s) => [s.id, s.name])))
const sweeps = computed(() => data.value!.sweep.filter((x) => x.model === sweepID.value))
const q = computed(() => data.value!.quality.quality)
const missdiff = computed(() => month.value!.totals[1].miss - month.value!.totals[2].miss)
const dailyWorse = computed(() =>
  month.value!.days.map((row, i) => (row[2].miss > row[1].miss ? i + 1 : 0)).filter(Boolean),
)
const metrics = computed(() => {
  const f = frame.value,
    b = run.value!.policies[0].frames[step.value]
  return [
    ['累计借车请求', fmt(f[1]), '次', Activity, '已满足 ' + fmt(f[1] - f[2]) + ' 次', '#128875', 1],
    [
      '无车拒借',
      fmt(f[2]),
      '次',
      AlertTriangle,
      '较无调度 ' + signed(f[2] - b[2]) + ' 次',
      '#e37554',
      2,
    ],
    ['满桩等待', fmt(f[3]), '次', Layers3, '当前排队 ' + fmt(f[4]) + ' 辆', '#cf8c2f', 3],
    ['调度里程', fmt(f[8] / 1000), 'km', Route, '累计调入 ' + fmt(f[7]) + ' 辆', '#6474d7', 8],
  ] as const
})
function key(i: number) {
  const s = sites.value[i]
  return (s.id + ' ' + s.name).toLowerCase()
}
function notice(s: string) {
  toast.value = s
  clearTimeout(timer)
  timer = window.setTimeout(() => (toast.value = ''), 3300)
}
function error(e: unknown) {
  notice(String(e))
  busy.value = false
}
function stop() {
  playing.value = false
  clearInterval(interval)
}
function changeSpeed() {
  speed.value = speed.value === 4 ? 1 : speed.value * 2
  if (playing.value) {
    stop()
    play()
  }
}
function seekHour(hour: number) {
  step.value = hour * 4 + 3
  stop()
}
async function restore(config: Settings) {
  await calculate(config)
  navigate(0)
}
function play() {
  if (playing.value) return stop()
  playing.value = true
  if (step.value === 95) step.value = 0
  interval = window.setInterval(() => {
    if (step.value < 95) step.value++
    else stop()
  }, 650 / speed.value)
}
function navigate(i: number) {
  tab.value = i
  stop()
  if (window.innerWidth <= 990) collapsed.value = false
  window.scrollTo(0, 0)
  if (i === 5) refresh()
  if (i === 1 && !odData.value) loadOD()
}
async function inspect(index: number, day: number) {
  await calculate({ ...data.value!.default, day })
  station.value = index
  step.value = 95
  strategy.value = 2
  navigate(0)
}
function open(kind: string) {
  stop()
  title.value =
    '9 月 ' +
    settings.value.day +
    ' 日 · ' +
    models.value[settings.value.model].name +
    ' · ' +
    modes[settings.value.routing]
  draft.value = { ...settings.value }
  drawer.value = kind
}
async function calculate(s: Settings) {
  if (busy.value) return
  stop()
  busy.value = true
  try {
    const [r, m] = await Promise.all([api<Run>('run', s), api<Month>('month', s)])
    settings.value = { ...r.config }
    run.value = r
    month.value = m
    drawer.value = ''
    jobsPage.value = 1
  } catch (e) {
    error(e)
  } finally {
    busy.value = false
  }
}
async function dayPick(day: number) {
  await calculate({ ...settings.value, day })
  navigate(0)
}
async function refresh() {
  try {
    saved.value = await api<Saved>('history')
  } catch (e) {
    error(e)
  }
}
async function save() {
  if (busy.value || !title.value.trim()) return
  busy.value = true
  try {
    const r = await api<{ id: number }>('save', { config: settings.value, label: title.value })
    drawer.value = ''
    notice('实验 #' + r.id + ' 已保存到 MySQL')
    await refresh()
  } catch (e) {
    error(e)
  } finally {
    busy.value = false
  }
}
async function download(kind: string) {
  try {
    const r = await fetch('/api/export/' + kind, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(settings.value),
    })
    if (!r.ok) throw Error('导出失败')
    const a = document.createElement('a')
    a.download =
      'CityFlow-09' + pad(settings.value.day) + '-' + modes[settings.value.routing] + '-' + kind + '.csv'
    a.href = URL.createObjectURL(await r.blob())
    a.click()
    setTimeout(() => URL.revokeObjectURL(a.href), 5000)
  } catch (e) {
    error(e)
  }
}
let version = 0
async function loadOD() {
  const v = ++version
  try {
    const r = await api<OD>('od?day=' + odDay.value)
    if (v === version) {
      odData.value = r
      odPage.value = 1
    }
  } catch (e) {
    error(e)
  }
}
function task(j: number[]) {
  station.value = j[4]
  step.value = Math.floor(j[6] / 15)
  navigate(0)
}
watch([strategy, search], () => (jobsPage.value = 1))
watch(filter, () => (odPage.value = 1))
onMounted(async () => {
  try {
    const [cfg, map, network] = await Promise.all([
      api<Data>('config'),
      api<Geo>('map'),
      api<Roads>('streets'),
    ])
    roads.value = network
    data.value = cfg
    geo.value = map
    station.value = cfg.stations.findIndex((s) => s.id === 'JC115')
    await calculate({ ...cfg.default, routing: 1 })
    if (!run.value) throw Error('计算服务未就绪')
  } catch (e) {
    fatal.value = String(e)
  }
})
onBeforeUnmount(stop)
</script>
<template>
  <div v-if="!data || !roads || !geo || !run || !month" class="splash">
    <strong>CityFlow</strong>{{ fatal || '正在加载历史骑行数据与模拟场景…' }}
  </div>
  <div v-else class="shell" :class="{ compact: collapsed }">
    <aside>
      <div class="logo">
        <svg viewBox="0 0 40 40">
          <path d="M4 17 15 6h18L22 17H4Z" fill="#77f6d8" />
          <path d="M7 23h18l11-11v11L25 34H7l11-11" fill="#29bbab" />
          <path d="M4 17h18l-6 6H4" fill="#ecfffd" /></svg
        ><strong>CityFlow</strong>
      </div>
      <nav>
        <template v-for="i in [0, 1, 2, 3, 7, 4, 5, 6]" :key="i">
          <small v-if="i === 0 || i === 3 || i === 5">{{
            i === 0 ? '运行监测' : i === 3 ? '运筹优化' : '工作空间'
          }}</small>
          <button :class="{ active: tab === i }" @click="navigate(i)" :title="tabs[i][0]">
            <component :is="tabs[i][1]" /><span>{{ tabs[i][0] }}</span>
          </button>
        </template>
      </nav>
      <div class="sideFoot">
        <div class="database">
          <div><i></i>{{ offline ? '预计算演示' : data.database + ' · DuckDB' }}</div>
          <span>骑行记录 {{ fmt(q.ok) }} 条</span>
        </div>
        <button @click="collapsed = !collapsed"><PanelLeftClose /><span>收起侧栏</span></button>
      </div>
    </aside>
    <main>
      <header>
        <div class="place">
          <button class="plain mobile" aria-label="导航菜单" @click="collapsed = !collapsed">
            <Menu /></button
          ><MapPin />泽西市 · 霍博肯 <ChevronRight /><strong>{{ tabs[tab][0] }}</strong>
        </div>
        <div class="row">
          <span class="tag"><i></i>{{ offline ? '预计算演示' : '历史仿真' }}</span>
          <label class="date"
            ><CalendarDays /><select
              :value="settings.day"
              :disabled="busy"
              @change="dayPick(+($event.target as HTMLSelectElement).value)"
            >
              <option v-for="d in days" :value="d">2025-09-{{ pad(d) }}</option>
            </select></label
          >
          <button v-if="!offline && data.database === 'MySQL'" @click="open('save')" class="dark">
            <Bookmark />保存实验
          </button>
        </div>
      </header>
      <div class="body">
        <div class="heading">
          <div>
            <h1>
              {{
                [
                  '城市运行回放',
                  '站点供需与流向',
                  '预测模型评估',
                  '调度任务清单',
                  '调度策略实验',
                  '实验档案',
                  '数据与方法',
                  '路网与车队排班',
                ][tab]
              }}
            </h1>
            <p v-if="[0, 3, 4].includes(tab)">
              {{ shocks[settings.shock] }}　/　调度车 {{ settings.trucks }} 辆　·　限载
              {{ settings.limit }} 辆　·　初始库存 {{ settings.fill }}%　·　{{
                models[settings.model].name
              }}
            </p>
            <p v-if="tab === 7">从站间路径到月度预算，比较全天与早晚高峰的派车结果。</p>
            <p v-if="tab === 1">基于历史骑行起终点，按出发日期统计。仅含入选站点间的骑行。</p>
            <p v-if="tab === 2">每天零点生成未来 24 小时的借还预测。测试期为 2025 年 9 月。</p>
            <p v-if="tab === 5">历史实验按参数和引擎版本存档，可复算并核对逐站差异。</p>
            <p v-if="tab === 6">
              覆盖 2024 年 7 月至 2025 年 9 月　·　15 个月　·　{{ sites.length }} 个站点
            </p>
          </div>
          <div class="row" v-if="[0, 3, 4].includes(tab) && !offline">
            <button @click="open('scenario')"><SlidersHorizontal />实验参数</button
            ><button @click="download(tab === 3 ? 'tasks' : tab === 4 ? 'month' : 'stations')">
              <Download />导出 CSV
            </button>
          </div>
          <select
            v-else-if="offline && [0, 2, 3, 4].includes(tab)"
            aria-label="离线模型"
            :value="settings.model"
            @change="calculate({ ...settings, model: +($event.target as HTMLSelectElement).value })"
          >
            <option v-for="(m, i) in models" :value="i">{{ m.name }}</option>
          </select>
        </div>
        <Guide
          :data="data"
          :roads="roads"
          :tab="tab"
          :step="step"
          :station="station"
          :run="run"
          :month="month"
          :pair="pair"
          :busy="busy"
          :strategy="strategy"
          :side="side"
          @go="navigate"
        />
        <div v-if="[0, 3, 4].includes(tab)" class="roadSwitch">
          <div class="seg">
            <button
              v-for="(m, i) in modes"
              :disabled="busy"
              :class="{ on: settings.routing === i }"
              @click="calculate({ ...settings, routing: i })"
            >
              {{ m }}
            </button>
          </div>
          <button class="link" @click="navigate(7)"><Route />路网与排班 <ChevronRight /></button>
        </div>
        <RoadLab
          v-if="tab === 7"
          :roads="roads"
          :data="data"
          :geo="geo"
          :pair="pair"
          @apply="replayCandidate"
          @pair="pair = $event"
        />
        <template v-if="tab === 0">
          <div class="metrics">
            <div class="box metric" v-for="m in metrics" :key="m[0]">
              <div class="muted row"><component :is="m[3]" :style="{ color: m[5] }" />{{ m[0] }}</div>
              <strong>{{ m[1] }}</strong> <span>{{ m[2] }}</span> <small>{{ m[4] }}</small
              ><Spark :a="outcome.frames.slice(0, step + 1).map((f) => f[m[6]])" :color="m[5]" />
            </div>
          </div>
          <div class="overview">
            <section class="box mapbox">
              <div class="row between hd">
                <h2>
                  站点分布 <small>{{ sites.length }} 站</small>
                </h2>
                <div class="seg">
                  <button
                    v-for="(x, i) in data.strategies"
                    :class="{ on: strategy === i }"
                    @click="strategy = i"
                  >
                    {{ x }}
                  </button>
                </div>
              </div>
              <div class="mapWrap">
                <CityMap
                  :roads="settings.routing ? roads : undefined"
                  :geo="geo"
                  :sites="sites"
                  :status="status"
                  :selected="station"
                  :minute="minute"
                  :mode="layer"
                  :jobs="outcome.jobs"
                  @select="station = $event"
                />
                <div class="layer">
                  <button @click="layer = 1 - layer">
                    <Layers3 />{{ layer ? '累计异常' : '站点库存' }} <RefreshCw />
                  </button>
                </div>
              </div>
              <div class="player">
                <button class="circle" :title="playing ? '暂停' : '播放'" @click="play">
                  <Pause v-if="playing" /><Play v-else /></button
                ><strong>{{ time(minute + 1) }}</strong>
                <div class="timeline">
                  <input
                    type="range"
                    min="0"
                    max="95"
                    v-model.number="step"
                    aria-label="回放时刻"
                    @input="stop"
                  />
                  <div class="ticks">
                    <span v-for="t in ['00:00', '06:00', '12:00', '18:00', '24:00']">{{ t }}</span>
                  </div>
                </div>
                <button class="plain" @click="changeSpeed">{{ speed }}×</button>
              </div>
            </section>
            <div class="rail">
              <section class="box detail">
                <div class="row between">
                  <h2>选中站点</h2>
                  <span class="id">{{ site.id }}</span>
                </div>
                <select aria-label="选择站点" class="site" v-model.number="station">
                  <option v-for="(s, i) in sites" :value="i">{{ s.name }}</option>
                </select>
                <div class="row between">
                  <small>可用单车</small><b>{{ status[station][0] }} / {{ site.cap }}</b>
                </div>
                <div class="track">
                  <i :style="{ width: (100 * status[station][0]) / site.cap + '%' }"></i>
                </div>
                <div class="mini">
                  <div v-for="(n, i) in ['借车请求', '无车拒借', '满桩等待']">
                    <small>{{ n }}</small
                    ><b>{{ status[station][i + 1] }}</b>
                  </div>
                </div>
                <div class="row between">
                  <b>逐时借车</b><small>历史 <i class="dash"></i> 预测</small>
                </div>
                <Spark
                  axis
                  :a="run.actual.map((h) => h[station][0])"
                  :b="run.forecast.map((h) => h[station][0])"
                  :marker="Math.floor(minute / 60)"
                  @pick="seekHour"
                />
                <div class="ticks">
                  <span v-for="t in ['00', '06', '12', '18', '23']">{{ t }}</span>
                </div>
              </section>
              <section class="box risk">
                <div class="row between">
                  <h2>异常次数排行</h2>
                  <small>无车 + 满桩</small>
                </div>
                <button
                  v-for="(r, i) in risks.slice(0, 4)"
                  @click="station = r.i"
                  :title="sites[r.i].name"
                >
                  <b>{{ pad(i + 1) }}</b
                  ><span>{{ sites[r.i].name }}</span
                  ><em>{{ r.loss }}</em
                  ><ChevronRight />
                </button>
              </section>
            </div>
          </div>
          <section class="box section">
            <div class="row between">
              <h2>全天策略对照</h2>
              <button class="link" @click="navigate(4)">查看 30 天对照 <ArrowRight /></button>
            </div>
            <div class="scroll">
              <table>
                <thead>
                  <tr>
                    <th>策略</th>
                    <th>借车满足率</th>
                    <th>无车拒借</th>
                    <th>满桩等待</th>
                    <th>调入单车</th>
                    <th>调度里程</th>
                  </tr>
                </thead>
                <tbody>
                  <tr
                    v-for="(r, i) in run.policies"
                    @click="strategy = i"
                    class="pointer"
                    :class="{ chosen: strategy === i }"
                  >
                    <td>{{ data.strategies[i] }}</td>
                    <td>{{ (100 * (1 - r.miss / r.requests)).toFixed(2) }}%</td>
                    <td>{{ fmt(r.miss) }}</td>
                    <td>{{ fmt(r.blocked) }}</td>
                    <td>{{ fmt(r.moved) }}</td>
                    <td>{{ fmt(r.km) }} km</td>
                  </tr>
                </tbody>
              </table>
            </div>
            <p>
              每个时间点统计截至该时刻的模拟事件。站点容量为估计值。系数模式以虚线连接站点，路网模式显示模拟行车路线。点击地图站点可查看该站数据。
            </p>
          </section>
        </template>
        <template v-if="tab === 1">
          <section class="box section">
            <h2>逐月骑行量</h2>
            <p>筛选后共 {{ fmt(q.ok) }} 条。柱形为总骑行量，虚线为电助力车骑行量。</p>
            <Spark
              axis
              bar
              :a="data.quality.months.map((m) => m[1])"
              :b="data.quality.months.map((m) => m[2])"
            />
            <div class="ticks">
              <span v-for="m in data.quality.months">{{ m[0].slice(2) }}</span>
            </div>
          </section>
          <section class="box section">
            <div class="row between">
              <h2>起终点流向</h2>
              <select v-if="!offline" v-model.number="odDay" @change="loadOD">
                <option :value="0">9 月全月</option>
                <option v-for="d in 30" :value="d">9 月 {{ d }} 日</option>
              </select>
            </div>
            <template v-if="odData">
              <p>
                共 {{ fmt(odData.hourly.reduce((s, v) => s + v[1], 0)) }} 条骑行记录，覆盖
                {{ fmt(odData.rows.length) }} 个方向组合。下图展示逐时出发量。
              </p>
              <Spark axis bar :a="odData.hourly.map((v) => v[1])" />
              <div class="ticks">
                <span v-for="i in 24">{{ pad(i - 1) }}</span>
              </div>
              <div class="row between filters">
                <input v-model="filter" placeholder="搜索起终点名称或编号" /><small
                  >匹配 {{ fmt(odRows.length) }} 组</small
                >
              </div>
              <div class="scroll">
                <table>
                  <thead>
                    <tr>
                      <th>出发站</th>
                      <th>归还站</th>
                      <th>骑行次数</th>
                      <th>中位用时</th>
                      <th>电助力车</th>
                      <th>会员骑行</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr v-for="r in odRows.slice((odPage - 1) * 12, odPage * 12)">
                      <td>{{ nameById[r[0]] }}</td>
                      <td>{{ nameById[r[1]] }}</td>
                      <td>{{ fmt(r[2]) }}</td>
                      <td>{{ r[3] }} 分</td>
                      <td>{{ fmt(r[4]) }}</td>
                      <td>{{ fmt(r[5]) }}</td>
                    </tr>
                  </tbody>
                </table>
              </div>
              <div class="pager">
                <button @click="odPage--" :disabled="odPage <= 1">上一页</button>{{ odPage }} /
                {{ Math.max(1, Math.ceil(odRows.length / 12))
                }}<button @click="odPage++" :disabled="odPage * 12 >= odRows.length">下一页</button>
              </div></template
            >
          </section>
        </template>
        <template v-if="tab === 2">
          <div class="grid3">
            <article
              class="box section"
              v-for="(m, i) in models"
              :class="{ accent: i === settings.model }"
            >
              <h2>{{ m.name }}</h2>
              <p>全月平均绝对误差 MAE</p>
              <strong>{{ m.mae }}</strong> 辆
              <p>
                均方根误差 RMSE　{{ m.rmse }}<br />借出 MAE　{{ m.borrow.mae }}　·　归还 MAE　{{
                  m.returns.mae
                }}
              </p>
            </article>
          </div>
          <section class="box section">
            <div class="row between">
              <h2>逐站预测核对</h2>
              <select v-model.number="station" class="limited">
                <option v-for="(s, i) in sites" :value="i">{{ s.id }} · {{ s.name }}</option>
              </select>
            </div>
            <div class="row between filters">
              <p>
                {{ models[settings.model].name }}　·　9 月
                {{ settings.day }} 日　·　实线为历史，虚线为预测
              </p>
              <div class="seg">
                <button v-for="(v, i) in ['借出', '归还']" :class="{ on: side === i }" @click="side = i">
                  {{ v }}
                </button>
              </div>
            </div>
            <Spark axis :a="hours" :b="prediction" />
            <div class="ticks">
              <span v-for="i in 24">{{ pad(i - 1) }}</span>
            </div>
            <div class="scroll">
              <table>
                <thead>
                  <tr>
                    <th>小时</th>
                    <th v-for="i in 24">{{ pad(i - 1) }}</th>
                  </tr>
                </thead>
                <tbody>
                  <tr>
                    <td>历史</td>
                    <td v-for="v in hours">{{ v }}</td>
                  </tr>
                  <tr>
                    <td>预测</td>
                    <td v-for="v in prediction">{{ v }}</td>
                  </tr>
                </tbody>
              </table>
            </div>
            <button v-if="!offline" class="link" @click="open('scenario')">
              切换预测模型 <ArrowRight />
            </button>
          </section>
          <section class="box section">
            <h2>预测准确度与调度结果</h2>
            <p>
              相同参数下比较 3 辆调度车、每车限载 10 辆和 50% 初始库存，按历史请求回放 30
              天。下表固定使用系数估算与全天调度。
            </p>
            <div class="scroll">
              <table>
                <thead>
                  <tr>
                    <th>模型</th>
                    <th>MAE ↓</th>
                    <th>模拟无车 ↓</th>
                    <th>模拟满桩 ↓</th>
                    <th>调度里程</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="r in data.sweep.filter((x) => x.trucks === 3)">
                    <td>{{ models[r.model].name }}</td>
                    <td>{{ models[r.model].mae }}</td>
                    <td>{{ r.miss }}</td>
                    <td>{{ r.blocked }}</td>
                    <td>{{ fmt(r.km) }} km</td>
                  </tr>
                </tbody>
              </table>
            </div>
            <p>
              训练期为 2024-07 至 2025-08，先预留 28 天构造特征，实际拟合
              {{ data.forecast.train_days }} 天。9 月固定回归系数，每日只使用此前完整日期更新滞后特征。共
              {{ fmt(data.forecast.observations) }} 个站点 × 小时 × 方向观测值，含零流量。
            </p>
          </section>
        </template>
        <template v-if="tab === 3">
          <section class="box section">
            <div class="row between">
              <div class="seg">
                <button
                  v-for="(x, i) in data.strategies"
                  :class="{ on: strategy === i }"
                  @click="strategy = i"
                >
                  {{ x }}
                </button>
              </div>
              <input v-model="search" placeholder="搜索站点或编号" />
            </div>
            <p>
              全天 {{ outcome.tasks }} 个任务，成功卸车 {{ fmt(outcome.moved) }} 辆，调度里程
              {{ fmt(outcome.km) }} km。点击任务回看卸车所在时段。
            </p>
            <div class="scroll">
              <table>
                <thead>
                  <tr>
                    <th>车辆</th>
                    <th>派单</th>
                    <th>调出站</th>
                    <th>调入站</th>
                    <th>装车 → 卸车</th>
                    <th>计划 / 装 / 卸</th>
                    <th>里程</th>
                    <th>装卸段</th>
                  </tr>
                </thead>
                <tbody>
                  <tr
                    class="pointer"
                    v-for="j in jobs.slice((jobsPage - 1) * 14, jobsPage * 14)"
                    @click="task(j)"
                  >
                    <td>V{{ pad(j[1] + 1) }}</td>
                    <td>{{ time(j[0]) }}</td>
                    <td>{{ sites[j[3]].name }}</td>
                    <td>{{ sites[j[4]].name }}</td>
                    <td>{{ time(j[5]) }} → {{ time(j[6]) }}</td>
                    <td>{{ j[7] }} / {{ j[8] }} / {{ j[9] }}</td>
                    <td>{{ (j[10] / 1000).toFixed(2) }} km</td>
                    <td><button class="link" @click.stop="routeJob(j)">查路线</button></td>
                  </tr>
                </tbody>
              </table>
            </div>
            <p v-if="!jobs.length">
              {{ strategy ? '未找到匹配任务' : '无调度策略不派车。请选择库存响应或预测调度。' }}
            </p>
            <div v-else class="pager">
              <button @click="jobsPage--" :disabled="jobsPage <= 1">上一页</button>{{ jobsPage }} /
              {{ Math.ceil(jobs.length / 14)
              }}<button @click="jobsPage++" :disabled="jobsPage * 14 >= jobs.length">下一页</button>
            </div>
          </section>
        </template>
        <template v-if="tab === 4">
          <div class="grid3">
            <article class="box section" v-for="(r, i) in month.totals" :class="{ accent: i === 2 }">
              <h2>{{ data.strategies[i] }}</h2>
              <p>9 月累计模拟拒借</p>
              <strong>{{ fmt(r.miss) }}</strong> 次
              <p>
                满桩 {{ fmt(r.blocked) }} 次　·　调入 {{ fmt(r.moved) }} 辆<br />调度里程
                {{ fmt(r.km) }} km
              </p>
            </article>
          </div>
          <section class="box section">
            <div class="row between">
              <h2>每日拒借次数</h2>
              <small>实线 预测调度　/　虚线 库存响应</small>
            </div>
            <p>
              预测调度较库存响应{{ missdiff >= 0 ? '减少' : '增加' }}
              {{ fmt(Math.abs(missdiff)) }} 次拒借，调度里程变化
              {{ signed(month.totals[2].km - month.totals[1].km) }} km。{{
                dailyWorse.length
                  ? '拒借次数上升的日期为 9 月 ' + dailyWorse.join('、') + ' 日。'
                  : '没有拒借次数上升的日期。'
              }}
            </p>
            <Spark
              axis
              :a="month.days.map((r) => r[2].miss)"
              :b="month.days.map((r) => r[1].miss)"
              @pick="dayPick($event + 1)"
            />
            <div class="ticks">
              <span v-for="i in 30">{{ i }}</span>
            </div>
            <p>
              点击图中对应日期进入回放。每天独立从零点初始化，未跨日继承库存。所有策略使用相同的订单流与站点容量。
            </p>
          </section>
          <h2 style="margin: 26px 0 10px">基准研究 · 以下固定使用系数估算与全天调度</h2>
          <Research :data="data" @inspect="inspect" />
          <section class="box section">
            <div class="row between">
              <h2>车队规模与边际收益</h2>
              <select v-model.number="sweepID">
                <option v-for="(m, i) in models" :value="i">{{ m.name }}</option>
              </select>
            </div>
            <p>
              固定实验组 · 30 天历史请求，限载 10 辆，初始库存
              50%。每增加一辆调度车，能少拒绝多少次借车？
            </p>
            <div class="scroll">
              <table>
                <thead>
                  <tr>
                    <th>车队</th>
                    <th>无车</th>
                    <th>较前一档少拒借</th>
                    <th>满桩</th>
                    <th>里程</th>
                    <th>拒借高于库存响应的天数</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="(r, i) in sweeps">
                    <td>{{ r.trucks }} 辆</td>
                    <td>{{ fmt(r.miss) }}</td>
                    <td>{{ i ? signed(sweeps[i - 1].miss - r.miss) : '—' }}</td>
                    <td>{{ fmt(r.blocked) }}</td>
                    <td>{{ fmt(r.km) }} km</td>
                    <td>{{ r.worseDays }} 天</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </section>
        </template>
        <template v-if="tab === 5">
          <section class="box section">
            <h2>最近保存</h2>
            <p v-if="!saved.runs.length">
              {{
                offline
                  ? '离线演示不连接用户数据库。请在完整版中保存和复算实验。'
                  : '还没有实验。选择右上角的「保存实验」记录当前场景。'
              }}
            </p>
            <div v-else class="scroll">
              <table>
                <thead>
                  <tr>
                    <th>实验</th>
                    <th>本地保存时间</th>
                    <th>模型</th>
                    <th>车辆</th>
                    <th>无车 · 三种策略</th>
                    <th>预测调度里程</th>
                    <th></th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="r in saved.runs">
                    <td>#{{ r.id }} {{ r.label }}</td>
                    <td>{{ r.created }}</td>
                    <td>{{ models[r.config.model].name }} · {{ modes[r.config.routing ?? 0] }}</td>
                    <td>{{ r.config.trucks }}</td>
                    <td>{{ r.base }} / {{ r.react }} / {{ r.miss }}</td>
                    <td>{{ r.km }} km</td>
                    <td>
                      <button class="link" @click="restore(r.config)">复算 <ArrowRight /></button>
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
          </section>
          <section class="box section" v-if="saved.diffs.length">
            <h2>逐站策略收益</h2>
            <p>按配置去重后累计库存响应相对预测调度多出的异常次数。负数表示预测调度更差。</p>
            <div class="scroll">
              <table>
                <thead>
                  <tr>
                    <th>站点</th>
                    <th>不同场景</th>
                    <th>少拒借</th>
                    <th>少满桩</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="r in saved.diffs">
                    <td>{{ nameById[r[0]] }}</td>
                    <td>{{ r[1] }}</td>
                    <td>{{ signed(+r[2]) }}</td>
                    <td>{{ signed(+r[3]) }}</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </section>
        </template>
        <template v-if="tab === 6">
          <section class="box section">
            <h2>从原始记录到实验样本</h2>
            <p>
              仅保留 2025 年 8 月满足清洗规则且出发量至少 120
              次的站点。起点与终点都须入选。排除原因按顺序互斥统计。
            </p>
            <div class="scroll">
              <table>
                <thead>
                  <tr>
                    <th>原始骑行</th>
                    <th>编号问题</th>
                    <th>时间异常或超 2 小时</th>
                    <th>站点缺失</th>
                    <th>区域外</th>
                    <th>坐标问题</th>
                    <th>未入选站点</th>
                    <th>分析样本</th>
                  </tr>
                </thead>
                <tbody>
                  <tr>
                    <td>{{ fmt(Object.values(q).reduce((s, v) => s + v, 0)) }}</td>
                    <td v-for="k in ['id', 'time', 'station', 'boundary', 'coordinate', 'cohort', 'ok']">
                      {{ fmt(q[k] || 0) }}
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
          </section>
          <section class="box section methods">
            <h2>仿真边界与假设</h2>
            <h3>历史订单并不代表全部需求</h3>
            <p>
              记录里没有未成功借到车的人。仿真将实际完成的骑行当作请求；借车失败就取消对应归还。归还时无空桩则排队，每分钟重试，等待次数只在首次受阻时统计。未还车辆与在途车辆均参与库存守恒检查。
            </p>
            <h3>哪些值是估计的</h3>
            <p>
              站点容量取 12 加上八月出发量平方根除以 2.6
              后的四舍五入值。路网模式取有向最短距离，基准模式取局部平面直线距离乘 1.25。双峰仅在 06–10
              和 16–20 派车。车速 21 km/h，装卸各 3 分钟。里程在派单时计入。高峰加压在 07–09 或 17–19
              时每三次请求复制一次，预测端不可见。
            </p>
            <h3>派车规则</h3>
            <p>
              每半小时按库存或未来一小时预测净借出量调整站点目标库存，贪心生成候选站点对。用子集动态规划给
              1–6 辆车分派不冲突的任务，单次任务需在 29
              分钟内完成。只对本轮候选求最优分派，不保证全天最优。未卸完的车留在车上。
            </p>
            <h3>可复核的范围</h3>
            <p>
              公开骑行记录、站点位置与官方底图用于非商业学习分析。回放中的库存、缺车、满桩与调车均为模型输出。不同方案之间的差异不能直接视为真实运营收益。页面时间为当地记录时间。
            </p>
          </section>
          <section class="box section">
            <h2>来源与校验</h2>
            <p>
              <a href="https://citibikenyc.com/system-data" target="_blank" rel="noopener"
                >官方骑行档案 <ExternalLink /></a
              >　<a href="https://citibikenyc.com/data-sharing-policy" target="_blank" rel="noopener"
                >使用条款 <ExternalLink /></a
              >　美国人口普查局 TIGER/Line 2024 · Hudson County
            </p>
            <div class="scroll">
              <table>
                <thead>
                  <tr>
                    <th>源文件</th>
                    <th>大小</th>
                    <th>SHA-256</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="f in data.sources">
                    <td>
                      <a :href="f.url">{{ f.file }}</a>
                    </td>
                    <td>{{ fmt(f.bytes) }} B</td>
                    <td>
                      <code>{{ f.sha256 }}</code>
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
          </section>
        </template>
        <footer>
          CityFlow　/　非商业研究项目　·　历史骑行与模拟结果分列　·　当地时间　<a
            v-if="!offline"
            href="/showcase"
            >作品演示版</a
          ><span>v0.2.0</span>
        </footer>
        <div class="overlay" v-if="drawer" @click.self="drawer = ''">
          <div class="drawer" role="dialog" aria-modal="true">
            <div class="row between">
              <h2>{{ drawer === 'save' ? '保存当前实验' : '实验参数' }}</h2>
              <button class="plain" @click="drawer = ''"><X /></button>
            </div>
            <template v-if="drawer === 'scenario'">
              <p>同时重算当日回放和 9 月全月对照。三种策略共用以下参数。</p>
              <label
                >距离与班次<select v-model.number="draft.routing">
                  <option v-for="(m, i) in modes" :value="i">{{ m }}</option>
                </select></label
              >
              <label
                >预测模型<select v-model.number="draft.model">
                  <option v-for="(m, i) in models" :value="i">{{ m.name }}</option>
                </select></label
              >
              <label
                >需求情景<select v-model.number="draft.shock">
                  <option v-for="(s, i) in shocks" :value="i">{{ s }}</option>
                </select></label
              >
              <label
                >调度车数量 <b>{{ draft.trucks }} 辆</b
                ><input type="range" min="1" max="6" v-model.number="draft.trucks"
              /></label>
              <label
                >每辆调度车限载 <b>{{ draft.limit }} 辆</b
                ><input type="range" min="4" max="20" v-model.number="draft.limit"
              /></label>
              <label
                >初始库存比例 <b>{{ draft.fill }}%</b
                ><input type="range" min="25" max="75" step="5" v-model.number="draft.fill"
              /></label>
              <div class="row between">
                <button @click="draft = { ...data.default, routing: 1, day: settings.day }">
                  恢复默认</button
                ><button class="dark" :disabled="busy" @click="calculate(draft)">
                  <RefreshCw />{{ busy ? '计算中' : '应用并重算' }}
                </button>
              </div>
            </template>
            <template v-else
              ><p>保存单日的参数、三组结果、调度任务及各站点统计。按日期与参数复算。</p>
              <label>实验名称<input v-model="title" maxlength="80" @keyup.enter="save" /></label
              ><button class="dark" :disabled="busy || !title.trim()" @click="save">
                确认保存
              </button></template
            >
          </div>
        </div>
        <div v-if="toast || busy" class="toast">{{ busy ? '正在对照计算…' : toast }}</div>
      </div>
    </main>
  </div>
</template>
