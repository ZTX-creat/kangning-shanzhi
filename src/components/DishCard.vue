<script setup lang="ts">
import { computed, ref } from 'vue'
import {
  AlertTriangle, Check, ChefHat, Heart, Info, Plus, ShieldCheck, Sparkles, UtensilsCrossed,
} from 'lucide-vue-next'
import type { MenuDish } from '../types'

const props = withDefaults(defineProps<{
  dish: MenuDish
  mode?: 'personal' | 'audit' | 'kitchen'
  selected?: boolean
  favorite?: boolean
  busy?: boolean
  readonly?: boolean
  wantLabel?: string
  audience?: 'self' | 'family'
  showFavorite?: boolean
}>(), { mode: 'personal', selected: false, favorite: false, busy: false, readonly: false,
  audience: 'self', showFavorite: true })

const emit = defineEmits<{
  add: [id: number]
  remove: [id: number]
  favorite: [id: number]
  want: [dish: MenuDish]
  quota: [dish: MenuDish]
  detail: [dish: MenuDish]
}>()

const broken = ref(false)
const evaluation = computed(() => props.dish.my)
const status = computed(() => evaluation.value?.status)
const tone = computed(() => {
  if (status.value === 'allowed') return 'green'
  if (status.value === 'modified') return 'amber'
  if (status.value === 'quota') return 'purple'
  if (status.value === 'excluded') return 'coral'
  return 'muted'
})
const statusText = computed(() => {
  const family = props.audience === 'family'
  if (status.value === 'allowed') return family ? '适合长者' : '适合您'
  if (status.value === 'modified') {
    if (evaluation.value?.modification) return `需做${evaluation.value.texture_label}`
    return family ? '长者需调整口味/份量' : '需调整口味/份量'
  }
  if (status.value === 'quota') return '需护理确认配额'
  if (status.value === 'excluded') return family ? '不适合长者' : '不适合您'
  return '供餐审核'
})
const reason = computed(() => {
  if (evaluation.value) {
    const hard = evaluation.value.hard_reasons?.[0]?.detail
    const soft = evaluation.value.soft_reasons?.[0]?.detail
    return hard || soft || evaluation.value.warnings?.[0] || ''
  }
  return props.dish.suitability?.top_reasons?.[0]?.detail || ''
})
const eaterText = computed(() => {
  const suit = props.dish.suitability
  if (!suit) return ''
  return `${suit.eaters ?? (suit.allowed || 0) + (suit.modified || 0)} 人可食`
})
const textureText = computed(() => {
  const value = evaluation.value?.texture_label
  if (!value) return ''
  if (evaluation.value?.texture === props.dish.texture) return ''
  return value
})
const canAdd = computed(() => ['allowed', 'modified'].includes(status.value || ''))

function add() {
  if (canAdd.value) emit('add', props.dish.id)
}
</script>

<template>
  <article class="dish-card" :class="{ excluded: status === 'excluded', selected }">
    <button class="dish-media" :aria-label="`查看${dish.name}详情`" @click="emit('detail', dish)">
      <img v-if="!broken && dish.image" :src="dish.image" :alt="dish.name" loading="lazy"
        @error="broken = true" />
      <span v-else class="dish-fallback"><UtensilsCrossed :size="30" /></span>
      <span v-if="mode === 'personal' && status" class="dish-ribbon" :class="tone">
        <ShieldCheck v-if="status === 'allowed'" :size="13" />
        <Sparkles v-else-if="status === 'modified'" :size="13" />
        <AlertTriangle v-else-if="status === 'excluded'" :size="13" />
        <ShieldCheck v-else :size="13" />
        {{ statusText }}
      </span>
      <span v-else-if="mode !== 'personal'" class="dish-ribbon muted">
        <ChefHat v-if="mode === 'kitchen'" :size="13" />
        <ShieldCheck v-else :size="13" />
        {{ mode === 'kitchen' ? '后厨视角' : statusText }}
      </span>
    </button>
    <div class="dish-body">
      <div class="dish-title-row">
        <div>
          <h3>{{ dish.name }}</h3>
          <p class="dish-cat">{{ dish.category }} · {{ dish.texture_label || '' }}<span v-if="textureText"> · 改{{ textureText }}</span></p>
        </div>
        <button v-if="mode === 'personal' && showFavorite" class="icon-btn fav" :class="{ active: favorite }"
          :aria-label="favorite ? '取消收藏' + dish.name : '收藏' + dish.name" :disabled="busy"
          @click="emit('favorite', dish.id)">
          <Heart :size="18" :fill="favorite ? 'currentColor' : 'none'" />
        </button>
      </div>

      <div class="dish-tags">
        <span v-for="tag in dish.tags.slice(0, 3)" :key="tag" class="tag">{{ tag }}</span>
        <span v-if="dish.nutrition_tags?.includes('高蛋白')" class="tag protein">高蛋白</span>
      </div>

      <p v-if="mode === 'personal' && reason" class="dish-reason" :class="tone">{{ reason }}</p>
      <p v-else-if="mode !== 'personal' && eaterText" class="dish-reason">{{ eaterText }}<span v-if="dish.suitability?.excluded"> · {{ dish.suitability.excluded }} 人排除</span></p>

      <div class="dish-nutrition">
        <span><b>{{ Math.round(dish.kcal) }}</b> kcal</span>
        <span><b>{{ dish.protein }}</b>g 蛋白</span>
        <span><b>{{ Math.round(dish.sodium) }}</b>mg 钠</span>
      </div>

      <div class="dish-actions">
        <template v-if="mode === 'personal'">
          <template v-if="readonly">
            <button class="btn tiny coral" :disabled="busy" @click="emit('want', dish)">{{ wantLabel || '想吃这个' }}</button>
            <button class="btn tiny ghost" @click="emit('detail', dish)"><Info :size="14" />详情</button>
          </template>
          <template v-else>
            <button v-if="canAdd" class="btn tiny" :class="selected ? 'soft' : 'primary'"
              :disabled="busy" @click="selected ? emit('remove', dish.id) : add()">
              <Check v-if="selected" :size="15" /><Plus v-else :size="15" />
              {{ selected ? '已选' : '加入' }}
            </button>
            <button v-else-if="status === 'quota'" class="btn tiny amber" :disabled="busy"
              @click="emit('quota', dish)">申请配额</button>
            <button v-else class="btn tiny coral" :disabled="busy" @click="emit('want', dish)">想吃这个</button>
            <button class="btn tiny ghost" @click="emit('detail', dish)"><Info :size="14" />详情</button>
          </template>
        </template>
        <template v-else>
          <span v-if="mode === 'audit'" class="chip muted">可选 {{ dish.suitability?.allowed || 0 }}</span>
          <span v-if="mode === 'audit'" class="chip amber">改良 {{ dish.suitability?.modified || 0 }}</span>
          <span v-if="mode === 'kitchen'" class="chip green">出餐 {{ dish.suitability?.eaters || 0 }}</span>
          <button class="btn tiny ghost" @click="emit('detail', dish)"><Info :size="14" />明细</button>
        </template>
      </div>
    </div>
  </article>
</template>

<style scoped>
.dish-card {
  background: var(--surface); border: 1px solid var(--line); border-radius: 18px;
  overflow: hidden; display: flex; flex-direction: column; box-shadow: var(--shadow-sm);
  transition: transform .16s ease, box-shadow .16s ease, border-color .16s ease;
  min-width: 0;
}
.dish-card:hover { transform: translateY(-2px); box-shadow: var(--shadow); border-color: var(--line-strong); }
.dish-card.selected { border-color: var(--green); box-shadow: 0 0 0 2px rgba(47, 107, 79, .12), var(--shadow-sm); }
.dish-card.excluded { opacity: .82; }
.dish-media {
  position: relative; display: block; width: 100%; aspect-ratio: 16 / 10.5; padding: 0;
  border: 0; background: linear-gradient(135deg, #e9e1d2, #d7e2d6); overflow: hidden;
}
.dish-media img { width: 100%; height: 100%; object-fit: cover; transition: transform .4s ease; }
.dish-card:hover .dish-media img { transform: scale(1.035); }
.dish-fallback { position: absolute; inset: 0; display: grid; place-items: center; color: var(--muted); }
.dish-ribbon {
  position: absolute; left: 10px; top: 10px; display: inline-flex; align-items: center; gap: 4px;
  padding: 4px 8px; border-radius: 999px; font-size: 11.5px; font-weight: 700;
  background: rgba(255, 253, 248, .94); color: var(--ink); box-shadow: 0 2px 10px rgba(0,0,0,.1);
}
.dish-ribbon.green { color: var(--green-deep); }
.dish-ribbon.amber { color: #7b4e0d; }
.dish-ribbon.coral { color: #8c352c; }
.dish-ribbon.purple { color: #4e4176; }
.dish-ribbon.muted { color: var(--muted); }
.dish-body { padding: 12px 13px 13px; display: flex; flex-direction: column; gap: 7px; flex: 1; }
.dish-title-row { display: flex; justify-content: space-between; gap: 8px; align-items: flex-start; }
.dish-title-row h3 { font-size: 16.5px; font-weight: 750; letter-spacing: -.01em; line-height: 1.3; }
.dish-cat { color: var(--muted); font-size: 11.5px; margin-top: 2px; }
.fav { margin: -4px -6px 0 0; color: var(--muted); }
.fav.active { color: var(--coral); }
.dish-tags { display: flex; gap: 4px; flex-wrap: wrap; min-height: 20px; }
.tag.protein { background: var(--blue-soft); color: #28536b; }
.dish-reason {
  font-size: 12px; line-height: 1.45; color: var(--muted); background: var(--surface-2);
  border-radius: 8px; padding: 6px 8px; display: -webkit-box; -webkit-line-clamp: 2;
  -webkit-box-orient: vertical; overflow: hidden;
}
.dish-reason.green { color: var(--green-deep); background: var(--green-soft); }
.dish-reason.amber { color: #7b4e0d; background: var(--amber-soft); }
.dish-reason.coral { color: #8c352c; background: var(--coral-soft); }
.dish-reason.purple { color: #4e4176; background: var(--purple-soft); }
.dish-nutrition { display: flex; gap: 8px; flex-wrap: wrap; color: var(--muted); font-size: 11.5px; margin-top: auto; }
.dish-nutrition b { color: var(--ink); font-weight: 700; }
.dish-actions { display: flex; gap: 6px; align-items: center; flex-wrap: wrap; padding-top: 3px; }
</style>
