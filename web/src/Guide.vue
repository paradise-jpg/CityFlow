<script setup lang="ts">
import { computed, ref } from 'vue'
import { ArrowLeft, ArrowRight, BookOpen, X } from 'lucide-vue-next'
import { fmt, offline, time } from './types'
import type { Data, Run, Month, Roads } from './types'
const p = defineProps<{
  tab: number
  run: Run
  month: Month
  data: Data
  station: number
  step: number
  side: number
  roads: Roads
  pair: number[]
  busy: boolean
  strategy: number
}>()
const emit = defineEmits<{ go: [tab: number] }>()
const open = ref(location.hash === '#tour')
const pages = [0, 1, 2, 3, 7, 4, 5, 6]
const titles = [
  '城市回放',
  '供需分析',
  '需求预测',
  '调度任务',
  '策略实验',
  '实验档案',
  '数据与方法',
  '路网与排班',
]
const index = computed(() => pages.indexOf(p.tab))
const lesson = computed(() => {
  const site = p.data.stations[p.station]
  const [a, b] = p.pair
  const [none, react, pred] = p.run.policies.map((r) => r.sites[p.step][p.station][3])
  const flow = p.side ? '归还' : '借出'
  const example = p.run.policies[p.strategy].jobs.find((j) => j[3] === p.station)
  const [, r, q] = p.month.totals
  const diff = r.miss - q.miss
  const hr = 8
  return [
    [
      '为什么有车也会出问题？',
      '站点停满了，下一位还车的人就得等。点地图上方的三种策略，看看货车提前搬走一些单车有什么用。',
      site.name +
        ' 到 ' +
        time((p.step + 1) * 15) +
        ' 在无调度、库存响应、预测调度下的满桩等待依次为 ' +
        [none, react, pred].join('、') +
        ' 次。上方卡片统计全城，站点卡片只看这一站。',
    ],
    [
      '车从哪里来，又去了哪里？',
      '在「起终点流向」搜索 ' + site.id + '。站名出现在第一列表示从这里骑走，出现在第二列表示骑到这里。',
      '这里统计已完成的历史骑行。两站之间的往返分成两行，不能从中直接看出有多少人没借到车。',
    ],
    [
      '能提前看出早高峰吗？',
      '在「逐站预测核对」切换借出和归还，再看 08 列。预测归还多于借出时，需要提前留出空车位。',
      site.name +
        ' 从 08 点到 09 点' +
        flow +
        ' ' +
        p.run.actual[hr][p.station][p.side] +
        ' 辆，预测 ' +
        p.run.forecast[hr][p.station][p.side] +
        ' 辆。MAE 是平均相差几辆，RMSE 对大误差更敏感。',
    ],
    [
      '哪辆货车执行了调运？',
      '搜索 ' +
        site.id +
        '，核对调出站和调入站。「计划 / 装 / 卸」分别是想搬多少、实际装上多少、最终卸下多少。',
      example
        ? '例如 ' +
          time(example[0]) +
          ' 派出 ' +
          (example[1] + 1) +
          ' 号车，从 ' +
          site.name +
          ' 装上 ' +
          example[8] +
          ' 辆，目的地是 ' +
          p.data.stations[example[4]].name +
          '。点「查路线」看装卸两站之间的路。'
        : '当前策略当天没有从选中站调出的任务。试试切换到预测调度或换一个站。',
    ],
    [
      '为什么要分开算去程和返程？',
      '交换 A、B 看单行与转向规则带来的差异。再往下调低月里程预算，观察车队规模和模型是否改变。',
      'A 到 B 是 ' +
        fmt(p.roads.distance[a][b]) +
        ' 米，反向是 ' +
        fmt(p.roads.distance[b][a]) +
        ' 米。表里加权损失 = 拒借次数 + 满桩次数 × 0.5，越低越好。',
    ],
    [
      '提前派车，整个月有用吗？',
      '比较顶部卡片。折线越低，表示当天借不到车的次数越少。点某天可以回到当天的地图。',
      '9 月预测调度比库存响应' +
        (diff >= 0 ? '少' : '多') +
        fmt(Math.abs(diff)) +
        ' 次拒借，调度里程' +
        (q.km >= r.km ? '增加' : '减少') +
        ' ' +
        fmt(Math.abs(q.km - r.km)) +
        ' km。下方基准研究使用独立的固定参数。',
    ],
    [
      '怎样复查做过的实验？',
      '本机版将当天的配置、三种策略、逐站库存和调运任务一起写入 MySQL。用「复算」按原参数重新运行。',
      offline
        ? '演示版只包含汇总与模拟输出，未连接个人数据库，所以这里没有历史档案。'
        : p.data.database === 'MySQL'
          ? '点击「保存实验」可记录当前方案。下方的逐站差异按配置去重。'
          : '当前是只读模式，档案保存需要 MySQL。',
    ],
    [
      '哪些是真实记录，哪些是模拟结果？',
      '表格展示数据清洗过程。从公开骑行记录中筛选出 ' +
        fmt(p.data.quality.quality.ok) +
        ' 条，再用相同请求比较不同调度策略。',
      '历史文件只包含完成的骑行。站点容量和初始库存是模型假设，拒借、等待和里程均为模拟结果。',
    ],
  ][index.value]
})
function advance(delta: number) {
  const i = pages[index.value + delta]
  if (i === undefined) {
    open.value = false
    return
  }
  emit('go', i)
}
</script>
<template>
  <div class="learn" v-if="!open">
    <button class="link" @click="open = true"><BookOpen />本页讲解</button>
    <span>{{ lesson[0] }}</span>
    <a v-if="offline" href="https://github.com/paradise-jpg/CityFlow" target="_blank" rel="noopener"
      >GitHub ↗</a
    >
  </div>
  <section v-else class="guide" aria-label="分步导览">
    <div class="row between">
      <strong>导览 {{ index + 1 }} / {{ pages.length }}　{{ titles[tab] }}</strong>
      <button class="plain" aria-label="关闭导览" @click="open = false"><X /></button>
    </div>
    <h2>{{ lesson[0] }}</h2>
    <p>{{ lesson[1] }}</p>
    <p class="finding">{{ lesson[2] }}</p>
    <div class="row between">
      <button class="plain" :disabled="!index || busy" @click="advance(-1)"><ArrowLeft />上一步</button>
      <button class="dark" :disabled="busy" @click="advance(1)">
        {{ index === 7 ? '结束导览' : '下一步 · ' + titles[pages[index + 1]] }}<ArrowRight />
      </button>
    </div>
  </section>
</template>
<style scoped>
.learn {
  display: flex;
  align-items: center;
  gap: 10px;
  margin: -5px 0 14px;
  color: #50677e;
  font-size: 13px;
}
.learn button {
  background: #e1f3ef;
  padding: 5px 10px;
}
.learn a {
  margin-left: auto;
  white-space: nowrap;
}
.guide {
  border: 1px solid #b7dbd6;
  border-left: 4px solid #058474;
  padding: 13px 19px;
  margin-bottom: 16px;
  border-radius: 12px;
  background: linear-gradient(112deg, #f2fffc, #fff);
}
.guide strong {
  font-size: 12px;
  letter-spacing: 0.5px;
  color: #087567;
}
.guide p {
  color: #405771;
  line-height: 1.65;
  margin: 6px 0;
}
.guide .finding {
  color: #10384a;
  font-weight: 550;
  margin-bottom: 10px;
}
.guide h2 {
  font-size: 18px;
}
@media (max-width: 580px) {
  .learn span {
    display: none;
  }
  .guide {
    padding: 10px 12px;
  }
  .guide button {
    padding: 6px;
    font-size: 12px;
  }
}
</style>
