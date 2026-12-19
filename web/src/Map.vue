<script setup lang="ts">
import { ref, onMounted, onUnmounted, watch } from 'vue'
import { Plus, Minus, LocateFixed } from 'lucide-vue-next'
import type { Site, Geo, Roads } from './types'
const props = defineProps<{
  roads?: Roads
  geo: Geo
  sites: Site[]
  status: number[][]
  selected: number
  jobs: number[][]
  mode: number
  minute: number
}>()
const emit = defineEmits<{ select: [id: number] }>()
const can = ref<HTMLCanvasElement>(),
  hover = ref(-1)
let w = 0,
  h = 0,
  scale = 1,
  dx = 0,
  dy = 0,
  drag = false,
  sx = 0,
  sy = 0,
  moved = false
let obs: ResizeObserver,
  points: number[][] = []
const layer = document.createElement('canvas')
const project = (x: number, y: number) => [
  w / 2 + dx + (x + 74.055) * scale * 0.758,
  h / 2 + dy - (y - 40.73055) * scale,
]
let zoom = 1
const colors = ['#46dfc3', '#ffaf54', '#fa657d', '#7ea3ff']
function base() {
  if (!can.value || !props.geo) return
  const box = can.value.getBoundingClientRect()
  w = box.width
  h = box.height
  if (!w || !h) return
  const ratio = Math.min(devicePixelRatio, 2)
  layer.width = can.value.width = Math.round(w * ratio)
  layer.height = can.value.height = Math.round(h * ratio)
  scale = Math.min(w / 0.056, h / 0.055) * zoom
  const c = layer.getContext('2d')!
  c.scale(ratio, ratio)
  c.fillStyle = '#122941'
  c.fillRect(0, 0, w, h)
  for (const k of ['minor', 'major', 'water']) {
    c.strokeStyle = k === 'major' ? '#425a71' : '#2a4259'
    c.lineWidth = (k === 'major' ? 1.75 : 0.88) * Math.sqrt(zoom)
    c.fillStyle = '#091c30'
    for (const feature of props.geo[k]) {
      c.beginPath()
      for (const path of feature)
        path.forEach(([x, y], i) => {
          const [u, v] = project(x, y)
          if (i) c.lineTo(u, v)
          else c.moveTo(u, v)
        })
      if (k === 'water') c.fill('evenodd')
      else c.stroke()
    }
  }
  for (const [label, x, y] of [
    ['JERSEY CITY', -74.066, 40.737],
    ['HOBOKEN', -74.035, 40.7576],
    ['HUDSON RIVER', -74.012, 40.737],
    ['BAYONNE', -74.105, 40.682],
    ['曼哈顿', -74.002, 40.726],
  ] as [string, number, number][]) {
    const [u, v] = project(x, y)
    c.font = '600 11px Segoe UI'
    c.fillStyle = '#7790a9'
    c.textAlign = 'center'
    c.save()
    c.translate(u, v)
    if (label === 'HUDSON RIVER') c.rotate(-1.29)
    c.fillText(label, 0, 0)
    c.restore()
  }
  points = props.sites.map((s) => project(s.lon, s.lat))
  render()
}
function unhover() {
  hover.value = -1
  render()
}
function leg(a: number, b: number) {
  const r = props.roads
  return r
    ? r.routes[a * props.sites.length + b].map((id) => project(r.points[id][0], r.points[id][1]))
    : [points[a], points[b]]
}
function progress(path: number[][], ratio: number) {
  const lengths = path.slice(1).map(([x, y], i) => Math.hypot(x - path[i][0], y - path[i][1]))
  let remaining = ratio * lengths.reduce((a, b) => a + b, 0)
  for (let i = 0; i < lengths.length; i++) {
    if (remaining < lengths[i])
      return path[i].map((x, k) => x + ((path[i + 1][k] - x) * remaining) / lengths[i])
    remaining -= lengths[i]
  }
  return path[path.length - 1]
}
function render() {
  if (!can.value || !points.length) return
  const c = can.value.getContext('2d')!
  c.resetTransform()
  c.drawImage(layer, 0, 0)
  c.scale(layer.width / w, layer.height / h)
  for (const [start, truck, origin, a, b, pick, drop] of props.jobs) {
    if (start > props.minute || drop < props.minute) continue
    const first = leg(origin, a),
      second = leg(a, b)
    c.beginPath()
    for (const [x, y] of [...first, ...second]) c.lineTo(x, y)
    c.setLineDash(props.roads ? [] : [5, 3])
    c.strokeStyle = '#edf9ffcc'
    c.lineWidth = 1.7
    c.stroke()
    c.setLineDash([])
    const [px, py] =
      props.minute < pick
        ? progress(first, (props.minute - start) / Math.max(1, pick - start - 3))
        : progress(second, (props.minute - pick) / Math.max(1, drop - pick - 3))
    c.fillStyle = '#fff'
    c.fillRect(px - 5, py - 5, 10, 10)
    c.fillStyle = '#304370'
    c.font = 'bold 9px Arial'
    c.textAlign = 'center'
    c.fillText(String(truck + 1), px, py + 3)
  }
  const chosen = hover.value >= 0 ? hover.value : props.selected
  points.forEach(([x, y], i) => {
    const [b, r, fail, blocked] = props.status[i],
      rate = b / props.sites[i].cap
    const color =
      colors[
        props.mode
          ? fail + blocked > 10
            ? 2
            : fail + blocked
              ? 1
              : 3
          : rate <= 0.15
            ? 2
            : rate >= 0.85
              ? 1
              : 0
      ]
    const rad =
      (props.mode
        ? 3 + Math.min(10, Math.sqrt(fail + blocked))
        : 3.2 + Math.min(3.6, Math.sqrt(r) * 0.34)) * Math.pow(zoom, 0.28)
    c.fillStyle = color + '29'
    c.beginPath()
    c.arc(x, y, rad * 1.83, 0, Math.PI * 2)
    c.fill()
    c.fillStyle = color
    c.beginPath()
    c.arc(x, y, rad, 0, Math.PI * 2)
    c.fill()
    c.strokeStyle = '#0b2335'
    c.lineWidth = 1
    c.stroke()
  })
  const [x, y] = points[chosen]
  c.beginPath()
  c.arc(x, y, 11, 0, Math.PI * 2)
  c.lineWidth = 2
  c.strokeStyle = 'white'
  c.stroke()
  const label = props.sites[chosen].name
  c.font = '600 12px Segoe UI'
  const t =
    (label.length > 25 ? label.slice(0, 23) + '…' : label) +
    '   ' +
    props.status[chosen][0] +
    '/' +
    props.sites[chosen].cap
  const tw = c.measureText(t).width + 22,
    tx = Math.min(w - tw - 6, Math.max(6, x - tw / 2)),
    ty = y > 82 ? y - 48 : y + 17
  if (x < 0 || x > w || y < 0 || y > h) return
  c.fillStyle = 'white'
  c.beginPath()
  c.roundRect(tx, ty, tw, 28, 6)
  c.fill()
  c.fillStyle = '#152a43'
  c.textAlign = 'center'
  c.fillText(t, tx + tw / 2, ty + 18)
}
function hit(e: PointerEvent) {
  let d = 15,
    idx = -1
  points.forEach(([x, y], i) => {
    const z = Math.hypot(e.offsetX - x, e.offsetY - y)
    if (z < d) {
      d = z
      idx = i
    }
  })
  return idx
}
function move(e: PointerEvent) {
  if (drag) {
    if (Math.abs(e.clientX - sx) + Math.abs(e.clientY - sy) > 2) moved = true
    dx += e.clientX - sx
    dy += e.clientY - sy
    sx = e.clientX
    sy = e.clientY
    base()
  } else {
    hover.value = hit(e)
    render()
  }
}
function down(e: PointerEvent) {
  sx = e.clientX
  sy = e.clientY
  drag = true
  moved = false
  can.value?.setPointerCapture(e.pointerId)
}
function up(e: PointerEvent) {
  drag = false
  const i = hit(e)
  if (!moved && i >= 0) emit('select', i)
}
function magnify(f: number) {
  if (!f) {
    dx = dy = 0
    zoom = 1
  } else {
    const old = zoom
    zoom = Math.max(0.8, Math.min(4, zoom * f))
    dx *= zoom / old
    dy *= zoom / old
  }
  base()
}
onMounted(() => {
  obs = new ResizeObserver(base)
  obs.observe(can.value!)
  base()
})
onUnmounted(() => obs.disconnect())
watch(() => props.geo, base)
watch(() => [props.status, props.selected, props.mode, props.minute], render)
</script>
<template>
  <div class="mapCanvas">
    <canvas
      ref="can"
      aria-label="按经纬度绘制的站点分布，可拖动、缩放和点击站点"
      @pointermove="move"
      @pointerleave="unhover"
      @pointerdown="down"
      @pointerup="up"
      @pointercancel="drag = false"
    ></canvas>
    <div class="tools">
      <button title="放大" @click="magnify(1.3)"><Plus /></button
      ><button title="缩小" @click="magnify(1 / 1.3)"><Minus /></button
      ><button title="重置地图" @click="magnify(0)"><LocateFixed /></button>
    </div>
    <a
      class="osm"
      v-if="roads"
      target="_blank"
      rel="noopener"
      href="https://www.openstreetmap.org/copyright"
      >© OpenStreetMap contributors · ODbL</a
    >
    <div class="legend" :style="roads ? { bottom: '25px' } : {}">
      <span
        v-for="(name, i) in mode
          ? ['无异常', '1–10 次', '超过 10 次']
          : ['正常', '接近满桩', '即将无车']"
        :key="name"
        ><i :style="{ background: colors[mode && i === 0 ? 3 : i] }"></i>{{ name }}</span
      >
    </div>
  </div>
</template>
