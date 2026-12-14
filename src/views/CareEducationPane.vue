<script setup lang="ts">
import { computed, ref } from 'vue'
import {
  BookOpen, ChevronRight, Heart, Search, Send,
} from 'lucide-vue-next'
import Sheet from '../components/Sheet.vue'
import { errorMessage, getArticle } from '../lib/api'
import { shortDate } from '../lib/format'
import type { ArticleDetail, ArticleSummary, Context, State, WriteAction } from '../types'

const props = defineProps<{
  state: State
  ctx: Context
  busy: boolean
  write: WriteAction
  notify: (text: string) => void
}>()

const mode = ref<'assignments' | 'library' | 'saved'>('assignments')
const category = ref('all')
const query = ref('')
const article = ref<ArticleDetail | null>(null)
const loading = ref(false)
const note = ref('')

const content = computed(() => props.state.content)
const residentName = computed(() => props.state.resident.nickname || props.state.resident.name)
const published = computed(() => content.value.knowledge)
const assignments = computed(() => content.value.assignments)
const filtered = computed(() => {
  const q = query.value.trim().toLowerCase()
  return published.value.filter(item => {
    if (category.value !== 'all' && item.category !== category.value) return false
    if (!q) return true
    return [item.title, item.summary, ...item.tags].some(value => value.toLowerCase().includes(q))
  })
})
const categories = computed(() => content.value.categories)
const saved = computed(() => [...content.value.favorites, ...content.value.history]
  .filter((item, index, list) => list.findIndex(other => other.kind === item.kind && other.content_id === item.content_id) === index))

function statusLabel(status: string) {
  return status === 'assigned' ? '待阅读' : status === 'read' ? '已阅读' : status === 'completed' ? '已完成' : '已关闭'
}
function statusTone(status: string) {
  return status === 'assigned' ? 'amber' : status === 'read' ? 'green' : 'muted'
}
async function open(id: number) {
  loading.value = true
  note.value = ''
  try {
    article.value = await getArticle(id, props.ctx)
  } catch (error) {
    props.notify(errorMessage(error))
  } finally {
    loading.value = false
  }
}
async function assign() {
  if (!article.value) return
  const result = await props.write('/content/assign', {
    kind: 'article', content_id: String(article.value.id), note: note.value,
  }, `已推送给${residentName.value}`)
  if (result) article.value = null
}
function openSaved(item: { kind: string; content_id: string }) {
  if (item.kind === 'article') open(Number(item.content_id))
}
</script>

<template>
  <section class="care-education">
    <div class="workhead">
      <div>
        <span class="section-kicker">健康教育 · {{ residentName }}</span>
        <h2>把合适的内容，推到合适的人</h2>
        <p class="muted small">只展示已审核文章；推送、阅读、完成都留痕。用药查询不在本模块范围。</p>
      </div>
      <div class="edu-tabs segmented">
        <button :aria-pressed="mode === 'assignments'" @click="mode = 'assignments'">推送记录 {{ assignments.length }}</button>
        <button :aria-pressed="mode === 'library'" @click="mode = 'library'">内容库 {{ published.length }}</button>
        <button :aria-pressed="mode === 'saved'" @click="mode = 'saved'">收藏/浏览 {{ saved.length }}</button>
      </div>
    </div>

    <div v-if="mode === 'assignments'" class="edu-grid">
      <article v-for="item in assignments" :key="item.id" class="edu-card assignment">
        <div class="edu-icon"><BookOpen :size="22" /></div>
        <div class="edu-copy">
          <div class="row"><span class="chip" :class="statusTone(item.status)">{{ statusLabel(item.status) }}</span><span class="tiny-text">{{ item.note || '按评估推送' }}</span></div>
          <h3>{{ item.title }}</h3>
          <p>{{ item.summary }}</p>
          <span class="tiny-text">{{ item.assigned_by }} · {{ shortDate(item.created_at) }}</span>
        </div>
        <button class="btn tiny soft" @click="open(Number(item.content_id))">查看 <ChevronRight :size="14" /></button>
      </article>
      <div v-if="!assignments.length" class="empty"><strong>还没有推送记录</strong><span>去内容库选一篇已审核文章推给 {{ residentName }}。</span><button class="btn tiny soft" @click="mode = 'library'">去内容库</button></div>
    </div>

    <template v-else-if="mode === 'library'">
      <div class="library-toolbar">
        <div class="category-strip">
          <button class="chip" :class="{ 'chip solid': category === 'all' }" @click="category = 'all'">全部 {{ published.length }}</button>
          <button v-for="item in categories" :key="item.id" class="chip" :class="{ 'chip solid': category === item.id }" @click="category = item.id">{{ item.label }}</button>
        </div>
        <label class="inline-search"><Search :size="15" /><input v-model="query" placeholder="搜文章标题、标签…" /></label>
      </div>
      <div class="edu-grid">
        <article v-for="item in filtered" :key="item.id" class="edu-card">
          <div class="edu-icon" :class="item.tone"><BookOpen :size="22" /></div>
          <div class="edu-copy">
            <div class="row"><span class="chip" :class="item.tone">{{ item.category_label }}</span><span class="tiny-text">{{ item.read_minutes }} 分钟 · 审核 {{ item.reviewer }}</span></div>
            <h3>{{ item.title }}</h3>
            <p>{{ item.summary }}</p>
            <span class="tiny-text">来源：{{ item.source }}</span>
          </div>
          <button class="btn tiny soft" @click="open(item.id)">预览/推送</button>
        </article>
      </div>
      <div v-if="!filtered.length" class="empty"><strong>没有匹配内容</strong><span>换个分类或关键词试试。</span></div>
    </template>

    <template v-else>
      <div class="edu-grid">
        <article v-for="item in saved" :key="item.kind + item.content_id" class="edu-card">
          <div class="edu-icon" :class="item.tone"><Heart :size="20" /></div>
          <div class="edu-copy">
            <div class="row"><span class="chip muted">{{ item.kind === 'article' ? '知识' : item.kind === 'dish' ? '菜谱' : '视频' }}</span><span class="tiny-text">{{ item.created_at ? shortDate(item.created_at) : '' }}</span></div>
            <h3>{{ item.title }}</h3>
            <p>{{ item.summary }}</p>
          </div>
          <button v-if="item.kind === 'article'" class="btn tiny ghost" @click="open(Number(item.content_id))">查看</button>
        </article>
      </div>
      <div v-if="!saved.length" class="empty"><strong>还没有收藏或浏览记录</strong><span>老人阅读内容后，这里会显示其兴趣线索。</span></div>
    </template>

    <Sheet v-if="article" :title="article.title" :subtitle="`${article.category_label} · ${article.read_minutes} 分钟 · 审核 ${article.reviewer}`" wide @close="article = null">
      <div class="article-reader">
        <div class="row"><span class="chip" :class="article.tone">{{ article.category_label }}</span><span v-for="tag in article.tags" :key="tag" class="chip muted">{{ tag }}</span><span class="chip green">已审核</span></div>
        <div class="article-blocks">
          <template v-for="(block, index) in article.blocks" :key="index">
            <h3 v-if="block.type === 'h'">{{ block.text }}</h3>
            <ul v-else-if="block.type === 'list'"><li v-for="entry in block.items" :key="entry">{{ entry }}</li></ul>
            <p v-else-if="block.type === 'note'" class="article-note">{{ block.text }}</p>
            <p v-else>{{ block.text }}</p>
          </template>
        </div>
        <div class="source-box">
          <b>来源：{{ article.source_detail.name }}</b>
          <p>{{ article.source_detail.note }}</p>
          <p class="tiny-text">审核：{{ article.reviewer }} · 有效期至 {{ article.expires_at?.slice(0, 10) }}</p>
        </div>
        <label class="field"><span>推送备注（可选）</span><input v-model="note" maxlength="120" placeholder="例如：近期咀嚼评估偏弱，建议先看软食篇" /></label>
      </div>
      <template #footer>
        <button class="btn ghost" @click="article = null">关闭</button>
        <button class="btn primary" :disabled="busy" @click="assign"><Send :size="15" />推送给 {{ residentName }}</button>
      </template>
    </Sheet>
  </section>
</template>

<style scoped>
.care-education { display: flex; flex-direction: column; gap: 13px; }
.edu-tabs { flex-wrap: wrap; }
.edu-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; }
.edu-card { background: var(--surface); border: 1px solid var(--line); border-radius: 14px; padding: 12px; display: flex; gap: 10px; align-items: flex-start; }
.edu-card.assignment { border-left: 3px solid var(--amber); }
.edu-icon { width: 42px; height: 42px; border-radius: 11px; display: grid; place-items: center; background: var(--green-soft); color: var(--green-deep); flex: 0 0 auto; }
.edu-icon.amber { background: var(--amber-soft); color: #7b4e0d; }
.edu-icon.blue { background: var(--blue-soft); color: #28536b; }
.edu-icon.coral { background: var(--coral-soft); color: #8c352c; }
.edu-icon.purple { background: var(--purple-soft); color: #4e4176; }
.edu-copy { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 3px; }
.edu-copy h3 { font-size: 14.5px; }
.edu-copy p { color: var(--muted); font-size: 11.5px; line-height: 1.5; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
.library-toolbar { display: flex; justify-content: space-between; gap: 10px; align-items: center; flex-wrap: wrap; }
.category-strip { display: flex; gap: 4px; flex-wrap: wrap; }
.category-strip .chip { border: 1px solid var(--line); cursor: pointer; }
.category-strip .chip.solid { background: var(--green); color: #fff; }
.inline-search { display: flex; align-items: center; gap: 5px; border: 1px solid var(--line); border-radius: 99px; padding: 5px 10px; background: var(--surface); }
.inline-search input { border: 0; outline: 0; background: none; font-size: 12px; min-width: 150px; }
.article-reader { display: flex; flex-direction: column; gap: 12px; }
.article-blocks { max-width: 760px; display: flex; flex-direction: column; gap: 9px; line-height: 1.75; }
.article-blocks h3 { font-size: 17px; }
.article-blocks p, .article-blocks li { font-size: 13.5px; }
.article-blocks ul { padding-left: 20px; list-style: disc; display: flex; flex-direction: column; gap: 5px; }
.article-note { background: var(--amber-soft); color: #6b4a16; border-radius: 8px; padding: 9px; }
.source-box { background: var(--surface-2); border-radius: 9px; padding: 10px; font-size: 11.5px; color: var(--muted); display: flex; flex-direction: column; gap: 3px; }
.source-box b { color: var(--ink-soft); }
@media (max-width: 900px) { .edu-grid { grid-template-columns: 1fr; } }
</style>
