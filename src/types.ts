export type Role = 'elder' | 'family' | 'care' | 'kitchen' | 'dietitian' | 'admin'
export type Meal = 'breakfast' | 'lunch' | 'dinner'
export type Capability = 'autonomous' | 'assisted' | 'proxy'

export interface Reason {
  dimension: string
  detail: string
  hard: boolean
}

export interface Evaluation {
  dish: number
  status: 'allowed' | 'modified' | 'quota' | 'excluded'
  safe: boolean
  texture: string | null
  texture_label: string
  texture_iddsi?: number | null
  texture_note: string
  requires_quota: boolean
  quota_diet: string | null
  reasons: Reason[]
  hard_reasons: Reason[]
  soft_reasons: Reason[]
  modification: {
    texture: string
    texture_label: string
    iddsi?: number
    note: string
    diet: string | null
  } | null
  warnings: string[]
  risks: string[]
}

export interface Dish {
  id: number
  name: string
  category: string
  tags: string[]
  ingredients: string[]
  allergens: string[]
  texture: string
  textures: string[]
  texture_notes: Record<string, string>
  meals: string[]
  grams: number
  kcal: number
  protein: number
  fat: number
  carbs: number
  fiber: number
  sodium: number
  potassium?: number
  phosphorus?: number
  calcium?: number
  iron?: number
  zinc?: number
  vit_a?: number
  vit_c?: number
  vit_d?: number
  vit_b12?: number
  folate?: number
  gi?: number
  purine?: number
  sugar?: number
  fluid?: number
  cost: number
  image: string
  nutrition_tags?: string[]
  risks?: string[]
  texture_risks?: Record<string, string[]>
  flags?: Record<string, boolean>
  diet_overrides?: Record<string, string>
  texture_label?: string
}

export interface Suitability {
  allowed: number
  modified: number
  quota: number
  excluded: number
  eaters: number
  top_reasons?: { detail: string; count: number }[]
}

export type MenuDish = Dish & { my?: Evaluation; suitability?: Suitability }

export interface Warning {
  code: string
  level: 'high' | 'medium' | 'info' | string
  text: string
  residents?: number[]
}

export interface Coverage {
  oral?: number
  covered?: number
  uncovered?: ResidentChoice[] | number
  quota_only?: ResidentChoice[]
  average_choices?: number
  choices?: number
  allowed?: number
  modified?: number
  quota?: number
  excluded?: number
  special?: boolean
  tube?: unknown[]
}

export interface ResidentChoice {
  resident: number
  name: string
  room: string
  unit: string
  capability: string
  tube: boolean
  special: boolean
  choices: number
  allowed: number
  modified: number
  quota: number
  excluded: number
  choice_ids: number[]
  quota_ids: number[]
  excluded_ids: number[]
  top_reasons: { detail: string; count: number }[]
}

export interface MenuData {
  date: string
  meal: string
  status: string
  published_at?: string
  published_by?: string
  version?: number
  items: number[]
  dishes: MenuDish[]
  coverage: Coverage | null
  warnings: Warning[]
  resident_rows?: ResidentChoice[]
}

export interface RankedDish extends Dish {
  score: number
  reason: string
  contributions: Record<string, number>
  factors: Record<string, number>
  evaluation: Evaluation
}

export interface ModelInfo {
  mode: string
  name: string
  events: number
  event_count?: number
  cold: boolean
  eligible: boolean
  ranker: string
  min_events: number
  scope: string
  candidates: number
  excluded: number
  safety_violations: number
}

export interface Resident {
  id: number
  name: string
  nickname: string
  age?: number
  sex?: string
  room: string
  care_unit: string
  capability: Capability | string
  texture: string
  status?: string
  allergies?: string[]
  diet_orders?: string[]
  taboos?: string[]
  chewing?: number
  swallowing?: number
  digestion?: number
  frailty?: number
  severity?: number
  tube_feeding?: boolean
  weight?: number
  height?: number
  bmi?: number
  meds?: string[]
  outdoor_minutes?: number
  bowel?: string
  appetite?: string
  weight_loss?: boolean
  anemia?: boolean
  fever?: boolean
  fluid_low?: boolean
  preferences?: string[]
  dislikes?: string[]
  family?: { name: string; relation: string }
  notes?: string
  cognition?: string
  mobility?: string
  admission_date?: string
  assessed_at?: string
  assessed_by?: string
  capability_label?: string
  texture_label?: string
  diet_labels?: string[]
  allergy_labels?: string[]
  taboo_labels?: string[]
  special_needed?: boolean
}

export interface OrderItem {
  dish: number
  texture: string
  note: string
  name?: string
  texture_label?: string
}

export interface Order {
  id: number
  resident: number
  name: string
  nickname?: string
  room: string
  care_unit: string
  date: string
  meal: string
  items: OrderItem[]
  dishes: OrderItem[]
  note: string
  source: string
  source_label: string
  status: string
  status_label: string
  intent: Record<string, string>
  created_at: string
  updated_at?: string
  delivered_at?: string
}

export interface Special {
  id: number
  resident: number
  name: string
  room: string
  care_unit: string
  date: string
  meal: string
  diet: string
  diet_label: string
  texture: string
  texture_label: string
  items: OrderItem[]
  dishes: OrderItem[]
  note: string
  status: string
  status_label: string
  label: string
  checked: boolean
  checked_at?: string
  check_errors?: number
  created_at: string
}

export interface Feedback {
  id?: number
  order_id: number
  resident: number
  dish: number
  source: string
  rating: number
  intake: number
  leftover: number
  reason: string
  note: string
  created_at: string
}

export interface FeedbackSummary {
  count: number
  positive: number
  negative: number
  leftover_rate: number
  low_intake: number
}

export interface RequestData {
  id: number
  resident: number
  name: string
  nickname?: string
  room: string
  care_unit: string
  date: string
  meal: string
  text: string
  desired: string
  category: string
  reason: string
  status: string
  reply: string
  alternative_dish: number | null
  alternative_dish_name: string
  alternative_date: string
  alternatives: number[]
  alternative_names: string[]
  source: string
  created_at: string
  resolved_at: string
  handled_by: string
}

export interface AdjustmentData {
  id: number
  order: number
  resident: number
  name: string
  room: string
  care_unit: string
  date: string
  meal: string
  items: OrderItem[]
  previous_items: OrderItem[]
  proposed_dishes: OrderItem[]
  current_items: OrderItem[]
  reason: string
  status: string
  reply: string
  impact: {
    delta: Record<string, number>
    stock: string
    schedule: string
  }
  requested_by: string
  order_status: string
  created_at: string
  resolved_at: string
  handled_by?: string
}

export interface FamilyInput {
  restriction?: string
  id: number
  resident: number
  name: string
  nickname?: string
  room: string
  care_unit: string
  author: string
  relation: string
  text: string
  tags: string[]
  status: string
  channel: string
  created_at: string
  reviewed_by: string
  reviewed_at: string
}

export interface Quota {
  id: number
  resident: number
  diet: string
  week: string
  status: string
  granted_by: string
  created_at: string
  used_at: string
  order: number | null
  note: string
}

export interface RuleData {
  id: number
  kind: string
  from: number
  to: number
  nutrient: string
  rationale: string
  status: string
  approved_by: string
  created_by: string
  created_at: string
  approved_at?: string
}

export interface NoteData {
  id: number
  date: string
  meal: string
  kind: string
  text: string
  status: string
  created_by: string
  created_at: string
  done_by?: string
  done_at?: string
}

export interface VideoSlide {
  art: string
  caption: string
  duration: number
}

export interface VideoData {
  id: string
  title: string
  summary: string
  source: string
  source_type: string
  presenter: string
  triggers: string[]
  topics: string[]
  tone: string
  url: string
  poster: string
  captions: boolean
  speech_rate: number
  duration: number
  slides: VideoSlide[]
}

export interface VideoPrompt {
  video: VideoData
  trigger: string
  reason: string
  source: string
  pushed_at: string
}

export interface Outreach {
  id: number
  resident: number
  date: string
  meal: string
  status: string
  note: string
  by: string
  created_at: string
}

export interface AlertRow {
  resident: number
  name: string
  room: string
  unit: string
  type: string
  severity: string
  missed_streak: number
  outreach: Outreach | null
  text: string
  order_status: string
}

export interface AlertsData {
  date: string
  meal: string
  phase: Phase
  total: number
  overdue: number
  urgent: number
  units: { unit: string; rows: AlertRow[] }[]
  pending_orders: Order[]
}

export interface Phase {
  phase: string
  cutoff_at: string
  serve_at: string
  minutes_left: number
  minutes_to_serve: number
}

export interface MealInfo {
  key: Meal
  label: string
  serve: string
  cutoff: string
  cutoff_at: string
  serve_at: string
}

export interface KPI {
  orders: number
  delivered: number
  pending_orders: number
  proxy_rate: number
  leftover_rate: number
  feedback_count: number
  low_intake: number
  special_total: number
  special_checked: number
  special_errors: number
  safety_violations: number
  requests_total: number
  requests_pending: number
  request_response_rate: number
  request_sla_hours: number
  coverage: { oral: number; covered: number; uncovered: number; average_choices: number }
  model: {
    enabled: boolean
    ranker: string
    min_events: number
    eligible: number
    autonomous: number
    cold: number
    eligible_ids: number[]
  }
  units: { unit: string; residents: number; selected: number; unselected: number }[]
  series: {
    date: string
    orders: number
    delivered: number
    feedback: number
    leftover_rate: number
    requests: number
  }[]
}

export interface DemandDish {
  dish: number
  name: string
  texture: string
  texture_label: string
  count: number
  ordinary: number
  special: number
}

export interface InventoryRow {
  dish: number
  name: string
  stock: number
  required: number
  shortfall: number
  unit: string
}

export interface DemandData {
  date: string
  meal: string
  total_portions: number
  by_dish: DemandDish[]
  by_type: { type: string; count: number }[]
  inventory: InventoryRow[]
  shortages: InventoryRow[]
  labels: Special[]
  feedback: FeedbackSummary
}

export interface ExperimentModel {
  name: string
  recall: number
  precision: number
  ndcg: number
  coverage: number
  hits: number
  seconds: number
  train_seconds?: number
  total_seconds?: number
  train_loss?: number
  config?: Record<string, unknown> | string
}

export interface ExperimentSplit {
  title: string
  description: string
  train_interactions: number
  train_users: number
  users: number
  items: number
  candidates: number
  positives: number
  models: ExperimentModel[]
}

export interface ExperimentReport {
  dataset: string
  total_interactions: number
  total_users: number
  total_items: number
  cutoff: string
  end_exclusive: string
  k: number
  seed: number
  min_rating: number
  min_history: number
  generated_at: string
  warm: ExperimentSplit
  cold: ExperimentSplit
  safety?: {
    title: string
    description: string
    violations: number
    checks: { name: string; value: string | number; status: string }[]
  }
}

export interface Settings {
  institution?: { name: string; units: string[]; beds: number }
  model?: {
    enabled: boolean
    ranker: string
    min_events: number
    scope: string
    updated_at: string
    updated_by: string
  }
  quota?: Record<string, number>
  menu?: { days: number; target_per_meal: number; allow_override: boolean }
  cutoffs?: Record<string, { cutoff: string; serve: string }>
  version?: number
}

export interface AssessmentOptions {
  chewing?: { value: number; label: string; desc: string }[]
  swallowing?: { value: number; label: string; desc: string }[]
  digestion?: { value: number; label: string; desc: string }[]
  frailty?: { value: number; label: string; desc: string }[]
  severity?: { value: number; label: string; desc: string }[]
  textures: { value: string; label: string; short: string; iddsi: number; desc: string }[]
  diets: { value: string; label: string; code: string; desc: string }[]
  taboos?: { value: string; label: string; code: string; desc?: string }[]
  capabilities?: { value: string; label: string; short: string; desc: string }[]
}

export interface AuditEntry {
  id: number
  actor: string
  action: string
  detail: Record<string, unknown>
  created_at: string
}

export interface Stats {
  [key: string]: number
}

export interface State {
  today: string
  now: string
  role: Role
  date: string
  meal: Meal
  phase: Phase
  cutoff: Phase
  institution: { name: string; units: string[]; beds: number }
  meals: MealInfo[]
  resident: Resident
  residents: Resident[]
  catalog: Dish[]
  menu: MenuData
  ranked: RankedDish[]
  model: ModelInfo | null
  excluded: { dish: Dish; evaluation: Evaluation; alternatives: { dish: Dish; evaluation: Evaluation; score: number }[] }[]
  favorites: number[]
  order: Order | null
  orders: Order[]
  specials: Special[]
  feedback: Feedback[]
  feedback_summary: FeedbackSummary
  requests: RequestData[]
  adjustments: AdjustmentData[]
  family_inputs: FamilyInput[]
  alerts: AlertsData | null
  outreach: Outreach[]
  notes: NoteData[]
  rules: RuleData[]
  videos: VideoData[]
  content: ContentState
  assistant: AssistantConfig
  care_messages_unread: number
  video_prompts: VideoPrompt[]
  myths: { id: string; label: string; video: string; note: string }[]
  quotas: Quota[]
  quota_available: Record<string, number>
  settings: Settings | null
  audit: AuditEntry[]
  experiment: ExperimentReport | null
  kpis: KPI | null
  demand: DemandData | null
  inventory: InventoryRow[]
  labels: Special[]
  stats: Stats
  assessments: AssessmentOptions
  allergens: string[]
  tags: string[]
  catalog_version: string
}

export interface Context {
  role: Role
  resident: number
  date: string
  meal: Meal
}

export type PersonalPage = 'menu' | 'orders' | 'health' | 'videos' | 'requests' | 'profile'

export interface ArticleBlock {
  type: 'p' | 'h' | 'list' | 'note'
  text?: string
  items?: string[]
}

export interface ArticleSummary {
  id: number
  title: string
  summary: string
  category: string
  category_label: string
  category_tone: string
  tags: string[]
  art: string
  tone: string
  read_minutes: number
  status: string
  reviewer: string
  source: string
  source_id: string
  external_url?: string
  source_url?: string
  body_mode?: string
  published_at: string
  expires_at: string
  featured: boolean
  related_dishes: number[]
  related_video: string
  disclaimer: string
  favorite?: boolean
  assigned?: boolean
}

export interface ArticleDetail extends Omit<ArticleSummary, 'related_dishes'> {
  blocks: ArticleBlock[]
  source_detail: {
    id: string; name: string; url: string; license: string; publisher: string; note: string
  }
  reviewed_at: string
  updated_at: string
  related_dishes: { dish: number; name: string; image: string; category: string; kcal: number }[]
  video: VideoSummary | null
}

export interface VideoSummary {
  id: string
  title: string
  summary: string
  duration: number
  source_type: string
  tone: string
  presenter: string
  topics: string[]
}

export interface RecipeTextureVariant {
  value: string
  label: string
  iddsi?: number
  note: string
}

export interface RecipeSummary {
  dish: number
  name: string
  category: string
  image: string
  tags: string[]
  kcal: number
  protein: number
  sodium: number
  prep_minutes: number
  servings: number
  steps_count: number
  texture_variants: RecipeTextureVariant[]
  my?: Evaluation
}

export interface RecipeDetail {
  dish: number
  name: string
  category: string
  image: string
  tags: string[]
  ingredients: string[]
  allergens: string[]
  nutrition: Record<string, number>
  default_texture: string
  texture_variants: RecipeTextureVariant[]
  steps: string[]
  tips: string[]
  prep_minutes: number
  servings: number
  disclaimer: string
  safety?: Evaluation
  in_menu: boolean
  menu_date: string
  menu_meal: string
}

export interface ContentFavoriteItem {
  kind: 'article' | 'dish' | 'video' | string
  content_id: string
  title: string
  summary: string
  image?: string
  art: string
  tone: string
  created_at: string
}

export interface ContentHistoryItem extends ContentFavoriteItem {
  action: string
}

export interface ContentAssignment {
  id: number
  resident: number
  kind: 'article' | 'video' | string
  content_id: string
  status: string
  assigned_by: string
  note: string
  created_at: string
  read_at: string
  title: string
  summary: string
  art: string
  tone: string
  image: string
}

export interface ContentCategory {
  id: string
  label: string
  desc: string
  tone: string
  art: string
  count: number
}

export interface ContentSource {
  id: string
  name: string
  url: string
  license: string
  publisher: string
  note: string
}

export interface ContentStats {
  published: number
  draft: number
  expired: number
  recipes: number
  favorites: number
  history: number
  assignments: number
}

export interface ContentState {
  categories: ContentCategory[]
  knowledge: ArticleSummary[]
  recipes: RecipeSummary[]
  featured: number | null
  favorites: ContentFavoriteItem[]
  history: ContentHistoryItem[]
  assignments: ContentAssignment[]
  review_queue: ArticleSummary[]
  sources: ContentSource[]
  stats: ContentStats
  import_policy?: { domains: string[]; max_bytes: number; note: string }
}

export interface AssistantConfig {
  configured: boolean
  base_url: string
  model: string
  has_key: boolean
}

export interface AssistantCitation {
  cite: string
  kind: 'dish' | 'menu' | 'article' | 'recipe' | 'video' | string
  id: number | string
  title: string
  subtitle: string
  action: string
}

export interface AssistantMessage {
  id?: number
  resident?: number
  role?: string
  sender: 'user' | 'assistant'
  content: string
  created_at?: string
  citations?: AssistantCitation[]
  safety?: string[]
  mode?: string
  model?: string
}

export interface AssistantResponse {
  ok: boolean
  answer: string
  citations: AssistantCitation[]
  safety: string[]
  mode: string
  model: string
  configured: boolean
  message_id: number
  history: AssistantMessage[]
}

export interface CareMessage {
  id: number
  author_role: string
  author_name: string
  text: string
  created_at: string
  read: boolean
  mine: boolean
}

export type WriteAction = (
  path: string,
  body?: Record<string, unknown>,
  success?: string,
) => Promise<Record<string, any> | null>

export type SearchAction = (text: string) => Promise<SearchResult | null>

export interface SearchNutrition {
  nutrients: string[]
  gaps: { nutrient: string; risk: string; evidence: string[] }[]
  gap_notes: string[]
}

export interface SearchMatch {
  dish: Dish
  evaluation: Evaluation
  score: number
  nutrient?: string
  nutrient_label?: string
  amount?: number
  unit?: string
  reason?: string
  off_menu?: boolean
  texture_filter?: boolean
  similar?: boolean
}

export interface SearchResult {
  query: string
  normalized: string
  intent: 'dish' | 'nutrition' | 'texture' | 'empty' | string
  tier: 1 | 2 | 3 | number
  title: string
  message: string
  one_liner: string
  matches: SearchMatch[]
  alternatives: SearchMatch[]
  nutrition: SearchNutrition | null
  request: {
    resident: number
    text: string
    desired: string
    category: string
    meal: string
    reason: string
    alternatives: number[]
  } | null
  quota: {
    diet: string
    label: string
    available: number
    note: string
  } | null
  gap_note: string | null
  video: string | null
  video_reason: string
}
