import type { Meal, RecipeDetail } from '../types'

export type Recipe = RecipeDetail & { meals: Meal[] }
export type Entry = {
  provider?: string; code?: string; updated?:string
  day: string; meal: Meal; kind: 'plan'|'record'|'order'|'institution'|'limit'
  ids: number[]; actor: number; revision: number; text: string; scene: string
  status?: string; portion?: string; removed?: boolean; total?: number; limit_type?: string
}
export type Link = { owner: number; helper: number; status: string; scopes: string[]; relation:string }
export type Dashboard = {
  providers: Record<string,string>
  reviews: {value:string;author:string;status:string;time:string}[]
  actor: number; person: number; people: Record<number,string>; today: string; now: string
  entries: Entry[]; links: Link[]; recipes: Recipe[]; allowed: number[]
  preferences: string[]; allergies: string[]; taboos: string[]; allergens: string[]; options: string[]; pending: string[]
}
export const categories = ['全部','主食','荤菜','素菜','蛋豆类','汤羹','粥品','收藏']
export function category(d: Pick<Recipe, 'name'|'category'>) {
  if (d.name.includes('粥')) return '粥品'
  if (['主食','汤羹'].includes(d.category)) return d.category
  if (/白灼菜心|蒜蓉西兰花/.test(d.name)) return '素菜'
  if (/炒蛋|炒鸡蛋|鸡蛋羹|红烧豆腐/.test(d.name)) return '蛋豆类'
  return '荤菜'
}
export function offset(day: string, n: number) {
  const d = new Date(day + 'T12:00:00Z')
  d.setUTCDate(d.getUTCDate()+n)
  return d.toISOString().slice(0,10)
}
export function label(day: string) {
  return new Date(day+'T12:00:00').toLocaleDateString('zh-CN',{month:'long',day:'numeric',weekday:'long'})
}
export const meals: Meal[] = ['breakfast','lunch','dinner']
export const scopes: Record<string,string> = {plan:'安排饮食',record:'代记饮食',order:'代订餐',cancel:'取消预订',limit:'补充过敏与禁忌'}
export function combination(data: Dashboard, meal: Meal, turn: number, favorites: number[]) {
  const groups = meal === 'breakfast'
    ? [['粥品','主食'],['蛋豆类'],['素菜']]
    : [['荤菜','蛋豆类'],['素菜'],['主食']]
  const score = (r: Recipe) => Number(favorites.includes(r.dish))*3 +
    r.tags.filter(t=>data.preferences.includes(t)).length + Number(r.meals.includes(meal))
  return groups.flatMap(group=>{
    const list = data.recipes.filter(r=>data.allowed.includes(r.dish) && group.includes(category(r)))
      .sort((a,b)=>score(b)-score(a) || group.indexOf(category(a))-group.indexOf(category(b)))
    return list.length ? [list[turn%list.length].dish] : []
  })
}
