export type Settings = {
  day: number
  trucks: number
  limit: number
  fill: number
  model: number
  shock: number
  routing: number
}
export type Site = { id: string; name: string; lon: number; lat: number; cap: number; aug: number }
export type Summary = {
  requests: number
  miss: number
  blocked: number
  km: number
  tasks: number
  moved: number
}
export type Outcome = Summary & { frames: number[][]; sites: number[][][]; jobs: number[][] }
export type Run = { config: Settings; policies: Outcome[]; actual: number[][][]; forecast: number[][][] }
export type Month = { totals: Summary[]; days: Summary[][] }
export type OD = { rows: [string, string, number, number, number, number][]; hourly: number[][] }
export type Pair = {
  id: string
  index: number
  name: string
  requests: number
  meanMiss: number
  ridgeMiss: number
  meanFull: number
  ridgeFull: number
  meanMoved: number
  ridgeMoved: number
  gap: number
  daily: number[]
}
export type Roads = {
  points: number[][]
  routes: number[][]
  ways: string[][]
  distance: number[][]
  access: number[]
  ids: string[]
  credit: string
  summary: {
    pairs: number
    nodes: number
    edges: number
    asymmetric: number
    oneway: number
    forbidden: number
    only: number
    skipped: number
    meanAccess: number
    maxAccess: number
    url: string
  }
}
export type Candidate = {
  routing: number
  model: number
  trucks: number
  miss: number
  blocked: number
  score: number
  km: number
  within: boolean
  hours: number
}
export const modes = ['系数估算', '路网全天', '路网双峰']
export type Data = {
  road_study: {
    rows: Candidate[]
    winners: Candidate[]
    checks: { km: number; miss: number; blocked: number; within: boolean; score: number }[]
    recost: { legacy: number; km: number; late: number; tasks: number }
    budget: number
  }
  database: string
  stations: Site[]
  default: Settings
  strategies: string[]
  month: Month
  holdout: {
    rides: number
    raw: number
    budget: number
    choice: number
    protocol: string
    source: { file: string; url: string; bytes: number; sha256: string }
    rows: {
      name: string
      mae: number | null
      score: number
      miss: number
      blocked: number
      km: number
      within: boolean
    }[]
  }
  paired: { stations: Pair[]; all: number[]; interval: number[] }
  sensitivity: (Summary & { fill: number; shock: number; model: number })[]
  quality: {
    days: [string, number][]
    months: [string, number, number, number, number][]
    quality: Record<string, number>
  }
  forecast: {
    models: {
      name: string
      mae: number
      rmse: number
      borrow: { mae: number }
      returns: { mae: number }
      daily: { mae: number; rmse: number }[]
    }[]
    observations: number
    train_days: number
  }
  sweep: (Summary & { trucks: number; model: number; worseDays: number; vsReactive: number })[]
  sources: { file: string; url: string; bytes: number; sha256: string }[]
}
export type History = {
  runs: {
    id: number
    label: string
    created: string
    config: Settings
    base: number
    react: number
    miss: number
    blocked: number
    km: number
  }[]
  diffs: [string, number, number, number][]
}
export type Geo = Record<string, number[][][][]>
export const fmt = (x: number) => x.toLocaleString('en-US', { maximumFractionDigits: 2 })
export const pad = (n: number) => String(n).padStart(2, '0')
export const time = (n: number) => pad(Math.floor(n / 60)) + ':' + pad(n % 60)
export const signed = (x: number) => (x > 0 ? '+' : '') + fmt(x)
declare global {
  interface Window {
    CITYFLOW?: Record<string, any>
  }
}
export const offline = !!window.CITYFLOW
export async function api<T>(url: string, body?: any): Promise<T> {
  if (window.CITYFLOW) {
    async function unpack(key: string) {
      const data = window.CITYFLOW![key]
      if (data === undefined) throw Error('该操作需要本机计算服务')
      const bytes = Uint8Array.from(atob(data), (x) => x.charCodeAt(0))
      const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'))
      return new Response(stream).json()
    }
    if (url === 'run') {
      const { routing, model, day } = body
      const [[actual, base], forecast, response, predict] = await Promise.all([
        unpack('observed' + day),
        unpack('forecast' + model + '-' + day),
        unpack('response' + routing + '-' + day),
        unpack('prediction' + routing + '-' + model + '-' + day),
      ])
      return { config: { ...body }, actual, forecast, policies: [base, response, predict] } as T
    }
    return unpack(url === 'month' ? 'month' + body.routing + '-' + body.model : url)
  }
  const r = await fetch(
    '/api/' + url,
    body
      ? { method: 'POST', body: JSON.stringify(body), headers: { 'Content-Type': 'application/json' } }
      : {},
  )
  if (!r.ok) throw Error('请求失败，请检查本机服务和参数 (' + r.status + ')')
  return r.json()
}
