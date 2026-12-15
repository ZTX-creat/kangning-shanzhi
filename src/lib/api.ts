import type {
  ArticleDetail, AssistantMessage, AssistantResponse, CareMessage, Context,
  ExperimentReport, RecipeDetail, SearchResult, State,
} from '../types'

export class ApiError extends Error {
  status: number
  detail: unknown
  constructor(status: number, detail: unknown) {
    const message = typeof detail === 'string'
      ? detail
      : (detail as { message?: string })?.message || '服务暂时不可用'
    super(message)
    this.status = status
    this.detail = detail
  }
}

export async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response
  try {
    response = await fetch(`/api${path}`, { cache: 'no-store', ...init })
  } catch {
    throw new ApiError(0, '暂时无法连接膳食服务，请检查后端是否启动')
  }
  const text = await response.text()
  let payload: unknown = null
  if (text) {
    try { payload = JSON.parse(text) } catch { payload = text }
  }
  if (!response.ok) {
    const detail = (payload as { detail?: unknown })?.detail ?? payload
    throw new ApiError(response.status, detail)
  }
  return payload as T
}

export function getState(context: Context): Promise<State> {
  const query = new URLSearchParams({
    role: context.role,
    resident: String(context.resident),
    date: context.date,
    meal: context.meal,
  })
  return request<State>(`/state?${query.toString()}`)
}

export function postAction<T = Record<string, unknown>>(
  path: string,
  body: Record<string, unknown>,
): Promise<T> {
  return request<T>(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
}

export function postSearch(text: string, context: Context): Promise<SearchResult> {
  return postAction<SearchResult>('/search', {
    role: context.role,
    resident: context.resident,
    date: context.date,
    meal: context.meal,
    text,
  })
}

export function getExperiment(): Promise<ExperimentReport> {
  return request<ExperimentReport>('/experiment')
}

export function getArticle(articleId: number, context: Context): Promise<ArticleDetail> {
  const query = new URLSearchParams({
    role: context.role, resident: String(context.resident),
  })
  return request<ArticleDetail>(`/content/article/${articleId}?${query.toString()}`)
}

export function getRecipe(dishId: number, context: Context): Promise<RecipeDetail> {
  const query = new URLSearchParams({
    role: context.role, resident: String(context.resident),
    date: context.date, meal: context.meal,
  })
  return request<RecipeDetail>(`/content/recipe/${dishId}?${query.toString()}`)
}

export function searchContent(
  text: string,
  context: Context,
): Promise<{ query: string; articles: any[]; recipes: any[]; videos: any[] }> {
  const query = new URLSearchParams({
    q: text, role: context.role, resident: String(context.resident), date: context.date,
  })
  return request(`/content/search?${query.toString()}`)
}

export function getAssistantHistory(
  context: Context,
): Promise<{ messages: AssistantMessage[]; configured: boolean; model: string }> {
  const query = new URLSearchParams({
    role: context.role, resident: String(context.resident),
  })
  return request(`/assistant/history?${query.toString()}`)
}

export function sendAssistant(context: Context, message: string): Promise<AssistantResponse> {
  return postAction<AssistantResponse>('/assistant/chat', {
    role: context.role, resident: context.resident,
    date: context.date, meal: context.meal, message,
  })
}

export function clearAssistant(context: Context): Promise<{ ok: boolean }> {
  return postAction('/assistant/clear', {
    role: context.role, resident: context.resident,
  })
}

export function getCareMessages(
  context: Context,
): Promise<{ messages: CareMessage[]; unread: number; notice: string }> {
  const query = new URLSearchParams({
    role: context.role, resident: String(context.resident),
  })
  return request(`/care-messages?${query.toString()}`)
}

export function sendCareMessage(
  context: Context, text: string,
): Promise<{ ok: boolean; message: CareMessage }> {
  return postAction('/care-messages', {
    role: context.role, resident: context.resident, text,
  })
}

export function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message
  if (error instanceof Error && error.message) return error.message
  return '操作失败，请稍后重试'
}
