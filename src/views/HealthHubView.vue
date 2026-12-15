<script setup lang="ts">
import { computed, ref } from 'vue'
import {
  Apple, BookOpen, Brain, ChevronRight, Clock3, Droplets, Drumstick, ExternalLink,
  FlaskConical, Heart, HeartHandshake, Leaf, LoaderCircle, PlaySquare, Salad, Search, ShieldCheck,
  Soup, Sparkles, Sun, Utensils, Volume2, Wheat, X,
} from 'lucide-vue-next'
import Sheet from '../components/Sheet.vue'
import CareCirclePanel from './CareCirclePanel.vue'
import { errorMessage, getArticle, getRecipe, searchContent } from '../lib/api'
import { mealNames, shortDate } from '../lib/format'
import type {
  ArticleDetail, ArticleSummary, ContentFavoriteItem, ContentHistoryItem, Context,
  PersonalPage, RecipeDetail, RecipeSummary, State, VideoSummary, WriteAction,
} from '../types'

const props = defineProps<{
  state: State
  ctx: Context
  busy: boolean
  write: WriteAction
  notify: (text: string) => void
  speak: (text: string) => void
}>()
const emit = defineEmits<{ 'open-video': [id: string]; navigate: [page: PersonalPage] }>()

type Tab = 'knowledge' | 'recipes' | 'saved' | 'care'
type SavedTab = 'favorites' | 'history' | 'assignments'
const savedTab = ref<SavedTab>('favorites')
const category = ref('all')
const recipeCategory = ref('all')
const query = ref('')
const searching = ref(false)
const searchResults = ref<{ articles: ArticleSummary[]; recipes: RecipeSummary[]; videos: VideoSummary[] } | null>(null)
const article = ref<ArticleDetail | null>(null)
const recipe = ref<RecipeDetail | null>(null)
const reading = ref(false)

const content = computed(() => props.state.content)
const favoriteKeys = computed(() => new Set(content.value.favorites.map(item => `${item.kind}:${item.content_id}`)))
const published = computed(() => content.value.knowledge)
const categories = computed(() => content.value.categories)
const assigned = computed(() => content.value.assignments.filter(item => item.status === 'assigned'))
const featured = computed(() => published.value.find(item => item.id === content.value.featured) || published.value[0])
const filteredArticles = computed(() => {
  const q = query.value.trim().toLowerCase()
  return published.value.filter(item => {
    if (category.value !== 'all' && item.category !== category.value) return false
    if (!q) return true
    return [item.title, item.summary, ...item.tags].some(value => value.toLowerCase().includes(q))
  })
})
const filteredRecipes = computed(() => {
  const q = query.value.trim().toLowerCase()
  return content.value.recipes.filter(item => {
    if (recipeCategory.value !== 'all' && item.category !== recipeCategory.value) return false
    if (!q) return true
    return [item.name, ...item.tags].some(value => value.toLowerCase().includes(q))
  })
})
const recipeCategories = computed(() => [...new Set(content.value.recipes.map(item => item.category))])
const savedItems = computed<(ContentFavoriteItem & { action?: string })[]>(() => savedTab.value === 'favorites'
  ? content.value.favorites
  : savedTab.value === 'history'
    ? content.value.history
    : content.value.assignments.map(item => ({
      kind: item.kind, content_id: item.content_id, title: item.title, summary: item.summary,
      image: item.image, art: item.art, tone: item.tone, created_at: item.created_at,
      action: item.status,
    })))
const tabs = [
  { id: 'knowledge', label: '健康知识', icon: BookOpen },
  { id: 'recipes', label: '养生菜谱', icon: Soup },
  { id: 'saved', label: '收藏与历史', icon: Heart },
  { id: 'care', label: '关怀留言', icon: HeartHandshake },
] as const

const initialTab = new URLSearchParams(location.search).get('tab')
const tab = ref<Tab>(tabs.find(item => item.id === initialTab)?.id ?? 'knowledge')
const artIcons: Record<string, unknown> = {
  bowl: Soup, protein: Drumstick, calcium: Apple, sun: Sun, fiber: Wheat,
  greens: Leaf, spoon: Utensils, swallow: ShieldCheck, rice: Wheat, salt: FlaskConical,
  gout: Droplets, kidney: Droplets, shield: ShieldCheck, appetite: Salad, mind: Brain,
  salad: Salad, walk: Sparkles, video: PlaySquare, book: BookOpen, utensils: Utensils,
}
function artIcon(value: string) { return artIcons[value] || BookOpen }
function articleTone(item: { tone?: string; category_tone?: string }) {
  return item.tone || item.category_tone || 'green'
}
function favorite(itemKind: string, id: string | number) {
  return favoriteKeys.value.has(`${itemKind}:${id}`)
}
function safetyText(status?: string) {
  if (status === 'allowed') return '适合您'
  if (status === 'modified') return '需要改良'
  if (status === 'quota') return '需护理确认配额'
  if (status === 'excluded') return '不适合您'
  return '待确认'
}
function safetyTone(status?: string) {
  if (status === 'allowed') return 'green'
  if (status === 'modified') return 'amber'
  if (status === 'quota') return 'purple'
  return 'coral'
}
function statusText(status: string) {
  return status === 'assigned' ? '待阅读' : status === 'read' ? '已阅读' : status === 'completed' ? '已完成' : status
}
function dateText(value: string) { return value ? shortDate(value) : '' }
function safeReasons(item?: { hard_reasons?: { detail: string }[]; soft_reasons?: { detail: string }[] }) {
  return item?.hard_reasons?.[0]?.detail || item?.soft_reasons?.[0]?.detail || ''
}

async function openArticle(id: number) {
  reading.value = true
  try {
    article.value = await getArticle(id, props.ctx)
    await props.write('/content/view', { kind: 'article', content_id: String(id), action: 'read' })
  } catch (error) {
    props.notify(errorMessage(error))
  } finally {
    reading.value = false
  }
}
async function openRecipe(id: number) {
  reading.value = true
  try {
    recipe.value = await getRecipe(id, props.ctx)
    await props.write('/content/view', { kind: 'dish', content_id: String(id) })
  } catch (error) {
    props.notify(errorMessage(error))
  } finally {
    reading.value = false
  }
}
async function openItem(item: { kind: string; content_id: string }) {
  if (item.kind === 'article') await openArticle(Number(item.content_id))
  else if (item.kind === 'dish') await openRecipe(Number(item.content_id))
  else if (item.kind === 'video') emit('open-video', item.content_id)
}
function openArticleVideo() {
  const id = article.value?.video?.id
  article.value = null
  if (id) emit('open-video', id)
}
async function toggleFavorite(kind: 'article' | 'dish' | 'video', id: string | number, active?: boolean) {
  const next = active === undefined ? !favorite(kind, id) : active
  await props.write('/content/favorite', {
    kind, content_id: String(id), active: next,
  }, next ? '已收藏' : '已取消收藏')
  if (article.value && kind === 'article' && String(article.value.id) === String(id)) {
    article.value = { ...article.value, favorite: next }
  }
}
async function runSearch() {
  const text = query.value.trim()
  if (!text) { searchResults.value = null; return }
  searching.value = true
  try {
    const result = await searchContent(text, props.ctx)
    searchResults.value = {
      articles: result.articles as ArticleSummary[],
      recipes: result.recipes as RecipeSummary[],
      videos: result.videos as VideoSummary[],
    }
  } catch (error) {
    props.notify(errorMessage(error))
  } finally {
    searching.value = false
  }
}
function clearSearch() {
  query.value = ''
  searchResults.value = null
}
function requestDish() {
  if (!recipe.value) return
  const reasons = safeReasons(recipe.value.safety)
  props.write('/request', {
    date: props.state.date, meal: props.state.meal,
    text: `在菜谱里看到${recipe.value.name}，想吃`,
    desired: recipe.value.name, category: recipe.value.category,
    reason: reasons || '菜谱库主动表达',
    alternatives: [], source: props.ctx.role === 'family' ? 'family' : 'elder',
  }, '已提交给配餐端').then(result => {
    if (result) recipe.value = null
  })
}
function speakArticle() {
  if (!article.value) return
  const text = article.value.blocks.map(block => block.type === 'list'
    ? (block.items || []).join('，')
    : block.text || '').join('。')
  props.speak(`${article.value.title}。${text}`)
}
function setTab(next: Tab) {
  tab.value = next
  clearSearch()
}
function openKnowledgeFromSearch(id: number) {
  tab.value = 'knowledge'
  openArticle(id)
}
</script>

<template>
  <div class="health-hub">
    <header class="health-hero">
      <div>
        <span class="section-kicker">健康 · 看得懂，也吃得到</span>
        <h1>康养知识</h1>
        <p>已审核的健康知识、能查做法的养生菜谱，以及和您档案匹配的“我能吃吗”。</p>
      </div>
      <div class="health-search">
        <Search :size="17" />
        <input v-model="query" aria-label="搜索健康知识和菜谱" placeholder="搜：补钙、软食、糖尿病、绿叶菜…"
          @keyup.enter="runSearch" @keyup.esc="clearSearch" />
        <button class="btn tiny soft" :disabled="searching" @click="runSearch">
          <LoaderCircle v-if="searching" class="spin" :size="14" /><Search v-else :size="14" />搜索
        </button>
        <button v-if="searchResults" class="btn tiny ghost" @click="clearSearch"><X :size="14" /></button>
      </div>
    </header>

    <div class="health-tabs segmented" role="tablist" aria-label="健康栏目">
      <button v-for="item in tabs" :key="item.id" :aria-selected="tab === item.id"
        :aria-pressed="tab === item.id" @click="setTab(item.id)">
        <component :is="item.icon" :size="16" />{{ item.label }}
        <span v-if="item.id === 'saved' && content.stats.favorites" class="tab-count">{{ content.stats.favorites }}</span>
        <span v-if="item.id === 'care' && state.care_messages_unread" class="tab-count">{{ state.care_messages_unread }}</span>
      </button>
    </div>

    <template v-if="searchResults">
      <section class="panel search-content">
        <div class="panel-head"><div><span class="section-kicker">跨内容搜索</span><h2 class="panel-title">“{{ query }}”的结果</h2></div><button class="btn ghost" @click="clearSearch">返回</button></div>
        <div v-if="!searchResults.articles.length && !searchResults.recipes.length && !searchResults.videos.length" class="empty">
          <strong>没有找到匹配内容</strong><span>试试更短的关键词，或按分类浏览。</span>
        </div>
        <div v-if="searchResults.articles.length" class="result-group">
          <h3>健康知识</h3>
          <button v-for="item in searchResults.articles" :key="item.id" class="result-row" @click="openKnowledgeFromSearch(item.id)">
            <span class="result-icon" :class="articleTone(item)"><component :is="artIcon(item.art)" :size="18" /></span>
            <span><b>{{ item.title }}</b><small>{{ item.summary }}</small></span><ChevronRight :size="16" />
          </button>
        </div>
        <div v-if="searchResults.recipes.length" class="result-group">
          <h3>养生菜谱</h3>
          <button v-for="item in searchResults.recipes" :key="item.dish" class="result-row" @click="openRecipe(item.dish)">
            <img :src="item.image" :alt="item.name" />
            <span><b>{{ item.name }}</b><small>{{ item.category }} · {{ item.kcal }} kcal · {{ item.prep_minutes }} 分钟</small></span>
            <span class="chip" :class="safetyTone(item.my?.status)">{{ safetyText(item.my?.status) }}</span>
          </button>
        </div>
        <div v-if="searchResults.videos.length" class="result-group">
          <h3>饮食小课堂</h3>
          <button v-for="item in searchResults.videos" :key="item.id" class="result-row" @click="emit('open-video', item.id)">
            <span class="result-icon amber"><PlaySquare :size="18" /></span>
            <span><b>{{ item.title }}</b><small>{{ item.summary }}</small></span><ChevronRight :size="16" />
          </button>
        </div>
      </section>
    </template>

    <template v-else-if="tab === 'knowledge'">
      <section v-if="assigned.length" class="panel assignment-banner">
        <div class="assignment-icon"><BookOpen :size="20" /></div>
        <div>
          <b>护理为您推送了 {{ assigned.length }} 条内容</b>
          <p>{{ assigned[0].title }} · {{ assigned[0].note || '按近期评估推荐' }}</p>
        </div>
        <button class="btn tiny soft" @click="openItem(assigned[0])">去阅读</button>
      </section>

      <section v-if="featured" class="panel featured-article" @click="openArticle(featured.id)">
        <div class="featured-art" :class="articleTone(featured)"><component :is="artIcon(featured.art)" :size="46" /></div>
        <div class="featured-copy">
          <div class="row"><span class="chip" :class="articleTone(featured)">{{ featured.category_label }}</span><span class="tiny-text">推荐阅读 · {{ featured.read_minutes }} 分钟</span></div>
          <h2>{{ featured.title }}</h2>
          <p>{{ featured.summary }}</p>
          <div class="row"><span class="tiny-text">审核：{{ featured.reviewer }}</span><button class="btn tiny soft" @click.stop="openArticle(featured.id)">阅读全文 <ChevronRight :size="14" /></button></div>
        </div>
      </section>

      <div class="category-strip">
        <button class="chip" :class="{ 'chip solid': category === 'all' }" @click="category = 'all'">全部 {{ published.length }}</button>
        <button v-for="item in categories" :key="item.id" class="chip" :class="{ 'chip solid': category === item.id }"
          @click="category = item.id">{{ item.label }} {{ item.count }}</button>
      </div>

      <div class="knowledge-grid">
        <article v-for="item in filteredArticles" :key="item.id" class="knowledge-card" :class="articleTone(item)">
          <button class="knowledge-card-main" @click="openArticle(item.id)">
            <div class="knowledge-art"><component :is="artIcon(item.art)" :size="28" /></div>
            <span class="chip" :class="articleTone(item)">{{ item.category_label }}</span>
            <h3>{{ item.title }}</h3>
            <p>{{ item.summary }}</p>
            <div class="knowledge-meta"><Clock3 :size="13" />{{ item.read_minutes }} 分钟<span v-if="item.assigned" class="chip amber">护理推送</span></div>
          </button>
          <button class="knowledge-fav icon-btn" :class="{ active: favorite('article', item.id) }"
            :aria-label="favorite('article', item.id) ? '取消收藏' : '收藏'" @click="toggleFavorite('article', item.id)">
            <Heart :size="17" :fill="favorite('article', item.id) ? 'currentColor' : 'none'" />
          </button>
        </article>
      </div>
      <div v-if="!filteredArticles.length" class="empty"><strong>这个分类还没有已审核内容</strong><span>换个分类看看，或稍后再来。</span></div>
      <p class="content-disclaimer">知识内容为演示科普，已标注来源与审核人；不能替代医生、营养师或护理人员的个体化评估。</p>
    </template>

    <template v-else-if="tab === 'recipes'">
      <div class="recipe-toolbar panel">
        <div>
          <span class="section-kicker">菜谱百科 · 29 道</span>
          <h2 class="panel-title">看懂做法，再决定吃不吃</h2>
          <p class="panel-sub">每道菜都能按您的档案做安全校验；菜谱不是菜单，想吃可以提交加菜请求。</p>
        </div>
        <div class="segmented">
          <button :aria-pressed="recipeCategory === 'all'" @click="recipeCategory = 'all'">全部</button>
          <button v-for="item in recipeCategories" :key="item" :aria-pressed="recipeCategory === item"
            @click="recipeCategory = item">{{ item }}</button>
        </div>
      </div>
      <div class="recipe-grid">
        <article v-for="item in filteredRecipes" :key="item.dish" class="recipe-card">
          <button class="recipe-media" @click="openRecipe(item.dish)">
            <img :src="item.image" :alt="item.name" loading="lazy" />
            <span v-if="item.my" class="chip recipe-safety" :class="safetyTone(item.my.status)">{{ safetyText(item.my.status) }}</span>
          </button>
          <div class="recipe-body">
            <div class="row between"><h3>{{ item.name }}</h3><span class="tiny-text">{{ item.prep_minutes }} 分钟</span></div>
            <p class="small muted">{{ item.category }} · {{ item.kcal }} kcal · 蛋白 {{ item.protein }}g</p>
            <div class="recipe-textures"><span v-for="texture in item.texture_variants.slice(0, 3)" :key="texture.value" class="tag">{{ texture.label }}</span></div>
            <div class="row">
              <button class="btn tiny soft" @click="openRecipe(item.dish)">看做法</button>
              <button v-if="item.my?.status === 'excluded'" class="btn tiny coral" @click="openRecipe(item.dish)">为什么不适合</button>
              <button v-else class="btn tiny ghost" @click="openRecipe(item.dish)">我能吃吗</button>
            </div>
          </div>
        </article>
      </div>
    </template>

    <template v-else-if="tab === 'saved'">
      <div class="saved-toolbar">
        <div class="segmented">
          <button :aria-pressed="savedTab === 'favorites'" @click="savedTab = 'favorites'">收藏 {{ content.favorites.length }}</button>
          <button :aria-pressed="savedTab === 'history'" @click="savedTab = 'history'">历史 {{ content.history.length }}</button>
          <button :aria-pressed="savedTab === 'assignments'" @click="savedTab = 'assignments'">护理推送 {{ content.assignments.length }}</button>
        </div>
        <span class="tiny-text">仅自己可见 · 可随时取消收藏</span>
      </div>
      <div v-if="!savedItems.length" class="empty"><strong>这里还是空的</strong><span>阅读文章、查看菜谱或收藏视频后会出现在这里。</span></div>
      <div class="saved-grid">
        <article v-for="item in savedItems" :key="item.kind + item.content_id" class="saved-card">
          <button class="saved-main" @click="openItem(item)">
            <span class="saved-art" :class="item.tone">
              <component :is="artIcon(item.art)" :size="24" />
            </span>
            <span class="saved-copy">
              <span class="chip" :class="item.kind === 'article' ? 'green' : item.kind === 'dish' ? 'amber' : 'blue'">
                {{ item.kind === 'article' ? '知识' : item.kind === 'dish' ? '菜谱' : '小课堂' }}
              </span>
              <b>{{ item.title }}</b>
              <small>{{ item.summary }}</small>
              <span class="tiny-text">{{ item.action ? `最近${item.action === 'read' ? '阅读' : item.action === 'complete' ? '看完' : '浏览'}` : '收藏' }} {{ dateText(item.created_at) }}</span>
            </span>
            <ChevronRight :size="16" />
          </button>
          <button v-if="savedTab === 'favorites'" class="icon-btn" aria-label="取消收藏"
            @click="toggleFavorite(item.kind as 'article' | 'dish' | 'video', item.content_id)">
            <X :size="16" />
          </button>
        </article>
      </div>
    </template>

    <CareCirclePanel v-else :state="state" :ctx="ctx" :notify="notify" />

    <Sheet v-if="article" :title="article.title" :subtitle="`${article.category_label} · ${article.read_minutes} 分钟 · 审核：${article.reviewer}`"
      wide @close="article = null">
      <div class="article-reader">
        <div class="article-meta">
          <span class="chip" :class="articleTone(article)">{{ article.category_label }}</span>
          <span v-for="tag in article.tags" :key="tag" class="chip muted">{{ tag }}</span>
          <span class="chip muted">{{ article.status === 'published' ? '已审核发布' : article.status === 'draft' ? '草稿' : '已过期' }}</span>
        </div>
        <div class="article-blocks">
          <template v-for="(block, index) in article.blocks" :key="index">
            <h3 v-if="block.type === 'h'">{{ block.text }}</h3>
            <ul v-else-if="block.type === 'list'"><li v-for="item in block.items" :key="item">{{ item }}</li></ul>
            <p v-else-if="block.type === 'note'" class="article-note">{{ block.text }}</p>
            <p v-else>{{ block.text }}</p>
          </template>
        </div>
        <div v-if="article.related_dishes.length" class="related-row">
          <span class="label">相关菜谱</span>
          <button v-for="dish in article.related_dishes" :key="dish.dish" class="related-dish" @click="article = null; openRecipe(dish.dish)">
            <img :src="dish.image" :alt="dish.name" /><span>{{ dish.name }}<small>{{ dish.category }}</small></span>
          </button>
        </div>
        <div v-if="article.video" class="article-video">
          <PlaySquare :size="20" /><div><b>{{ article.video.title }}</b><p>{{ article.video.summary }}</p></div>
          <button class="btn tiny soft" @click="openArticleVideo">播放</button>
        </div>
        <div class="source-box">
          <b>来源：{{ article.source_detail.name }}</b>
          <p>{{ article.source_detail.note }}</p>
          <p class="tiny-text">审核：{{ article.reviewer }} · {{ article.reviewed_at?.slice(0, 10) }} · 有效期至 {{ article.expires_at?.slice(0, 10) }}</p>
          <a v-if="article.external_url" :href="article.external_url" target="_blank" rel="noreferrer" class="original-link">阅读官方原文 <ExternalLink :size="12" /></a>
          <p class="tiny-text">{{ article.disclaimer }}</p>
        </div>
      </div>
      <template #footer>
        <button class="btn ghost" @click="speakArticle"><Volume2 :size="16" />朗读全文</button>
        <button class="btn ghost" @click="toggleFavorite('article', article.id)">
          <Heart :size="16" :fill="article.favorite ? 'currentColor' : 'none'" />{{ article.favorite ? '取消收藏' : '收藏' }}
        </button>
        <button class="btn primary" @click="article = null">读完了</button>
      </template>
    </Sheet>

    <Sheet v-if="recipe" :title="recipe.name" :subtitle="`${recipe.category} · ${recipe.prep_minutes} 分钟 · 1 人份`" wide @close="recipe = null">
      <div class="recipe-reader">
        <div class="recipe-reader-head">
          <img :src="recipe.image" :alt="recipe.name" />
          <div>
            <div class="row">
              <span v-if="recipe.safety" class="chip" :class="safetyTone(recipe.safety.status)">{{ safetyText(recipe.safety.status) }}</span>
              <span v-if="recipe.in_menu" class="chip green">本餐菜单内</span>
              <span v-for="texture in recipe.texture_variants" :key="texture.value" class="tag">{{ texture.label }}</span>
            </div>
            <p v-if="recipe.safety && safeReasons(recipe.safety)" class="safety-reason"><ShieldCheck :size="15" />{{ safeReasons(recipe.safety) }}</p>
            <p v-else class="small muted">这道菜与您当前的过敏原、吞咽质地和治疗饮食没有发现冲突。</p>
            <div class="recipe-nutrition">
              <span><b>{{ recipe.nutrition.kcal }}</b> kcal</span><span><b>{{ recipe.nutrition.protein }}</b>g 蛋白</span>
              <span><b>{{ recipe.nutrition.sodium }}</b>mg 钠</span><span><b>{{ recipe.nutrition.fiber }}</b>g 纤维</span>
            </div>
          </div>
        </div>
        <div class="recipe-columns">
          <section><h3>食材</h3><p>{{ recipe.ingredients.join('、') }}</p><h3>过敏原</h3><p>{{ recipe.allergens.join('、') || '无已知过敏原' }}</p></section>
          <section><h3>做法</h3><ol><li v-for="step in recipe.steps" :key="step">{{ step }}</li></ol></section>
        </div>
        <div class="recipe-tips"><b>照护提示</b><ul><li v-for="tip in recipe.tips" :key="tip">{{ tip }}</li></ul></div>
        <p class="hint">{{ recipe.disclaimer }}</p>
      </div>
      <template #footer>
        <button class="btn ghost" @click="recipe = null">关闭</button>
        <button v-if="recipe.in_menu && ['allowed', 'modified'].includes(recipe.safety?.status || '') && !['proxy', 'family'].includes(state.resident.capability) && ctx.role !== 'family'"
          class="btn primary" @click="recipe = null; emit('navigate', 'menu')">去菜单选它</button>
        <button v-else class="btn primary" :disabled="busy" @click="requestDish">提交加菜请求</button>
      </template>
    </Sheet>
  </div>
</template>

<style scoped>
.health-hub { display: flex; flex-direction: column; gap: 15px; }
.health-hero { display: flex; justify-content: space-between; align-items: flex-end; gap: 16px; flex-wrap: wrap; background: linear-gradient(135deg, #f5f2e9, #eaf1e9); border: 1px solid var(--line); border-radius: 20px; padding: 20px 22px; }
.health-hero h1 { font-family: var(--font-display); font-size: 32px; letter-spacing: .03em; margin-top: 2px; }
.health-hero p { color: var(--muted); font-size: 13px; margin-top: 4px; max-width: 640px; }
.health-search { display: flex; align-items: center; gap: 7px; background: var(--surface); border: 1px solid var(--line-strong); border-radius: 999px; padding: 5px 6px 5px 12px; min-width: min(100%, 410px); }
.health-search input { border: 0; outline: 0; background: transparent; flex: 1; min-width: 0; font-size: 13px; }
.health-search .btn { flex: 0 0 auto; white-space: nowrap; }
.health-tabs { align-self: flex-start; }
.health-tabs button { display: inline-flex; align-items: center; gap: 6px; }
.tab-count { background: var(--green-soft); color: var(--green-deep); border-radius: 99px; padding: 1px 6px; font-size: 10px; }
.assignment-banner { display: flex; align-items: center; gap: 12px; background: var(--amber-soft); border-color: #ead7b5; }
.assignment-banner > div:nth-child(2) { flex: 1; }
.assignment-banner b { color: #6b4a16; }
.assignment-banner p { color: #7b5b2d; font-size: 12px; margin-top: 2px; }
.assignment-icon { width: 38px; height: 38px; border-radius: 11px; background: #fff8e9; color: #7b4e0d; display: grid; place-items: center; flex: 0 0 auto; }
.featured-article { display: flex; gap: 16px; align-items: stretch; cursor: pointer; overflow: hidden; background: linear-gradient(135deg, #fffdf8, #f3f7ef); }
.featured-article:hover { border-color: var(--line-strong); }
.featured-art { min-width: 150px; border-radius: 14px; display: grid; place-items: center; background: var(--green-soft); color: var(--green-deep); }
.featured-art.amber { background: var(--amber-soft); color: #7b4e0d; }
.featured-art.blue { background: var(--blue-soft); color: #28536b; }
.featured-art.coral { background: var(--coral-soft); color: #8c352c; }
.featured-art.purple { background: var(--purple-soft); color: #4e4176; }
.featured-copy { flex: 1; display: flex; flex-direction: column; gap: 6px; }
.featured-copy h2 { font-family: var(--font-display); font-size: 24px; }
.featured-copy p { color: var(--muted); font-size: 13px; flex: 1; }
.featured-copy .btn { margin-left: auto; }
.category-strip { display: flex; gap: 5px; flex-wrap: wrap; }
.category-strip .chip { border: 1px solid var(--line); cursor: pointer; }
.category-strip .chip.solid { background: var(--green); color: #fff; border-color: var(--green); }
.knowledge-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(245px, 1fr)); gap: 11px; }
.knowledge-card { position: relative; background: var(--surface); border: 1px solid var(--line); border-radius: 16px; overflow: hidden; display: flex; flex-direction: column; }
.knowledge-card:hover { border-color: var(--line-strong); box-shadow: var(--shadow-sm); }
.knowledge-card-main { border: 0; background: none; text-align: left; padding: 15px; display: flex; flex-direction: column; gap: 7px; flex: 1; }
.knowledge-art { width: 44px; height: 44px; border-radius: 12px; display: grid; place-items: center; background: var(--green-soft); color: var(--green-deep); }
.knowledge-card.amber .knowledge-art { background: var(--amber-soft); color: #7b4e0d; }
.knowledge-card.blue .knowledge-art { background: var(--blue-soft); color: #28536b; }
.knowledge-card.coral .knowledge-art { background: var(--coral-soft); color: #8c352c; }
.knowledge-card.purple .knowledge-art { background: var(--purple-soft); color: #4e4176; }
.knowledge-card h3 { font-size: 17px; line-height: 1.35; }
.knowledge-card p { color: var(--muted); font-size: 12px; line-height: 1.55; display: -webkit-box; -webkit-line-clamp: 3; -webkit-box-orient: vertical; overflow: hidden; }
.knowledge-meta { display: flex; align-items: center; gap: 5px; color: var(--muted-2); font-size: 10.5px; margin-top: auto; flex-wrap: wrap; }
.knowledge-fav { position: absolute; right: 9px; top: 9px; background: var(--surface); box-shadow: var(--shadow-sm); }
.knowledge-fav.active { color: var(--coral); }
.content-disclaimer { color: var(--muted); font-size: 11px; text-align: center; padding: 4px 10px; }
.recipe-toolbar { display: flex; justify-content: space-between; gap: 14px; align-items: flex-end; flex-wrap: wrap; }
.recipe-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); gap: 11px; }
.recipe-card { background: var(--surface); border: 1px solid var(--line); border-radius: 15px; overflow: hidden; display: flex; flex-direction: column; }
.recipe-card:hover { box-shadow: var(--shadow-sm); border-color: var(--line-strong); }
.recipe-media { position: relative; border: 0; padding: 0; aspect-ratio: 16/10; overflow: hidden; background: var(--surface-2); }
.recipe-media img { width: 100%; height: 100%; object-fit: cover; }
.recipe-safety { position: absolute; left: 8px; top: 8px; }
.recipe-body { padding: 11px 12px; display: flex; flex-direction: column; gap: 6px; flex: 1; }
.recipe-body h3 { font-size: 16px; }
.recipe-textures { display: flex; gap: 3px; flex-wrap: wrap; }
.recipe-textures .tag { font-size: 10.5px; }
.recipe-body .row { margin-top: auto; }
.saved-toolbar { display: flex; justify-content: space-between; gap: 10px; align-items: center; flex-wrap: wrap; }
.saved-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; }
.saved-card { background: var(--surface); border: 1px solid var(--line); border-radius: 13px; display: flex; align-items: flex-start; gap: 5px; padding: 7px; }
.saved-main { border: 0; background: none; display: flex; align-items: center; gap: 10px; text-align: left; flex: 1; min-width: 0; padding: 3px; }
.saved-art { width: 46px; height: 46px; border-radius: 10px; display: grid; place-items: center; background: var(--green-soft); color: var(--green-deep); flex: 0 0 auto; }
.saved-art.amber { background: var(--amber-soft); color: #7b4e0d; }
.saved-art.blue { background: var(--blue-soft); color: #28536b; }
.saved-art.coral { background: var(--coral-soft); color: #8c352c; }
.saved-copy { display: flex; flex-direction: column; gap: 2px; min-width: 0; }
.saved-copy b { font-size: 13.5px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.saved-copy small { color: var(--muted); font-size: 11px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.article-reader { display: flex; flex-direction: column; gap: 13px; }
.article-meta { display: flex; gap: 5px; flex-wrap: wrap; }
.article-blocks { max-width: 760px; display: flex; flex-direction: column; gap: 10px; line-height: 1.75; }
.article-blocks h3 { font-size: 18px; margin-top: 4px; }
.article-blocks p, .article-blocks li { font-size: 14px; }
.article-blocks ul, .article-blocks ol { padding-left: 20px; list-style: disc; display: flex; flex-direction: column; gap: 5px; }
.article-note { background: var(--amber-soft); color: #6b4a16; border-radius: 9px; padding: 10px; font-size: 13px !important; }
.related-row { display: flex; gap: 7px; flex-wrap: wrap; align-items: center; border-top: 1px solid var(--line); padding-top: 10px; }
.related-dish { display: flex; align-items: center; gap: 6px; border: 1px solid var(--line); border-radius: 9px; padding: 4px; background: var(--surface); text-align: left; }
.related-dish img { width: 38px; height: 38px; border-radius: 6px; object-fit: cover; }
.related-dish span { display: flex; flex-direction: column; font-size: 11.5px; }
.related-dish small { color: var(--muted); font-size: 10px; }
.article-video { display: flex; align-items: center; gap: 10px; background: var(--blue-soft); color: #28536b; border-radius: 10px; padding: 10px; }
.article-video > div { flex: 1; }
.article-video p { font-size: 11.5px; color: #486a7b; }
.source-box { background: var(--surface-2); border-radius: 10px; padding: 11px; display: flex; flex-direction: column; gap: 3px; font-size: 11.5px; color: var(--muted); }
.source-box b { color: var(--ink-soft); }
.original-link { color: var(--green-deep); display: inline-flex; align-items: center; gap: 3px; font-size: 11.5px; }
.recipe-reader { display: flex; flex-direction: column; gap: 14px; }
.recipe-reader-head { display: flex; gap: 14px; align-items: flex-start; }
.recipe-reader-head > img { width: 190px; aspect-ratio: 4/3; object-fit: cover; border-radius: 13px; flex: 0 0 auto; }
.recipe-reader-head > div { flex: 1; display: flex; flex-direction: column; gap: 6px; }
.recipe-nutrition { display: grid; grid-template-columns: repeat(4, 1fr); gap: 5px; background: var(--surface-2); padding: 8px; border-radius: 9px; font-size: 10.5px; color: var(--muted); }
.recipe-nutrition b { display: block; font-size: 15px; color: var(--ink); }
.safety-reason { display: flex; gap: 5px; align-items: center; background: var(--amber-soft); color: #6b4a16; border-radius: 8px; padding: 7px 9px; font-size: 12px; }
.recipe-columns { display: grid; grid-template-columns: 0.8fr 1.2fr; gap: 18px; }
.recipe-columns h3 { font-size: 14px; margin-bottom: 4px; }
.recipe-columns p { color: var(--muted); font-size: 12.5px; margin-bottom: 10px; }
.recipe-columns ol { padding-left: 19px; list-style: decimal; display: flex; flex-direction: column; gap: 6px; font-size: 12.5px; }
.recipe-tips { background: var(--green-soft); color: var(--green-deep); border-radius: 10px; padding: 9px 11px; font-size: 12px; }
.recipe-tips ul { margin-top: 4px; padding-left: 17px; list-style: disc; display: flex; flex-direction: column; gap: 3px; }
.result-group { margin-top: 10px; }
.result-group h3 { font-size: 13px; margin-bottom: 5px; color: var(--muted); }
.result-row { width: 100%; border: 0; border-top: 1px dashed var(--line); background: none; padding: 8px 0; display: flex; align-items: center; gap: 9px; text-align: left; }
.result-row:first-of-type { border-top: 0; }
.result-row img, .result-icon { width: 42px; height: 42px; border-radius: 9px; object-fit: cover; display: grid; place-items: center; background: var(--green-soft); color: var(--green-deep); flex: 0 0 auto; }
.result-icon.amber { background: var(--amber-soft); color: #7b4e0d; }
.result-row > span:nth-child(2) { display: flex; flex-direction: column; flex: 1; min-width: 0; }
.result-row b { font-size: 13px; }
.result-row small { color: var(--muted); font-size: 11px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
@media (max-width: 900px) {
  .saved-grid { grid-template-columns: 1fr; }
  .featured-art { min-width: 90px; }
  .featured-copy h2 { font-size: 20px; }
  .recipe-columns { grid-template-columns: 1fr; }
  .recipe-reader-head > img { width: 130px; }
}
@media (max-width: 640px) {
  .health-hero { padding: 16px; }
  .health-hero h1 { font-size: 26px; }
  .health-search { width: 100%; }
  .featured-article { flex-direction: column; }
  .featured-art { min-height: 74px; }
  .knowledge-grid { grid-template-columns: 1fr; }
  .recipe-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; }
  .recipe-reader-head { flex-direction: column; }
  .recipe-reader-head > img { width: 100%; max-height: 180px; }
  .recipe-nutrition { grid-template-columns: repeat(2, 1fr); }
  .saved-toolbar { align-items: flex-start; flex-direction: column; }
  .health-tabs { width: 100%; overflow-x: auto; }
  .health-tabs button { white-space: nowrap; }
}
</style>
