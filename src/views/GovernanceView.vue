<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import {
  AlertTriangle, BarChart3, BookOpen, Check, ChevronRight, ClipboardList, FlaskConical,
  History, Leaf, LoaderCircle, PlaySquare, RefreshCw, Save, Scale, Settings2, ShieldCheck,
  Sparkles, Stethoscope, TrendingDown, TrendingUp, UsersRound, Utensils, Video,
} from 'lucide-vue-next'
import AssessmentForm from './AssessmentForm.vue'
import ContentStudio from './ContentStudio.vue'
import Sheet from '../components/Sheet.vue'
import TrendChart from '../components/TrendChart.vue'
import { errorMessage, getExperiment } from '../lib/api'
import { capabilityNames, dietNames, nutrition, shortDate } from '../lib/format'
import type {
  AssessmentOptions, Context, ExperimentReport, NoteData, Resident, RuleData, State, WriteAction,
} from '../types'

const props = defineProps<{
  state: State
  ctx: Context
  busy: boolean
  write: WriteAction
  select: (patch: Partial<Context>) => Promise<void>
  notify: (text: string) => void
}>()
const emit = defineEmits<{ 'open-video': [id: string] }>()

const active = ref('nutrition')
const report = ref<ExperimentReport | null>(null)
const reportLoading = ref(false)
const reportError = ref('')
const residentSheet = ref<Resident | null>(null)
function capabilityLabel(value: unknown) {
  return capabilityNames[String(value)] || String(value || '')
}
const cameraOpen = ref(false)
const videoPushOpen = ref(false)
const videoPushId = ref('')
const videoPushNote = ref('')
const noteText = ref('')
const saving = ref(false)
const ruleForm = reactive({
  kind: 'nutrition' as 'nutrition' | 'texture',
  from_dish: 1,
  to_dish: 29,
  nutrient: 'protein',
  rationale: '',
})
const modelForm = reactive({ enabled: true, ranker: 'hybrid', min_events: 5 })
const quotaForm = reactive<Record<string, number>>({})
const menuForm = reactive({ days: 3, target_per_meal: 10 })

const isAdmin = computed(() => props.state.role === 'admin')
const tabs = computed(() => isAdmin.value ? [
  { id: 'dashboard', label: '运营总览', icon: BarChart3 },
  { id: 'model', label: '推荐治理', icon: Scale },
  { id: 'experiment', label: '算法实验', icon: FlaskConical },
  { id: 'rules', label: '替代规则', icon: BookOpen },
  { id: 'content', label: '内容库', icon: BookOpen },
  { id: 'settings', label: '规则与设置', icon: Settings2 },
  { id: 'audit', label: '审核日志', icon: History },
] : [
  { id: 'nutrition', label: '营养分析', icon: Leaf },
  { id: 'menu', label: '菜单与缺口', icon: Utensils },
  { id: 'rules', label: '替代规则', icon: BookOpen },
  { id: 'residents', label: '重点长者', icon: UsersRound },
  { id: 'videos', label: '小课堂', icon: PlaySquare },
  { id: 'content', label: '内容库', icon: BookOpen },
])
const kpis = computed(() => props.state.kpis)
const residents = computed(() => props.state.residents)
const menu = computed(() => props.state.menu)
const rules = computed(() => props.state.rules)
const notes = computed(() => props.state.notes)
const audit = computed(() => props.state.audit)
const settings = computed(() => props.state.settings)
const videos = computed(() => props.state.videos)
const myths = computed(() => props.state.myths)
const highRisk = computed(() => residents.value
  .filter(person => Number(person.frailty || 0) >= 2 || person.weight_loss || person.tube_feeding)
  .slice(0, 12))
const menuNutrition = computed(() => nutrition(menu.value.dishes || []))
const openNotes = computed(() => notes.value.filter(note => note.status === 'open'))
const draftRules = computed(() => rules.value.filter(rule => rule.status === 'draft'))
const modelScope = computed(() => kpis.value?.model)
const eligibleRanking = computed(() => props.state.ranked.slice(0, 8))
const experimentModels = computed(() => {
  if (!report.value) return []
  return [
    ...report.value.warm.models.map(model => ({ ...model, split: '已知菜品' })),
    ...report.value.cold.models.map(model => ({ ...model, split: '新菜冷启动' })),
  ]
})
const dateChoices = computed(() => {
  const base = new Date(props.state.today + 'T12:00:00')
  return [0, 1, 2].map(offset => {
    const date = new Date(base)
    date.setDate(date.getDate() + offset)
    const value = date.toLocaleDateString('en-CA', { timeZone: 'Asia/Shanghai' })
    return { value, label: offset === 0 ? '今天' : offset === 1 ? '明天' : '后天' }
  })
})

watch(() => props.state.role, role => { active.value = role === 'admin' ? 'dashboard' : 'nutrition' }, { immediate: true })
watch(() => props.state.settings, value => {
  if (!value) return
  Object.assign(modelForm, value.model || {})
  Object.assign(menuForm, value.menu || {})
  for (const [key, amount] of Object.entries(value.quota || {})) quotaForm[key] = Number(amount)
}, { immediate: true, deep: true })

onMounted(() => {
  if (isAdmin.value) loadReport()
})
watch(isAdmin, admin => { if (admin && !report.value) loadReport() })

async function loadReport() {
  reportLoading.value = true
  reportError.value = ''
  try {
    report.value = props.state.experiment || await getExperiment()
  } catch (error) {
    reportError.value = errorMessage(error)
  } finally {
    reportLoading.value = false
  }
}
function changeDate(value: string) {
  if (value !== props.state.date) props.select({ date: value })
}
function changeMeal(value: string) {
  if (value !== props.state.meal) props.select({ meal: value as Context['meal'] })
}
function changeTab(id: string) { active.value = id }
function pct(value: number): string {
  return `${(value * 100).toFixed(2)}%`
}
function modelConfig(model: { name: string; config?: Record<string, unknown> | string }): string {
  if (!model.config) return ''
  if (typeof model.config === 'string') return model.config
  const config = model.config as Record<string, unknown>
  const bits: string[] = []
  if (config.dimensions) bits.push(`${config.dimensions} 维`)
  if (config.epochs) bits.push(`${config.epochs} 轮`)
  if (config.iterations) bits.push(`${config.iterations} 轮`)
  if (config.max_neighbors) bits.push(`邻近 ${config.max_neighbors}`)
  if (config.architecture) bits.push(String(config.architecture))
  if (config.optimizer) bits.push(String(config.optimizer))
  if (config.loss) bits.push(String(config.loss))
  return bits.join(' · ')
}
function statusTone(status: string): string {
  return status === 'approved' ? 'green' : status === 'draft' ? 'amber' : 'muted'
}
function riskTone(risk: string): string {
  return risk === 'high' ? 'coral' : 'amber'
}
function noteTone(status: string): string {
  return status === 'open' ? 'amber' : 'green'
}
function openResident(person: Resident) {
  residentSheet.value = person
}
async function saveAssessment(payload: Record<string, unknown>) {
  const result = await props.write('/profile', payload, '档案已保存')
  if (result) residentSheet.value = null
}
async function createRule() {
  if (!ruleForm.rationale.trim()) return props.notify('请填写临床理由')
  const result = await props.write('/rules', { ...ruleForm }, '规则已保存为草稿')
  if (result) ruleForm.rationale = ''
}
async function decideRule(rule: RuleData, status: 'approved' | 'disabled') {
  await props.write(`/rules/${rule.id}`, { status }, status === 'approved' ? '规则已审核上线' : '规则已停用')
}
async function saveModel() {
  const result = await props.write('/settings', { model: { ...modelForm } }, '模型治理配置已保存')
  if (result) props.notify('新配置只影响之后加载的推荐排序')
}
async function saveQuota() {
  const result = await props.write('/settings', {
    quota: { ...quotaForm }, menu: { ...menuForm },
  }, '配额与菜单参数已保存')
  if (result) props.notify('配额调整会立即影响下一次选餐校验')
}
async function createNote() {
  if (!noteText.value.trim()) return props.notify('请填写营养缺口说明')
  const result = await props.write('/notes', {
    date: props.state.date, meal: props.state.meal, text: noteText.value,
  }, '已生成配餐备注')
  if (result) noteText.value = ''
}
async function completeNote(note: NoteData) {
  await props.write(`/notes/${note.id}/done`, {}, '备注已完成')
}
function openVideo(id: string) { emit('open-video', id) }
async function pushVideo() {
  if (!videoPushId.value) return props.notify('请选择视频')
  const result = await props.write('/video/push', {
    video: videoPushId.value, trigger: 'care_push', note: videoPushNote.value,
  }, '已推送到长者端')
  if (result) videoPushOpen.value = false
}
function dishName(id: number): string {
  return props.state.catalog.find(dish => dish.id === id)?.name || `菜品 ${id}`
}
function formatDate(value: string): string { return value?.slice(0, 10) || '' }
function refresh() { props.select({}) }
</script>

<template>
  <div class="governance-view">
    <header class="workhead">
      <div>
        <span class="section-kicker">{{ isAdmin ? '管理端 · 模型与规则治理' : '营养师端 · 临床规则与菜单治理' }}</span>
        <h1><Settings2 v-if="isAdmin" :size="27" /><Leaf v-else :size="27" />{{ isAdmin ? '运营与治理' : '营养师工作台' }}</h1>
        <p>{{ state.institution.name }} · {{ shortDate(state.date) }} {{ state.meal === 'lunch' ? '午餐' : state.meal === 'breakfast' ? '早餐' : '晚餐' }} · 演示数据，非临床产品</p>
      </div>
      <div class="workhead-actions">
        <div class="segmented">
          <button v-for="day in dateChoices" :key="day.value" :aria-pressed="state.date === day.value"
            :disabled="busy" @click="changeDate(day.value)">{{ day.label }}</button>
          <button v-for="meal in state.meals" :key="meal.key" :aria-pressed="state.meal === meal.key"
            :disabled="busy" @click="changeMeal(meal.key)">{{ meal.label }}</button>
        </div>
        <button class="btn tiny ghost" :disabled="busy" @click="refresh"><RefreshCw :size="15" />刷新</button>
      </div>
    </header>

    <div class="governance-shell">
      <nav class="governance-nav" aria-label="治理栏目">
        <button v-for="tab in tabs" :key="tab.id" :aria-current="active === tab.id ? 'page' : undefined"
          @click="changeTab(tab.id)">
          <component :is="tab.icon" :size="17" />{{ tab.label }}
          <small v-if="tab.id === 'rules' && draftRules.length">{{ draftRules.length }}</small>
          <small v-else-if="tab.id === 'menu' && openNotes.length">{{ openNotes.length }}</small>
        </button>
      </nav>

      <div class="governance-content">
        <template v-if="active === 'dashboard'">
          <div class="kpi-grid">
            <div class="kpi tone-green"><span>硬约束违反</span><b>{{ kpis?.safety_violations ?? 0 }}</b><small>必须为零</small></div>
            <div class="kpi tone-amber"><span>剩菜率</span><b>{{ kpis?.leftover_rate ?? 0 }}%</b><small>近 7 天反馈</small></div>
            <div class="kpi tone-blue"><span>护理代选率</span><b>{{ kpis?.proxy_rate ?? 0 }}%</b><small>{{ kpis?.orders ?? 0 }} 笔餐单</small></div>
            <div class="kpi tone-coral"><span>特殊餐差错</span><b>{{ kpis?.special_errors ?? 0 }}</b><small>双标签核对失败</small></div>
            <div class="kpi"><span>加菜响应率</span><b>{{ kpis?.request_response_rate ?? 0 }}%</b><small>平均 {{ kpis?.request_sla_hours ?? 0 }} 小时</small></div>
            <div class="kpi"><span>推荐覆盖</span><b>{{ kpis?.model.eligible ?? 0 }}/{{ kpis?.model.autonomous ?? 0 }}</b><small>启用协同过滤人数</small></div>
          </div>

          <div class="grid-2">
            <TrendChart :series="kpis?.series || []" metric="orders" label="近 7 天餐单量" />
            <TrendChart :series="kpis?.series || []" metric="leftover_rate" label="近 7 天剩菜率" suffix="%" tone="amber" />
          </div>

          <div class="grid-2">
            <section class="panel">
              <div class="panel-head"><div><span class="section-kicker">护理单元</span><h3 class="panel-title">选餐覆盖</h3></div><UsersRound :size="18" /></div>
              <div class="table-wrap"><table class="table"><thead><tr><th>单元</th><th class="num">在住</th><th class="num">已选</th><th class="num">未选</th></tr></thead>
                <tbody><tr v-for="unit in kpis?.units || []" :key="unit.unit"><td>{{ unit.unit }}</td><td class="num">{{ unit.residents }}</td><td class="num">{{ unit.selected }}</td><td class="num">{{ unit.unselected }}</td></tr></tbody></table></div>
            </section>
            <section class="panel">
              <div class="panel-head"><div><span class="section-kicker">安全指标</span><h3 class="panel-title">系统级红线</h3></div><ShieldCheck :size="18" /></div>
              <div class="metric-line"><span>过敏原进入推荐</span><b class="green">{{ kpis?.safety_violations ?? 0 }}</b></div>
              <div class="metric-line"><span>特殊餐核对失败</span><b>{{ kpis?.special_errors ?? 0 }}</b></div>
              <div class="metric-line"><span>菜单覆盖不足</span><b>{{ kpis?.coverage.uncovered ?? 0 }}</b></div>
              <div class="metric-line"><span>待处理加菜</span><b>{{ kpis?.requests_pending ?? 0 }}</b></div>
              <p class="hint">任何过敏原或吞咽禁忌菜品进入推荐，系统应视为级故障并触发规则引擎审计。</p>
            </section>
          </div>

          <section class="panel">
            <div class="panel-head"><div><span class="section-kicker">近 7 天</span><h3 class="panel-title">关键业务指标</h3></div><TrendingUp :size="18" /></div>
            <div class="table-wrap"><table class="table"><thead><tr><th>日期</th><th class="num">餐单</th><th class="num">送达</th><th class="num">反馈</th><th class="num">剩菜率</th><th class="num">加菜请求</th></tr></thead>
              <tbody><tr v-for="point in kpis?.series || []" :key="point.date"><td>{{ point.date }}</td><td class="num">{{ point.orders }}</td><td class="num">{{ point.delivered }}</td><td class="num">{{ point.feedback }}</td><td class="num">{{ point.leftover_rate }}%</td><td class="num">{{ point.requests }}</td></tr></tbody></table></div>
          </section>
        </template>

        <template v-else-if="active === 'model'">
          <div class="grid-2">
            <section class="panel">
              <div class="panel-head"><div><span class="section-kicker">模型治理</span><h2 class="panel-title">协同过滤作用域</h2>
                <p class="panel-sub">模型只对完全自主、偏好证据≥{{ modelForm.min_events }} 次、且护理未代选的长者启用，且只能在安全候选集内排序。</p></div><Scale :size="20" /></div>
              <div class="model-status">
                <div><span>启用状态</span><b>{{ modelScope?.enabled ? '已启用' : '已停用' }}</b></div>
                <div><span>当前排序器</span><b>{{ modelScope?.ranker }}</b></div>
                <div><span>可启用人数</span><b>{{ modelScope?.eligible }} / {{ modelScope?.autonomous }}</b></div>
                <div><span>冷启动人数</span><b>{{ modelScope?.cold }}</b></div>
              </div>
              <div class="form-grid" style="margin-top:12px">
                <label class="field"><span class="label">排序器</span>
                  <select v-model="modelForm.ranker" class="select">
                    <option value="hybrid">ItemCF + UserCF 混合</option><option value="itemcf">ItemCF</option>
                    <option value="usercf">UserCF</option><option value="popular">院内人气</option>
                  </select>
                </label>
                <label class="field"><span class="label">最少有效偏好</span><input v-model.number="modelForm.min_events" class="input" type="number" min="1" max="20" /></label>
                <label class="field checkbox-field"><span class="label">启用协同过滤</span>
                  <span class="switch-line"><input v-model="modelForm.enabled" type="checkbox" /> 关闭后回退为规则与偏好排序</span>
                </label>
              </div>
              <button class="btn primary" :disabled="busy" @click="saveModel"><Save :size="16" />保存模型配置</button>
            </section>
            <section class="panel">
              <div class="panel-head"><div><span class="section-kicker">推荐透明度</span><h3 class="panel-title">{{ state.resident.nickname }} 的当前排序</h3></div><Sparkles :size="18" /></div>
              <ol class="rank-list">
                <li v-for="(dish, index) in eligibleRanking" :key="dish.id">
                  <span class="rank-no">{{ index + 1 }}</span>
                  <div><b>{{ dish.name }}</b><p class="small muted">{{ dish.reason }}</p>
                    <div class="factor-row"><span v-for="(value, key) in dish.contributions" :key="key" class="chip muted">{{ key }} {{ Number(value).toFixed(1) }}</span></div>
                  </div>
                  <b>{{ dish.score }}</b>
                </li>
              </ol>
              <p class="hint">安全违规 {{ state.model?.safety_violations ?? 0 }} 次；候选 {{ state.model?.candidates ?? 0 }} 道；排序层看不到被硬约束排除的菜。</p>
            </section>
          </div>
        </template>

        <template v-else-if="active === 'experiment'">
          <section class="panel">
            <div class="panel-head"><div><span class="section-kicker">Food.com 离线评测 · 仅用于模型比较</span><h2 class="panel-title">ALS / BPR / NCF 同数据同候选</h2>
              <p class="panel-sub">公开菜谱偏好不代表养老机构接受度；仅用于预训练与冷启动基线，不作为效果宣称。</p></div>
              <div class="row"><span v-if="report" class="chip green">{{ report.dataset }} · seed {{ report.seed }}</span>
                <button class="btn ghost" :disabled="reportLoading" @click="loadReport"><RefreshCw :size="15" />刷新报告</button></div>
            </div>
            <div v-if="reportLoading" class="empty"><LoaderCircle class="spin" :size="24" /><strong>正在读取实验报告</strong></div>
            <div v-else-if="reportError" class="empty"><strong>实验报告不可用</strong><span>{{ reportError }}</span></div>
            <template v-else-if="report">
              <div class="experiment-meta">
                <span>{{ report.total_interactions.toLocaleString() }} 条交互</span>
                <span>{{ report.total_users.toLocaleString() }} 用户</span>
                <span>{{ report.total_items.toLocaleString() }} 菜谱</span>
                <span>训练截止 {{ report.cutoff }}</span>
                <span>K={{ report.k }}</span>
                <span>生成 {{ report.generated_at?.slice(0, 16).replace('T', ' ') }}</span>
              </div>
              <div class="table-wrap" style="margin-top:10px"><table class="table"><thead><tr><th>模型</th><th>划分</th><th class="num">Recall@10</th><th class="num">NDCG@10</th><th class="num">Precision@10</th><th class="num">Coverage</th><th class="num">训练耗时</th></tr></thead>
                <tbody><tr v-for="model in experimentModels" :key="model.name + model.split">
                  <td><b>{{ model.name }}</b><small v-if="modelConfig(model)" class="muted">{{ modelConfig(model) }}</small></td>
                  <td>{{ model.split }}</td><td class="num">{{ pct(model.recall) }}</td><td class="num">{{ pct(model.ndcg) }}</td><td class="num">{{ pct(model.precision) }}</td><td class="num">{{ pct(model.coverage) }}</td><td class="num">{{ model.train_seconds ?? model.seconds }}s</td>
                </tr></tbody></table></div>
              <p class="hint" style="margin-top:10px">已知菜品实验中 Popular 的 Recall 最高；NCF 是表现最好的学习型模型，但仍未超过 Popular。新菜冷启动只有 513 个目标、命中 2 个，样本不足以判断优劣。</p>
              <div v-if="report.safety" class="safety-audit">
                <div class="panel-head"><div><span class="section-kicker">安全评测</span><h3 class="panel-title">{{ report.safety.title }}</h3></div><ShieldCheck :size="18" /></div>
                <p class="small muted">{{ report.safety.description }}</p>
                <div class="metric-line"><span>硬约束违反</span><b class="green">{{ report.safety.violations }}</b></div>
                <div v-for="check in report.safety.checks" :key="check.name" class="metric-line"><span>{{ check.name }}</span><b>{{ check.value }} <span class="chip" :class="check.status === 'pass' ? 'green' : 'coral'">{{ check.status }}</span></b></div>
              </div>
            </template>
            <div v-else class="empty"><strong>尚未生成实验报告</strong><span>运行 `python -m backend.experiment --data &lt;path-to-foodcom-data&gt;` 后刷新。</span></div>
          </section>
        </template>

        <template v-else-if="active === 'settings'">
          <div class="grid-2">
            <section class="panel">
              <div class="panel-head"><div><span class="section-kicker">营养师预设</span><h3 class="panel-title">治疗饮食弹性配额</h3></div><Scale :size="18" /></div>
              <div class="quota-form">
                <label v-for="(value, diet) in quotaForm" :key="diet" class="quota-line">
                  <span>{{ dietNames[diet] || diet }}</span>
                  <input v-model.number="quotaForm[diet]" class="input" type="number" min="0" max="7" />
                  <small>次 / 周</small>
                </label>
              </div>
              <div class="form-grid" style="margin-top:12px">
                <label class="field"><span class="label">排餐天数</span><input v-model.number="menuForm.days" class="input" type="number" min="1" max="7" /></label>
                <label class="field"><span class="label">每餐目标菜品数</span><input v-model.number="menuForm.target_per_meal" class="input" type="number" min="5" max="20" /></label>
              </div>
              <button class="btn primary" :disabled="busy" @click="saveQuota"><Save :size="16" />保存配额与菜单参数</button>
            </section>
            <section class="panel">
              <div class="panel-head"><div><span class="section-kicker">审核记录</span><h3 class="panel-title">最近审计</h3></div><History :size="18" /></div>
              <div v-if="!audit.length" class="empty small">暂无审计记录</div>
              <div v-for="entry in audit.slice(0, 10)" :key="entry.id" class="audit-line">
                <b>{{ entry.action }}</b><span>{{ entry.actor }}</span>
                <small>{{ entry.created_at?.slice(5, 16).replace('T', ' ') }}</small>
              </div>
            </section>
          </div>
        </template>

        <template v-else-if="active === 'audit'">
          <section class="panel">
            <div class="panel-head"><div><span class="section-kicker">可追溯</span><h2 class="panel-title">全量审核日志</h2><p class="panel-sub">菜单放行、代选、配额、核对失败、模型切换都会留下记录。</p></div><History :size="20" /></div>
            <div class="table-wrap"><table class="table"><thead><tr><th>时间</th><th>操作</th><th>操作人</th><th>详情</th></tr></thead>
              <tbody><tr v-for="entry in audit" :key="entry.id"><td class="mono">{{ entry.created_at?.slice(0, 19).replace('T', ' ') }}</td><td>{{ entry.action }}</td><td>{{ entry.actor }}</td><td><code class="detail-code">{{ JSON.stringify(entry.detail) }}</code></td></tr></tbody></table></div>
          </section>
        </template>

        <template v-else-if="active === 'nutrition'">
          <div class="kpi-grid">
            <div class="kpi"><span>菜单总能量</span><b>{{ menuNutrition.kcal }}</b><small>kcal / 全菜单</small></div>
            <div class="kpi tone-green"><span>总蛋白</span><b>{{ menuNutrition.protein }}g</b><small>菜品合计</small></div>
            <div class="kpi tone-amber"><span>总钠</span><b>{{ menuNutrition.sodium }}mg</b><small>需结合份量</small></div>
            <div class="kpi tone-blue"><span>高风险长者</span><b>{{ highRisk.length }}</b><small>虚弱/体重下降/管饲</small></div>
          </div>
          <div class="grid-2">
            <section class="panel">
              <div class="panel-head"><div><span class="section-kicker">菜单层面</span><h3 class="panel-title">营养来源检查</h3></div><FlaskConical :size="18" /></div>
              <div class="metric-line"><span>优质蛋白主菜</span><b>{{ menu.dishes.filter(d => d.protein >= 12).length }} 道</b></div>
              <div class="metric-line"><span>高纤维菜品</span><b>{{ menu.dishes.filter(d => d.fiber >= 2.5).length }} 道</b></div>
              <div class="metric-line"><span>维生素D/B12 来源</span><b>{{ menu.dishes.filter(d => Number(d.vit_d || 0) >= 2 || Number(d.vit_b12 || 0) >= 0.8).length }} 道</b></div>
              <div class="metric-line"><span>低钠菜品</span><b>{{ menu.dishes.filter(d => d.sodium < 200).length }} 道</b></div>
              <div class="metric-line"><span>菜单覆盖</span><b>{{ menu.coverage?.covered ?? 0 }} / {{ menu.coverage?.oral ?? 0 }}</b></div>
              <div v-for="warning in menu.warnings" :key="warning.code + warning.text" class="warning-line" :class="warning.level"><AlertTriangle :size="15" />{{ warning.text }}</div>
            </section>
            <section class="panel">
              <div class="panel-head"><div><span class="section-kicker">菜单缺口备注</span><h3 class="panel-title">给配餐端的建议</h3></div><ClipboardList :size="18" /></div>
              <div class="note-form">
                <textarea v-model="noteText" class="textarea" maxlength="400" placeholder="例如：王秀兰、孙明远维生素D/B12来源偏少，建议本周增加鱼类软食（鱼类过敏者用蛋黄与日晒）。"></textarea>
                <button class="btn primary" :disabled="busy" @click="createNote"><Sparkles :size="15" />生成营养备注</button>
              </div>
              <div v-if="!notes.length" class="empty small">暂无备注</div>
              <div v-for="note in notes" :key="note.id" class="note-row">
                <div><b>{{ note.status === 'open' ? '待处理' : '已完成' }}</b><span class="chip" :class="noteTone(note.status)">{{ note.meal }}</span>
                  <p>{{ note.text }}</p><span class="tiny-text">{{ note.created_by }} · {{ formatDate(note.created_at) }}</span></div>
                <button v-if="note.status === 'open'" class="btn tiny soft" :disabled="busy" @click="completeNote(note)"><Check :size="14" />完成</button>
              </div>
            </section>
          </div>
        </template>

        <template v-else-if="active === 'menu'">
          <section class="panel">
            <div class="panel-head"><div><span class="section-kicker">发布前适配</span><h2 class="panel-title">{{ shortDate(state.date) }} · 菜单适配标注</h2>
              <p class="panel-sub">配餐端负责发布与制作；营养师在此复核覆盖、质地负担和治疗餐安排。</p></div>
              <span class="chip" :class="menu.warnings.some(w => w.level === 'high') ? 'coral' : 'green'">
                {{ menu.warnings.filter(w => w.level === 'high').length }} 项高风险
              </span>
            </div>
            <div class="menu-check-grid">
              <div v-for="dish in menu.dishes" :key="dish.id" class="menu-check">
                <img :src="dish.image" :alt="dish.name" loading="lazy" />
                <div><b>{{ dish.name }}</b><span class="small muted">{{ dish.category }} · 可食 {{ dish.suitability?.eaters || 0 }} · 排除 {{ dish.suitability?.excluded || 0 }}</span>
                  <span v-for="reason in dish.suitability?.top_reasons || []" :key="reason.detail" class="tiny-text">· {{ reason.detail }}（{{ reason.count }}）</span>
                </div>
              </div>
            </div>
            <div v-for="warning in menu.warnings" :key="warning.code + warning.text" class="warning-line" :class="warning.level">
              <AlertTriangle :size="15" />{{ warning.text }}
            </div>
          </section>
        </template>

        <template v-else-if="active === 'rules'">
          <div class="grid-2">
            <section class="panel">
              <div class="panel-head"><div><span class="section-kicker">临床替代</span><h2 class="panel-title">营养相近替代规则</h2>
                <p class="panel-sub">替代逻辑需营养师审核后上线；协同过滤不能绕过规则引擎。</p></div><BookOpen :size="20" /></div>
              <div v-if="!rules.length" class="empty small">暂无规则</div>
              <div v-for="rule in rules" :key="rule.id" class="rule-row">
                <div><b>{{ dishName(rule.from) }} → {{ dishName(rule.to) }}</b><span class="chip" :class="statusTone(rule.status)">{{ rule.status === 'approved' ? '已上线' : rule.status === 'draft' ? '待审核' : '已停用' }}</span>
                  <p>{{ rule.rationale }}</p><span class="tiny-text">{{ rule.created_by }} · {{ rule.approved_by || '未审核' }}</span>
                </div>
                <div class="row">
                  <button v-if="rule.status !== 'approved'" class="btn tiny primary" :disabled="busy" @click="decideRule(rule, 'approved')">审核上线</button>
                  <button v-if="rule.status === 'approved'" class="btn tiny ghost" :disabled="busy" @click="decideRule(rule, 'disabled')">停用</button>
                </div>
              </div>
            </section>
            <section class="panel">
              <div class="panel-head"><div><span class="section-kicker">新增规则</span><h3 class="panel-title">起草替代</h3></div><Sparkles :size="18" /></div>
              <div class="form-grid">
                <label class="field"><span class="label">类型</span><select v-model="ruleForm.kind" class="select"><option value="nutrition">营养相近</option><option value="texture">质地替代</option></select></label>
                <label class="field"><span class="label">营养素</span><input v-model="ruleForm.nutrient" class="input" placeholder="protein / folate…" /></label>
                <label class="field"><span class="label">原菜品</span><select v-model.number="ruleForm.from_dish" class="select"><option v-for="dish in state.catalog" :key="dish.id" :value="dish.id">{{ dish.name }}</option></select></label>
                <label class="field"><span class="label">替代菜品</span><select v-model.number="ruleForm.to_dish" class="select"><option v-for="dish in state.catalog" :key="dish.id" :value="dish.id">{{ dish.name }}</option></select></label>
                <label class="field full"><span class="label">临床理由</span><textarea v-model="ruleForm.rationale" class="textarea" maxlength="300" placeholder="例如：同为低脂高蛋白鱼类，均可做去刺软食；鱼类过敏或供应不足时替代。"></textarea></label>
              </div>
              <button class="btn primary" :disabled="busy" @click="createRule"><Save :size="16" />保存为草稿</button>
            </section>
          </div>
        </template>

        <template v-else-if="active === 'residents'">
          <section class="panel">
            <div class="panel-head"><div><span class="section-kicker">重点人群</span><h2 class="panel-title">高风险与特殊饮食长者</h2>
              <p class="panel-sub">点击查看八维评估、营养目标与安全候选；营养师可直接修订档案。</p></div><Stethoscope :size="20" /></div>
            <div class="table-wrap"><table class="table"><thead><tr><th>长者</th><th>能力 / 质地</th><th>治疗饮食 / 禁忌</th><th>风险</th><th>能量 / 蛋白目标</th><th></th></tr></thead>
              <tbody><tr v-for="person in residents" :key="person.id">
                <td><b>{{ person.nickname }}</b><small class="muted">{{ person.room }} · {{ person.care_unit }}</small></td>
                <td>{{ capabilityNames[person.capability] }}<small class="muted">{{ person.texture_label }}</small></td>
                <td>{{ (person.diet_labels || []).join('、') || '无' }}<small class="muted">{{ (person.taboos || []).join('、') || '无禁忌' }}</small></td>
                <td><span class="chip" :class="person.tube_feeding || Number(person.frailty || 0) >= 2 || person.weight_loss ? 'coral' : 'muted'">{{ person.tube_feeding ? '管饲' : Number(person.frailty || 0) >= 2 ? '虚弱' : person.weight_loss ? '体重下降' : '常规' }}</span></td>
                <td>{{ Math.round(27 * Number(person.weight || 60)) }} kcal / {{ (1.1 * Number(person.weight || 60)).toFixed(0) }}g</td>
                <td><button class="btn tiny" @click="openResident(person)">评估 / 档案</button></td>
              </tr></tbody></table></div>
          </section>
        </template>

        <template v-else-if="active === 'videos'">
          <section class="panel">
            <div class="panel-head"><div><span class="section-kicker">事件驱动教育</span><h2 class="panel-title">饮食小课堂</h2>
              <p class="panel-sub">90 秒内、语速慢一档、字幕 1.5 倍；基础层权威存量 + 院内实拍场景层。</p></div>
              <button class="btn soft" @click="videoPushOpen = true"><Video :size="16" />推送视频</button>
            </div>
            <div class="video-grid">
              <article v-for="video in videos" :key="video.id" class="video-card">
                <div class="video-card-art" :class="video.tone"><PlaySquare :size="28" /><span>{{ video.duration }}s</span></div>
                <div class="video-card-body"><span class="chip muted">{{ video.source_type === 'national' ? '权威存量' : '院内实拍' }}</span>
                  <h3>{{ video.title }}</h3><p>{{ video.summary }}</p>
                  <div class="row between"><span class="tiny-text">{{ video.presenter }}</span><button class="btn tiny soft" @click="openVideo(video.id)">播放</button></div>
                </div>
              </article>
            </div>
            <div v-if="myths.length" class="myth-panel">
              <h3>常见认知误区</h3>
              <div v-for="myth in myths" :key="myth.id" class="myth-row"><span><b>{{ myth.label }}</b><small>{{ myth.note }}</small></span>
                <button class="btn tiny" @click="videoPushId = myth.video; videoPushOpen = true">推送</button>
              </div>
            </div>
          </section>
        </template>
        <ContentStudio v-else-if="active === 'content'" :state="state" :ctx="ctx"
          :busy="busy" :write="write" :notify="notify" />
      </div>
    </div>

    <Sheet v-if="residentSheet" :title="`${residentSheet.name} · 八维档案`" :subtitle="`${residentSheet.room} · ${capabilityLabel(residentSheet.capability)} · ${residentSheet.texture_label}`"
      wide @close="residentSheet = null">
      <AssessmentForm :resident="residentSheet" :options="state.assessments" :allergens="state.allergens"
        :tags="state.tags" :busy="busy" @save="saveAssessment" />
    </Sheet>

    <Sheet v-if="videoPushOpen" title="推送饮食小课堂" subtitle="选择长者当前会话的档案；观看记录会写回档案"
      @close="videoPushOpen = false">
      <div class="stack">
        <label class="field"><span class="label">视频</span>
          <select v-model="videoPushId" class="select"><option value="">请选择</option>
            <option v-for="video in videos" :key="video.id" :value="video.id">{{ video.title }}（{{ video.duration }}秒）</option></select>
        </label>
        <label class="field"><span class="label">推送原因</span><input v-model="videoPushNote" class="input" maxlength="120" placeholder="例如：护理发现“只吃粥养胃”的认知误区" /></label>
        <p class="hint">当前长者：{{ state.resident.nickname }}（{{ state.resident.room }}）</p>
      </div>
      <template #footer><button class="btn ghost" @click="videoPushOpen = false">取消</button><button class="btn primary" :disabled="busy" @click="pushVideo">推送</button></template>
    </Sheet>
  </div>
</template>

<style scoped>
.governance-view { display: flex; flex-direction: column; gap: 16px; }
.workhead { display: flex; justify-content: space-between; gap: 16px; align-items: flex-end; flex-wrap: wrap; }
.workhead h1 { display: flex; align-items: center; gap: 9px; font-family: var(--font-display); font-size: 30px; margin-top: 2px; }
.workhead p { color: var(--muted); font-size: 13px; margin-top: 3px; }
.workhead-actions { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
.governance-shell { display: grid; grid-template-columns: 190px minmax(0, 1fr); gap: 15px; align-items: start; }
.governance-nav { background: var(--surface); border: 1px solid var(--line); border-radius: 15px; padding: 7px; display: flex; flex-direction: column; gap: 3px; position: sticky; top: 92px; }
.governance-nav button { border: 0; background: none; border-radius: 9px; padding: 10px; display: flex; align-items: center; gap: 8px; text-align: left; color: var(--muted); font-size: 12.5px; font-weight: 650; }
.governance-nav button:hover { background: var(--surface-2); color: var(--ink); }
.governance-nav button[aria-current="page"] { background: var(--green-soft); color: var(--green-deep); }
.governance-nav small { margin-left: auto; background: var(--coral-soft); color: #8c352c; border-radius: 99px; padding: 1px 6px; font-size: 10px; }
.governance-content { min-width: 0; display: flex; flex-direction: column; gap: 14px; }
.model-status { display: grid; grid-template-columns: repeat(2, 1fr); gap: 7px; }
.model-status div { background: var(--surface-2); border-radius: 9px; padding: 8px 10px; }
.model-status span { display: block; color: var(--muted); font-size: 10.5px; }
.model-status b { font-size: 15px; }
.factor-row { display: flex; flex-wrap: wrap; gap: 3px; margin-top: 4px; }
.rank-list li { display: flex; align-items: flex-start; gap: 8px; padding: 8px 0; border-bottom: 1px dashed var(--line); }
.rank-list li:last-child { border-bottom: 0; }
.rank-list li > div { flex: 1; }
.rank-no { width: 24px; height: 24px; display: grid; place-items: center; border-radius: 50%; background: var(--surface-2); font-size: 11px; color: var(--muted); }
.experiment-meta { display: flex; gap: 9px; flex-wrap: wrap; color: var(--muted); font-size: 11.5px; }
.experiment-meta span { background: var(--surface-2); padding: 3px 8px; border-radius: 99px; }
.safety-audit { margin-top: 12px; border-top: 1px solid var(--line); padding-top: 12px; }
.quota-form { display: flex; flex-direction: column; gap: 7px; }
.quota-line { display: grid; grid-template-columns: 1fr 80px 52px; gap: 7px; align-items: center; font-size: 12.5px; }
.quota-line small { color: var(--muted); }
.audit-line { display: flex; gap: 8px; align-items: center; border-top: 1px dashed var(--line); padding: 7px 0; font-size: 12px; flex-wrap: wrap; }
.audit-line:first-of-type { border-top: 0; }
.audit-line span { color: var(--muted); }
.audit-line small { margin-left: auto; color: var(--muted-2); }
.detail-code { display: block; max-width: 440px; overflow: auto; font-size: 10.5px; color: var(--muted); background: var(--surface-2); padding: 4px 6px; border-radius: 5px; }
.menu-check-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(250px, 1fr)); gap: 7px; }
.menu-check { display: flex; gap: 8px; border: 1px solid var(--line); border-radius: 10px; padding: 7px; }
.menu-check img { width: 58px; height: 58px; border-radius: 7px; object-fit: cover; }
.menu-check > div { display: flex; flex-direction: column; gap: 2px; font-size: 11.5px; }
.warning-line { display: flex; gap: 6px; align-items: flex-start; font-size: 12px; background: var(--amber-soft); color: #6b4a16; border-radius: 8px; padding: 7px 9px; margin-top: 7px; }
.warning-line.high { background: var(--coral-soft); color: #7d332b; }
.note-form { display: flex; flex-direction: column; gap: 7px; margin-bottom: 10px; }
.note-row { border-top: 1px dashed var(--line); padding: 8px 0; display: flex; justify-content: space-between; gap: 8px; align-items: flex-start; }
.note-row:first-of-type { border-top: 0; }
.note-row p { font-size: 12.5px; color: var(--ink-soft); margin: 4px 0; }
.note-row b { font-size: 12px; }
.rule-row { border-top: 1px dashed var(--line); padding: 9px 0; display: flex; justify-content: space-between; gap: 10px; align-items: flex-start; }
.rule-row:first-of-type { border-top: 0; }
.rule-row p { color: var(--muted); font-size: 12px; margin: 4px 0; }
.video-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); gap: 9px; }
.video-card { border: 1px solid var(--line); border-radius: 13px; overflow: hidden; display: flex; flex-direction: column; }
.video-card-art { padding: 13px; display: flex; justify-content: space-between; align-items: flex-end; background: linear-gradient(135deg, #dcebdc, #c9ddcc); color: var(--green-deep); }
.video-card-art.amber { background: linear-gradient(135deg, #f5e9d2, #ecd6ad); color: #7b4e0d; }
.video-card-art.blue { background: linear-gradient(135deg, #dce9f0, #c7dce7); color: #28536b; }
.video-card-art.coral { background: linear-gradient(135deg, #f3e0da, #eccfc4); color: #8c352c; }
.video-card-art span { font-size: 10.5px; background: rgba(255,255,255,.55); border-radius: 99px; padding: 2px 6px; }
.video-card-body { padding: 10px; display: flex; flex-direction: column; gap: 5px; }
.video-card-body h3 { font-size: 14px; }
.video-card-body p { color: var(--muted); font-size: 11.5px; flex: 1; }
.myth-panel { margin-top: 14px; border-top: 1px solid var(--line); padding-top: 11px; }
.myth-panel h3 { font-size: 14px; margin-bottom: 6px; }
.myth-row { display: flex; justify-content: space-between; align-items: center; gap: 10px; padding: 6px 0; border-top: 1px dashed var(--line); }
.myth-row:first-of-type { border-top: 0; }
.myth-row b { font-size: 12.5px; display: block; }
.myth-row small { color: var(--muted); font-size: 10.5px; }
.switch-line { display: flex; align-items: center; gap: 7px; font-size: 12px; min-height: 40px; }
@media (max-width: 1100px) {
  .governance-shell { grid-template-columns: 1fr; }
  .governance-nav { position: static; flex-direction: row; overflow-x: auto; }
  .governance-nav button { white-space: nowrap; }
  .governance-nav small { margin-left: 2px; }
}
@media (max-width: 760px) {
  .workhead h1 { font-size: 24px; }
  .model-status { grid-template-columns: 1fr; }
}
</style>
