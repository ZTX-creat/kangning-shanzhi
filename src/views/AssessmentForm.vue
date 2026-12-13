<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import { Save, ShieldCheck, TriangleAlert } from 'lucide-vue-next'
import type { AssessmentOptions, Resident } from '../types'

const props = defineProps<{
  resident: Resident
  options: AssessmentOptions
  allergens: string[]
  tags: string[]
  busy: boolean
}>()
const emit = defineEmits<{ save: [payload: Record<string, unknown>] }>()

const allergyText = ref('')
const medsText = ref('')
const form = reactive({
  capability: 'autonomous',
  texture: 'regular',
  chewing: 0,
  swallowing: 0,
  digestion: 0,
  frailty: 0,
  severity: 0,
  tube_feeding: false,
  outdoor_minutes: 20,
  bowel: '正常',
  appetite: '一般',
  weight: 60,
  height: 165,
  weight_loss: false,
  anemia: false,
  fever: false,
  fluid_low: false,
  notes: '',
  cognition: '正常',
  mobility: '可自主行走',
  preferences: [] as string[],
  diet_orders: [] as string[],
  taboos: [] as string[],
})

function hydrate() {
  const resident = props.resident
  allergyText.value = (resident.allergies || []).join('、')
  medsText.value = (resident.meds || []).join('、')
  Object.assign(form, {
    capability: resident.capability || 'autonomous',
    texture: resident.texture || 'regular',
    chewing: resident.chewing ?? 0,
    swallowing: resident.swallowing ?? 0,
    digestion: resident.digestion ?? 0,
    frailty: resident.frailty ?? 0,
    severity: resident.severity ?? 0,
    tube_feeding: Boolean(resident.tube_feeding),
    outdoor_minutes: resident.outdoor_minutes ?? 20,
    bowel: resident.bowel || '正常',
    appetite: resident.appetite || '一般',
    weight: resident.weight ?? 60,
    height: resident.height ?? 165,
    weight_loss: Boolean(resident.weight_loss),
    anemia: Boolean(resident.anemia),
    fever: Boolean(resident.fever),
    fluid_low: Boolean(resident.fluid_low),
    notes: resident.notes || '',
    cognition: resident.cognition || '正常',
    mobility: resident.mobility || '可自主行走',
    preferences: [...(resident.preferences || [])],
    diet_orders: [...(resident.diet_orders || [])],
    taboos: [...(resident.taboos || [])],
  })
}
watch(() => props.resident, hydrate, { immediate: true, deep: true })
watch(() => form.tube_feeding, tube => {
  if (tube) form.texture = 'nil'
  else if (form.texture === 'nil') form.texture = 'soft'
})

const suggested = computed(() => {
  if (form.tube_feeding || form.swallowing === 4) return 'nil'
  if (form.swallowing === 3 || form.chewing === 3) return 'pureed'
  if (form.chewing === 2) return 'minced'
  if (form.swallowing === 2 || form.chewing === 1) return 'soft'
  return 'regular'
})
const suggestionLabel = computed(() =>
  props.options.textures.find(item => item.value === suggested.value)?.label || '')
const mismatch = computed(() => {
  const order: Record<string, number> = { regular: 0, soft: 1, minced: 2, pureed: 3, liquid: 4, nil: 5 }
  if (form.tube_feeding) return form.texture !== 'nil'
  return (order[form.texture] ?? 0) < (order[suggested.value] ?? 0)
})

function toggle(list: string[], value: string) {
  const index = list.indexOf(value)
  if (index >= 0) list.splice(index, 1)
  else list.push(value)
}
function allergies(): string[] {
  return allergyText.value.split(/[、,，\s]+/).map(item => item.trim()).filter(Boolean)
}
function meds(): string[] {
  return medsText.value.split(/[、,，\s]+/).map(item => item.trim()).filter(Boolean)
}
function save() {
  emit('save', {
    capability: form.capability,
    texture: form.texture,
    chewing: form.chewing,
    swallowing: form.swallowing,
    digestion: form.digestion,
    frailty: form.frailty,
    severity: form.severity,
    tube_feeding: form.tube_feeding,
    outdoor_minutes: Number(form.outdoor_minutes),
    bowel: form.bowel,
    appetite: form.appetite,
    weight: Number(form.weight),
    height: Number(form.height),
    weight_loss: form.weight_loss,
    anemia: form.anemia,
    fever: form.fever,
    fluid_low: form.fluid_low,
    notes: form.notes,
    cognition: form.cognition,
    mobility: form.mobility,
    preferences: form.preferences,
    diet_orders: form.diet_orders,
    taboos: form.taboos,
    allergies: allergies(),
    meds: meds(),
  })
}
</script>

<template>
  <form class="assessment-form" @submit.prevent="save">
    <div class="assessment-banner">
      <div><ShieldCheck :size="18" /><b>八维评估</b><span>硬约束零容忍；质地等级由护理/营养师确认</span></div>
      <span class="chip" :class="mismatch ? 'coral' : 'green'">
        {{ mismatch ? '评估与质地不一致' : '评估与质地一致' }}
      </span>
    </div>

    <div class="form-grid">
      <label class="field"><span class="label">能力分层</span>
        <select v-model="form.capability" class="select">
          <option v-for="item in options.capabilities" :key="item.value" :value="item.value">{{ item.label }} · {{ item.desc }}</option>
        </select>
      </label>
      <label class="field"><span class="label">质地等级</span>
        <select v-model="form.texture" class="select" :disabled="form.tube_feeding">
          <option v-for="item in options.textures" :key="item.value" :value="item.value">{{ item.label }}（IDDSI {{ item.iddsi }}）</option>
          <option value="nil">管饲 · 不经口</option>
        </select>
        <span class="hint">建议：{{ suggestionLabel }}。当前与建议不一致时请写明理由。</span>
      </label>
      <label class="field"><span class="label">咀嚼功能</span>
        <select v-model.number="form.chewing" class="select">
          <option v-for="item in options.chewing" :key="item.value" :value="item.value">{{ item.label }} · {{ item.desc }}</option>
        </select>
      </label>
      <label class="field"><span class="label">吞咽功能</span>
        <select v-model.number="form.swallowing" class="select">
          <option v-for="item in options.swallowing" :key="item.value" :value="item.value">{{ item.label }} · {{ item.desc }}</option>
        </select>
      </label>
      <label class="field"><span class="label">消化功能</span>
        <select v-model.number="form.digestion" class="select">
          <option v-for="item in options.digestion" :key="item.value" :value="item.value">{{ item.label }}</option>
        </select>
      </label>
      <label class="field"><span class="label">虚弱程度</span>
        <select v-model.number="form.frailty" class="select">
          <option v-for="item in options.frailty" :key="item.value" :value="item.value">{{ item.label }}</option>
        </select>
      </label>
      <label class="field"><span class="label">病情严重度</span>
        <select v-model.number="form.severity" class="select">
          <option v-for="item in options.severity" :key="item.value" :value="item.value">{{ item.label }}</option>
        </select>
      </label>
      <label class="field checkbox-field"><span class="label">管饲 / 不能经口</span>
        <span class="switch-line"><input v-model="form.tube_feeding" type="checkbox" /> 需要肠内营养，不参与经口选餐</span>
      </label>
    </div>

    <div class="form-grid">
      <div class="field full"><span class="label">疾病膳食需求（治疗饮食）</span>
        <div class="choice-wrap">
          <button v-for="item in options.diets" :key="item.value" type="button" class="choice"
            :class="{ active: form.diet_orders.includes(item.value) }" @click="toggle(form.diet_orders, item.value)">
            {{ item.label }}
          </button>
        </div>
      </div>
      <div class="field full"><span class="label">民族 / 宗教 / 个人禁忌</span>
        <div class="choice-wrap">
          <button v-for="item in options.taboos" :key="item.value" type="button" class="choice"
            :class="{ active: form.taboos.includes(item.value) }" @click="toggle(form.taboos, item.value)">
            {{ item.label }}
          </button>
        </div>
      </div>
      <label class="field"><span class="label">过敏原（顿号/逗号分隔）</span>
        <input v-model="allergyText" class="input" placeholder="例如：虾蟹、牛奶" />
        <span class="hint">可输入：{{ allergens.join('、') }}</span>
      </label>
      <label class="field"><span class="label">用药（顿号/逗号分隔）</span>
        <input v-model="medsText" class="input" placeholder="例如：二甲双胍、奥美拉唑" />
        <span class="hint">用于营养缺口提示，不替代医生判断</span>
      </label>
      <label class="field"><span class="label">户外活动（分钟/天）</span>
        <input v-model.number="form.outdoor_minutes" class="input" type="number" min="0" max="1440" />
      </label>
      <label class="field"><span class="label">排便</span>
        <select v-model="form.bowel" class="select"><option>正常</option><option>便秘</option><option>腹泻</option></select>
      </label>
      <label class="field"><span class="label">食欲</span>
        <select v-model="form.appetite" class="select"><option>好</option><option>一般</option><option>差</option></select>
      </label>
      <label class="field"><span class="label">体重 / 身高</span>
        <div class="row"><input v-model.number="form.weight" class="input" type="number" min="25" max="200" aria-label="体重 kg" />
          <input v-model.number="form.height" class="input" type="number" min="100" max="220" aria-label="身高 cm" /></div>
      </label>
      <label class="field"><span class="label">认知状态</span>
        <input v-model="form.cognition" class="input" placeholder="正常 / 轻度认知障碍…" />
      </label>
      <label class="field"><span class="label">活动能力</span>
        <input v-model="form.mobility" class="input" placeholder="可自主行走 / 轮椅 / 卧床" />
      </label>
      <div class="field full"><span class="label">口味偏好</span>
        <div class="choice-wrap">
          <button v-for="tag in tags" :key="tag" type="button" class="choice small"
            :class="{ active: form.preferences.includes(tag) }" @click="toggle(form.preferences, tag)">{{ tag }}</button>
        </div>
      </div>
      <div class="field full"><span class="label">风险标记</span>
        <div class="choice-wrap">
          <button type="button" class="choice small" :class="{ active: form.weight_loss }" @click="form.weight_loss = !form.weight_loss">非自愿体重下降</button>
          <button type="button" class="choice small" :class="{ active: form.anemia }" @click="form.anemia = !form.anemia">贫血/铁不足</button>
          <button type="button" class="choice small" :class="{ active: form.fever }" @click="form.fever = !form.fever">发热</button>
          <button type="button" class="choice small" :class="{ active: form.fluid_low }" @click="form.fluid_low = !form.fluid_low">入量不足</button>
        </div>
      </div>
      <label class="field full"><span class="label">护理备注</span>
        <textarea v-model="form.notes" class="textarea" maxlength="300" placeholder="例如：轻度认知障碍，由护理陪同；家属已提交偏好。"></textarea>
      </label>
    </div>

    <div v-if="mismatch" class="assessment-warning">
      <TriangleAlert :size="17" />当前质地等级低于评估建议，请确认已由专业人员评估并记录理由。
    </div>
    <div class="assessment-actions">
      <button class="btn primary" type="submit" :disabled="busy"><Save :size="16" />保存八维评估</button>
    </div>
  </form>
</template>

<style scoped>
.assessment-form { display: flex; flex-direction: column; gap: 14px; }
.assessment-banner { display: flex; justify-content: space-between; align-items: center; gap: 10px; background: var(--green-soft); color: var(--green-deep); border-radius: 11px; padding: 10px 12px; flex-wrap: wrap; }
.assessment-banner > div { display: flex; align-items: center; gap: 8px; font-size: 12.5px; }
.assessment-banner span { color: var(--green-deep); opacity: .8; }
.choice-wrap { display: flex; gap: 5px; flex-wrap: wrap; }
.choice { border: 1px solid var(--line); background: var(--surface); border-radius: 999px; padding: 4px 9px; font-size: 12px; color: var(--muted); }
.choice.small { font-size: 11.5px; }
.choice:hover { border-color: var(--line-strong); }
.choice.active { background: var(--green-soft); border-color: transparent; color: var(--green-deep); font-weight: 650; }
.checkbox-field { justify-content: flex-start; }
.switch-line { display: flex; align-items: center; gap: 8px; font-size: 12.5px; color: var(--ink-soft); min-height: 40px; }
.switch-line input { width: 17px; height: 17px; accent-color: var(--green); }
.assessment-warning { display: flex; gap: 7px; align-items: center; background: var(--amber-soft); color: #7b4e0d; border-radius: 9px; padding: 9px 11px; font-size: 12px; }
.assessment-actions { display: flex; justify-content: flex-end; }
</style>
