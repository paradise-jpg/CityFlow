<script setup lang="ts">
import { computed, ref } from 'vue'
import type { Data, Pair } from './types'
import { fmt, signed } from './types'
import { ArrowRight } from 'lucide-vue-next'
const p = defineProps<{ data: Data }>()
const emit = defineEmits<{ inspect: [index: number, day: number] }>()
const cap = ref(11000),
  weight = ref(0.5),
  limit = ref(4),
  shock = ref(0),
  page = ref(0),
  filter = ref('')
const models = computed(() => p.data.forecast.models)
const opt = computed(() =>
  p.data.sweep
    .map((r) => ({ ...r, cost: r.miss + weight.value * r.blocked }))
    .filter((r) => r.trucks <= limit.value && r.km <= cap.value)
    .sort((a, b) => a.cost - b.cost || a.km - b.km),
)
const best = computed(() => opt.value[0])
const paired = computed(() => p.data.paired)
const rows = computed(() =>
  paired.value.stations.filter((r) =>
    (r.id + ' ' + r.name).toLowerCase().includes(filter.value.toLowerCase()),
  ),
)
function peak(r: Pair) {
  return r.daily.findIndex((x) => Math.abs(x) === Math.max(...r.daily.map(Math.abs))) + 1
}
const sensitivity = computed(() =>
  [30, 40, 50, 60, 70].map((f) =>
    p.data.sensitivity.filter((r) => r.shock === shock.value && r.fill === f),
  ),
)
</script>
<template>
  <section class="box section">
    <h2>里程预算下的方案选择</h2>
    <p>
      从 18 组已完成的 30 日实验中选择。固定限载 10 辆、初始库存
      50%、无额外压力。目标分数为拒借次数加上满桩次数乘权重，越低越好，同分时选择里程更短的组合。
    </p>
    <div class="tune">
      <label
        >月里程上限 <b>{{ fmt(cap) }} km</b
        ><input type="range" min="3000" max="20000" step="100" v-model.number="cap"
      /></label>
      <label
        >车辆上限 <b>{{ limit }} 辆</b><input type="range" min="1" max="6" v-model.number="limit"
      /></label>
      <label
        >满桩权重 <b>{{ weight.toFixed(1) }}</b
        ><input type="range" min="0" max="2" step="0.1" v-model.number="weight"
      /></label>
    </div>
    <div class="result" v-if="best">
      <strong>{{ best.trucks }} 辆车　·　{{ models[best.model].name }}</strong
      ><span>{{ opt.length }} 组满足约束　·　剩余里程 {{ fmt(cap - best.km) }} km</span>
    </div>
    <p v-else class="result">没有候选方案满足约束。可尝试提高里程上限，或以无调度为对照。</p>
    <div class="scroll" v-if="best">
      <table>
        <thead>
          <tr>
            <th>前 3 名</th>
            <th>模型</th>
            <th>车辆</th>
            <th>拒借</th>
            <th>满桩</th>
            <th>里程 km</th>
            <th>目标分数</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="(r, i) in opt.slice(0, 3)" :class="{ chosen: !i }">
            <td>{{ i + 1 }}</td>
            <td>{{ models[r.model].name }}</td>
            <td>{{ r.trucks }}</td>
            <td>{{ r.miss }}</td>
            <td>{{ r.blocked }}</td>
            <td>{{ fmt(r.km) }}</td>
            <td>{{ fmt(r.cost) }}</td>
          </tr>
        </tbody>
      </table>
    </div>
    <p>这里用 9 月结果做回顾性选择。下方独立验证使用提前锁定的参数，不跟随滑块变化。</p>
  </section>
  <section class="box section">
    <h2>跨月验证　·　2025 年 10 月</h2>
    <p>
      用 9 月的 11,000 km 预算、满桩权重 0.5 选出 3
      辆车和四周同期均值。冻结模型参数、站点集合和库存规则后，用 10 月
      {{ fmt(data.holdout.rides) }} 条历史骑行重新仿真。按相同日均里程换算，31 天预算为
      {{ fmt(data.holdout.budget) }} km。
    </p>
    <div class="scroll">
      <table>
        <thead>
          <tr>
            <th>策略</th>
            <th>预测 MAE</th>
            <th>拒借</th>
            <th>满桩</th>
            <th>里程 km</th>
            <th>分数 ↓</th>
            <th>预算内</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="(r, i) in data.holdout.rows" :class="{ chosen: i === data.holdout.choice }">
            <td>{{ r.name }}{{ i === data.holdout.choice ? ' · 预选' : '' }}</td>
            <td>{{ r.mae ?? '—' }}</td>
            <td>{{ fmt(r.miss) }}</td>
            <td>{{ fmt(r.blocked) }}</td>
            <td>{{ fmt(r.km) }}</td>
            <td>{{ fmt(r.score) }}</td>
            <td>{{ r.within ? '是' : '否' }}</td>
          </tr>
        </tbody>
      </table>
    </div>
    <p>
      预选方案比岭回归多 20 次拒借，少 227 次满桩。权重 0.5
      下，预选方案得分更低。如果只关心借车成功率，本月岭回归占优。本次只检验了一个额外月份，结果不能外推到所有季节。
    </p>
    <a :href="data.holdout.source.url">10 月官方档案</a>　<small
      >{{ fmt(data.holdout.raw) }} 条原始记录 · 规则指纹 {{ data.holdout.protocol.slice(0, 12) }}</small
    >
  </section>
  <section class="box section">
    <h2>为什么预测误差低，拒借次数却更多？</h2>
    <p>
      固定三车、限载 10 辆、初始库存 50%。以四周均值为参照，岭回归在 30 天中有
      {{ paired.all.filter((n) => n < 0).length }} 天拒借更少，{{
        paired.all.filter((n) => n > 0).length
      }}
      天更多，合计变化 {{ signed(paired.all.reduce((a, b) => a + b, 0)) }} 次。按 7 天为块做 5,000
      次循环重采样，差值的 2.5% 到 97.5% 分位为 {{ paired.interval[0] }} 至
      {{ paired.interval[1] }} 次。区间跨过零，仍需更多月份验证。
    </p>
    <div class="row between filters">
      <input v-model="filter" @input="page = 0" placeholder="搜索站点差异" /><small
        >按拒借变化绝对值排序 · 正数代表岭回归更差</small
      >
    </div>
    <div class="scroll">
      <table>
        <thead>
          <tr>
            <th>站点</th>
            <th>均值拒借</th>
            <th>回归拒借</th>
            <th>变化</th>
            <th>满桩变化</th>
            <th>调入变化</th>
            <th>差异最大日</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="r in rows.slice(page * 6, page * 6 + 6)">
            <td>{{ r.name }}</td>
            <td>{{ r.meanMiss }}</td>
            <td>{{ r.ridgeMiss }}</td>
            <td :class="r.gap > 0 ? 'bad' : 'good'">{{ signed(r.gap) }}</td>
            <td>{{ signed(r.ridgeFull - r.meanFull) }}</td>
            <td>{{ signed(r.ridgeMoved - r.meanMoved) }}</td>
            <td>
              <button
                v-if="r.daily.some(Boolean)"
                class="link"
                @click="emit('inspect', r.index, peak(r))"
              >
                9 月 {{ peak(r) }} 日 <ArrowRight /></button
              ><span v-else>—</span>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
    <div class="pager">
      <button :disabled="page <= 0" @click="page--">上一页</button>{{ page + 1 }} /
      {{ Math.max(1, Math.ceil(rows.length / 6))
      }}<button :disabled="page * 6 + 6 >= rows.length" @click="page++">下一页</button>
    </div>
    <p>
      点日期跳到该站点的默认岭回归场景。预测误差对每个站点、小时等权，缺车只在库存耗尽时发生。这里能定位差异，不能据此断定某一次派车是唯一原因。
    </p>
  </section>
  <section class="box section">
    <div class="row between">
      <h2>初始库存敏感性</h2>
      <select v-model.number="shock" aria-label="敏感性场景">
        <option :value="0">历史回放</option>
        <option :value="1">早高峰加压</option>
        <option :value="2">晚高峰加压</option>
      </select>
    </div>
    <p>
      固定三车、限载 10
      辆。改变每个站点的起始库存比例也会改变全城车辆总量。检查模型排序是否稳定，并观察缺车和满桩之间的取舍。
    </p>
    <div class="scroll">
      <table>
        <thead>
          <tr>
            <th>全天起始比例</th>
            <th>均值拒借</th>
            <th>回归拒借</th>
            <th>拒借差异</th>
            <th>均值满桩</th>
            <th>回归满桩</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="[a, b] in sensitivity">
            <td>{{ a.fill }}%</td>
            <td>{{ fmt(a.miss) }}</td>
            <td>{{ fmt(b.miss) }}</td>
            <td :class="b.miss > a.miss ? 'bad' : 'good'">{{ signed(b.miss - a.miss) }}</td>
            <td>{{ fmt(a.blocked) }}</td>
            <td>{{ fmt(b.blocked) }}</td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>
</template>
<style scoped>
.tune {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 26px;
  margin: 22px 0;
}
.tune b {
  float: right;
}
.result {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  padding: 16px 19px;
  border-radius: 10px;
  background: #e8f7f3;
  color: #086f63;
}
.result strong {
  font-size: 19px;
}
.tune input {
  display: block;
  margin: 16px 0;
}
.good {
  color: #008777;
}
.bad {
  color: #d45037;
}
@media (max-width: 760px) {
  .tune {
    grid-template-columns: 1fr;
    gap: 10px;
  }
}
</style>
