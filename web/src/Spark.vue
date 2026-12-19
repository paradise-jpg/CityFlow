<script setup lang="ts">
import { computed } from 'vue'
const p = defineProps<{
  a: number[]
  b?: number[]
  color?: string
  bar?: boolean
  marker?: number
  axis?: boolean
}>()
const emit = defineEmits<{ pick: [i: number] }>()
const peak = computed(() => Math.max(...p.a, ...(p.b || []), 1) * 1.06)
const x = (i: number) => 4 + (392 * (i + 0.5)) / p.a.length
const y = (v: number) => 94 - (86 * v) / peak.value
const points = (v: number[]) => v.map((n, i) => x(i) + ',' + y(n)).join(' ')
</script>
<template>
  <svg viewBox="0 0 400 100" preserveAspectRatio="none" class="plot">
    <path
      v-if="axis"
      d="M0 9H400M0 51H400M0 94H400"
      fill="none"
      stroke="#e4eaf0"
      stroke-dasharray="4 3"
    />
    <g v-if="bar">
      <rect
        v-for="(v, i) in a"
        :key="i"
        :x="x(i) - 140 / a.length"
        :y="y(v)"
        :height="94 - y(v)"
        :width="280 / a.length"
        rx="2"
        :fill="i === marker ? '#172b42' : color || '#16b298'"
      />
    </g>
    <g v-else>
      <polygon
        :points="x(0) + ',94 ' + points(a) + ' ' + x(a.length - 1) + ',94'"
        :fill="color || '#0ba688'"
        fill-opacity=".10"
      />
      <polyline
        :points="points(a)"
        fill="none"
        :stroke="color || '#0ba688'"
        stroke-width="2.25"
        vector-effect="non-scaling-stroke"
        stroke-linejoin="round"
      />
    </g>
    <polyline
      v-if="b"
      :points="points(b)"
      stroke="#7383eb"
      stroke-width="2"
      vector-effect="non-scaling-stroke"
      stroke-linejoin="round"
      fill="none"
      stroke-dasharray="4 3"
    />
    <path
      v-if="marker !== undefined"
      :d="'M' + x(marker) + ' 0V96'"
      stroke="#425777"
      stroke-dasharray="3 3"
    />
    <rect
      v-for="(v, i) in a"
      :key="i"
      :x="x(i) - 196 / a.length"
      y="0"
      :width="392 / a.length"
      height="100"
      fill="transparent"
      @click="emit('pick', i)"
    >
      <title>{{ a.length === 24 ? i + ':00' : i + 1 }} · {{ v }}{{ b ? ' / ' + b[i] : '' }}</title>
    </rect>
  </svg>
</template>
