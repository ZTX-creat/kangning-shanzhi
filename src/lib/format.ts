import type { Dish, Meal, Order, OrderItem, Resident, Role, State } from '../types'

export const roleNames: Record<Role, string> = {
  elder: '长者端', family: '家属端', care: '护理端', kitchen: '配餐端',
  dietitian: '营养师端', admin: '管理端',
}
export const roleTags: Record<Role, string> = {
  elder: '能力分层 · 语音优先', family: '偏好表达 · 协同照护', care: '档案 · 代选 · 协同',
  kitchen: '安全 · 份数 · 双标签', dietitian: '营养 · 规则 · 菜单', admin: '治理 · 模型 · 报表',
}
export const roleIcons: Record<Role, string> = {
  elder: 'user', family: 'users', care: 'heart-handshake', kitchen: 'chef-hat',
  dietitian: 'leaf', admin: 'settings',
}
export const mealNames: Record<Meal, string> = { breakfast: '早餐', lunch: '午餐', dinner: '晚餐' }
export const mealIcons: Record<Meal, string> = { breakfast: 'sunrise', lunch: 'sun', dinner: 'sunset' }
export const capabilityNames: Record<string, string> = {
  autonomous: '完全自主', assisted: '半自主', proxy: '护理代选',
}
export const sourceNames: Record<string, string> = {
  elder: '本人自选', family: '家属转述', care_escort: '护理陪同',
  care_proxy: '护理代选', care_confirm: '护理确认',
}
export const statusNames: Record<string, string> = {
  pending: '待护理确认', confirmed: '待备餐', cooking: '制作中', ready: '待配送',
  delivered: '已送达', cancelled: '已取消', checked: '已核对',
}
export const requestStatusNames: Record<string, string> = {
  pending: '待处理', accepted: '已安排', substituted: '已给替代', rejected: '未安排',
}
export const dietNames: Record<string, string> = {
  diabetes: '糖尿病餐', low_purine: '低嘌呤餐', low_salt: '低盐餐', renal: '肾病餐',
  low_fat: '低脂餐', enteral: '肠内营养',
}
export const textureNames: Record<string, string> = {
  regular: '普食', soft: '软食', minced: '细碎餐', pureed: '糊化餐', liquid: '流食', nil: '管饲',
}
export const nutrientNames: Record<string, string> = {
  protein: '蛋白质', fiber: '膳食纤维', calcium: '钙', iron: '铁', vit_c: '维生素C',
  vit_d: '维生素D', vit_b12: '维生素B12', folate: '叶酸', potassium: '钾', zinc: '锌',
  vit_a: '维生素A', hydration: '饮水',
}
export const severityNames: Record<string, string> = {
  overdue: '已截止', urgent: '临近截止', open: '待选餐', high: '高风险',
}
export const auditNames: Record<string, string> = {
  '提交餐单': '提交餐单', '确认陪同选餐': '确认陪同选餐', '取消餐单': '取消餐单',
  '推进餐单': '推进餐单', '进食反馈': '进食反馈', '修改膳食档案': '修改膳食档案',
  '提交家属偏好': '提交家属偏好', '审核家属偏好': '审核家属偏好', '提交加菜请求': '提交加菜请求',
  '处理加菜请求': '处理加菜请求', '发起餐单调整': '发起餐单调整', '处理餐单调整': '处理餐单调整',
  '下特殊餐医嘱': '下特殊餐医嘱', '推进特殊餐': '推进特殊餐', '特殊餐核对': '特殊餐核对',
  '特殊餐核对失败': '特殊餐核对失败', '发布菜单': '发布菜单', '未选餐催办': '未选餐催办',
  '弹性配额授予': '弹性配额授予', '推送小课堂': '推送小课堂', '新增替代规则': '新增替代规则',
  '审核替代规则': '审核替代规则', '创建营养备注': '创建营养备注', '完成营养备注': '完成营养备注',
  '修改系统设置': '修改系统设置', '收藏菜品': '收藏菜品', '更新口味偏好': '更新口味偏好',
}

export function shortDate(value: string): string {
  if (!value) return ''
  const date = new Date(value.slice(0, 10) + 'T12:00:00')
  return `${date.getMonth() + 1}月${date.getDate()}日`
}

export function longDate(value: string): string {
  if (!value) return ''
  const date = new Date(value.slice(0, 10) + 'T12:00:00')
  return `${date.getMonth() + 1}月${date.getDate()}日 周${'日一二三四五六'[date.getDay()]}`
}

export function relativeDay(value: string, today: string): string {
  if (!value) return ''
  const a = new Date(value.slice(0, 10) + 'T12:00:00').getTime()
  const b = new Date(today.slice(0, 10) + 'T12:00:00').getTime()
  const diff = Math.round((a - b) / 86400000)
  if (diff === 0) return '今天'
  if (diff === 1) return '明天'
  if (diff === 2) return '后天'
  if (diff === -1) return '昨天'
  return longDate(value)
}

export function timeLeft(minutes: number): string {
  if (minutes <= 0) return '已截止'
  const hours = Math.floor(minutes / 60)
  const rest = minutes % 60
  if (hours >= 24) return `${Math.floor(hours / 24)}天${hours % 24}小时`
  if (hours > 0) return `${hours}小时${rest}分钟`
  return `${rest}分钟`
}

export function timeFromIso(iso: string, now: string): string {
  if (!iso) return ''
  const diff = Math.round((new Date(iso).getTime() - new Date(now).getTime()) / 60000)
  return timeLeft(diff)
}

export function clock(iso: string): string {
  if (!iso) return ''
  const date = new Date(iso)
  return `${String(date.getHours()).padStart(2, '0')}:${String(date.getMinutes()).padStart(2, '0')}`
}

export function initials(name: string): string {
  return name?.trim().slice(0, 1) || '长'
}

export function dishMap(state: Pick<State, 'catalog'>): Map<number, Dish> {
  return new Map(state.catalog.map(dish => [dish.id, dish]))
}

export function orderDishes(state: Pick<State, 'catalog'>, order: Order | null): Dish[] {
  if (!order) return []
  const map = dishMap(state)
  return order.items.map(item => map.get(item.dish)).filter((dish): dish is Dish => Boolean(dish))
}

export function selectedDishes(state: Pick<State, 'catalog'>, ids: number[]): Dish[] {
  const map = dishMap(state)
  return ids.map(id => map.get(id)).filter((dish): dish is Dish => Boolean(dish))
}

export function nutrition(dishes: Dish[]): {
  kcal: number
  protein: number
  fat: number
  carbs: number
  fiber: number
  sodium: number
  calcium: number
  vit_d: number
  vit_b12: number
  grams: number
} {
  const sum = (key: keyof Dish) => dishes.reduce((total, dish) => total + Number(dish[key] || 0), 0)
  return {
    kcal: Math.round(sum('kcal')),
    protein: Math.round(sum('protein') * 10) / 10,
    fat: Math.round(sum('fat') * 10) / 10,
    carbs: Math.round(sum('carbs') * 10) / 10,
    fiber: Math.round(sum('fiber') * 10) / 10,
    sodium: Math.round(sum('sodium')),
    calcium: Math.round(sum('calcium')),
    vit_d: Math.round(sum('vit_d') * 10) / 10,
    vit_b12: Math.round(sum('vit_b12') * 10) / 10,
    grams: Math.round(sum('grams')),
  }
}

export function itemText(item: OrderItem, state: Pick<State, 'catalog'>): string {
  const dish = dishMap(state).get(item.dish)
  return dish?.name || item.name || `菜品 ${item.dish}`
}

export function phaseTone(phase: string): string {
  return phase === 'open' ? 'green' : phase === 'locked' ? 'amber' : 'muted'
}

export function statusTone(status: string): string {
  if (['delivered', 'checked', 'accepted'].includes(status)) return 'green'
  if (['cooking', 'ready', 'substituted'].includes(status)) return 'blue'
  if (['pending', 'confirmed'].includes(status)) return 'amber'
  if (['cancelled', 'rejected'].includes(status)) return 'muted'
  return 'muted'
}

export function quotaLabel(diet: string | null): string {
  return diet ? dietNames[diet] || diet : '弹性配额'
}

export function residentSummary(resident: Resident): string {
  const bits = [resident.room, textureNames[resident.texture] || resident.texture]
  if (resident.capability) bits.push(capabilityNames[resident.capability] || resident.capability)
  return bits.filter(Boolean).join(' · ')
}

export function pct(value: number, total: number): string {
  return total ? `${Math.round((value / total) * 100)}%` : '0%'
}

export function lowerFirst(value: string): string {
  return value ? value[0].toLowerCase() + value.slice(1) : value
}
