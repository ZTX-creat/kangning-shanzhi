# 膳知接口与状态契约

所有接口为本地演示 API。演示外壳的接口角色由请求体 `role` 模拟，不做真实身份认证；默认账号入口使用 `/auth/login` 颁发的本地演示 JWT，按账号角色与审核状态鉴权。

## 状态读取

`GET /api/state?role=elder&resident=1&date=YYYY-MM-DD&meal=lunch`

- `role`：`elder | family | care | kitchen | dietitian | admin`
- `date`：今天前 2 天至未来 7 天；缺省为明天
- `meal`：`breakfast | lunch | dinner`

角色化裁剪：

| 角色 | 可见档案 | 排序 | 看板/协同 | 模型/实验/审计 |
| --- | --- | --- | --- | --- |
| elder / family | 本人完整、他人最小化 | 本人 | 本人餐单/请求/家庭输入 | 本人推荐依据 |
| care | 全部临床档案 | 当前长者 | 未选餐、待确认、加菜、调整、特殊餐 | 只读模型/KPI |
| kitchen | 姓名+房号+质地+过敏原+饮食类型 | 无 | 加菜、调整、特殊餐标签、份数/库存 | 无临床反馈 |
| dietitian | 全部临床档案 | 当前长者 | 营养缺口、菜单覆盖、规则、视频 | 规则/KPI |
| admin | 全部 | 当前长者 | 全部 | 设置、实验、审计 |

> 内容中台另按角色裁剪：长者/家属只看已发布且未过期的文章；护理看已发布文章与当前长者的推送/阅读；营养师/管理员可看草稿、过期内容和审核队列；配餐端只有菜谱做法/质地，没有文章和居民内容历史。详见 `docs/content.md`。

`GET /api/health` 返回服务状态；`GET /api/experiment` 返回离线实验报告；`GET /credits/photos` 返回图片来源。

内容详情：

| 路径 | 参数 | 说明 |
| --- | --- | --- |
| `/content/article/{id}` | `role,resident` | 已审核文章正文、来源、审核/有效期、关联菜谱/视频；草稿仅营养师/管理员 |
| `/content/recipe/{id}` | `role,resident,date,meal` | 菜谱做法、食材、过敏原、质地变体；非配餐端返回该居民 `safety` |
| `/content/search` | `q,role,resident,date` | 跨知识/菜谱/视频搜索；配餐端返回空 |

## 核心类型（节选）

```ts
type Resident = {
  id: number; name: string; nickname: string; age: number; sex: string; room: string;
  care_unit: string; capability: 'autonomous' | 'assisted' | 'proxy';
  texture: 'regular' | 'soft' | 'minced' | 'pureed' | 'liquid' | 'nil';
  allergies: string[]; diet_orders: string[]; taboos: string[];
  chewing: number; swallowing: number; digestion: number; frailty: number; severity: number;
  tube_feeding: boolean; weight: number; height: number; meds: string[];
  outdoor_minutes: number; bowel: string; appetite: string; preferences: string[];
  family: { name: string; relation: string }; notes: string;
  capability_label?: string; texture_label?: string; diet_labels?: string[];
}

type Evaluation = {
  status: 'allowed' | 'modified' | 'quota' | 'excluded';
  texture: string | null; texture_label: string; texture_note: string;
  hard_reasons: { dimension: string; detail: string; hard: boolean }[];
  soft_reasons: { dimension: string; detail: string; hard: boolean }[];
  requires_quota: boolean; quota_diet: string | null;
  modification: { texture: string; texture_label: string; note: string; diet: string | null } | null;
}

type Order = {
  id: number; resident: number; name: string; room: string; care_unit: string;
  date: string; meal: string; items: { dish: number; texture: string; note: string }[];
  dishes: { dish: number; name: string; texture_label: string; note: string }[];
  source: 'elder' | 'care_escort' | 'care_proxy' | 'care_confirm' | 'family';
  status: 'pending' | 'confirmed' | 'cooking' | 'ready' | 'delivered' | 'cancelled';
  intent: { expressed_by: string; assisted_by: string; proxy_reason: string; note?: string };
  note: string; created_at: string; updated_at?: string;
}

type State = {
  today: string; now: string; role: string; date: string; meal: string;
  phase: { phase: 'open' | 'locked' | 'served'; cutoff_at: string; serve_at: string;
           minutes_left: number; minutes_to_serve: number };
  menu: { status: string; items: number[]; dishes: (Dish & { my?: Evaluation })[];
          coverage: Coverage; warnings: Warning[] };
  ranked: (Dish & { score: number; reason: string; contributions: Record<string, number>;
                    evaluation: Evaluation })[];
  model: { mode: string; name: string; events: number; cold: boolean; eligible: boolean;
           ranker: string; min_events: number; scope: string; candidates: number;
           excluded: number; safety_violations: number } | null;
  excluded: { dish: Dish; evaluation: Evaluation; alternatives: ...[] }[];
  order: Order | null; orders: Order[]; specials: Special[]; feedback: Feedback[];
  requests: AddDishRequest[]; adjustments: Adjustment[]; family_inputs: FamilyInput[];
  alerts: { total: number; overdue: number; urgent: number; units: UnitAlerts[];
            pending_orders: Order[] } | null;
  kpis: KPI | null; demand: Demand | null; settings: Settings | null;
  audit: AuditEntry[]; experiment: ExperimentReport | null;
  video_prompts: VideoPrompt[]; videos: Video[];
  content: {
    categories: ContentCategory[]; knowledge: ArticleSummary[]; recipes: RecipeSummary[];
    featured: number | null; favorites: ContentFavorite[]; history: ContentHistory[];
    assignments: ContentAssignment[]; review_queue: ArticleSummary[];
    sources: ContentSource[]; stats: ContentStats;
    import_policy?: { domains: string[]; max_bytes: number; note: string } | null;
  };
  assistant: { configured: boolean; base_url: string; model: string; has_key: boolean };
  care_messages_unread: number;
  quota_available: Record<string, number>; quotas: Quota[];
}
```

完整 `State` 以 `src/types.ts` 为准；后端 `service.build_state` 是唯一权威实现。

## 动作

所有 POST 使用 JSON，含 `{role, resident}`，成功返回 `{ok:true,...}`，失败返回 `{detail: 中文字符串或 {message,warnings}}`。

### 选餐与反馈

| 路径 | 字段 | 允许角色 | 说明 |
| --- | --- | --- | --- |
| `/order` | `date,meal,items[],textures?,note?,quota_confirm?,intent_note?` | elder, care, admin | 截止前新建/修改；半自主长者提交后为 `pending`，护理确认；代选档案禁止长者下单；代选记录意愿来源 |
| `/orders/{id}/confirm` | 无 | care, admin | 确认陪同选餐，`pending → confirmed`，来源 `care_confirm` |
| `/orders/{id}/cancel` | 无 | elder, care, admin | 仅 `pending/confirmed` 且截止前 |
| `/orders/{id}/advance` | `status:cooking|ready|delivered` | kitchen, admin | 按状态机推进 |
| `/feedback` | `order_id,dish,rating:-1|0|1,intake:0|25|50|75|100,reason?,note?` | elder, care, admin | 仅已送达；质地/温度/份量障碍不写入口味偏好 |

### 搜索、请求、调整

| 路径 | 字段 | 角色 | 说明 |
| --- | --- | --- | --- |
| `/search` | `text,date,meal` | elder,family,care,admin | 返回三档：直接可选 / 质地改良 / 加菜请求；营养搜索返回档案缺口与菜品翻译；会记录搜索并触发视频 |
| `/request` | `text,desired,category,date,meal,reason?,alternatives?,source?` | elder,family,care,admin | 创建加菜请求 |
| `/requests/{id}/reply` | `status:accepted|substituted|rejected,reply,alternative_dish?,alternative_date?,add_to_menu?` | kitchen,dietitian,admin | 必须给有理由的回复；替代可追加菜单 |
| `/adjustment` | `order_id,items[],textures?,reason` | care,dietitian,admin | 仅截止后且订单未开始制作；计算库存/排程影响 |
| `/adjustments/{id}/decide` | `status:accepted|rejected,reply` | kitchen,admin | 接受后替换餐单 |

### 档案、家属、配额

| 路径 | 字段 | 角色 | 说明 |
| --- | --- | --- | --- |
| `/profile` | 八维字段、过敏原、治疗饮食、禁忌、用药、活动、体重等 | care,dietitian,admin | 服务端派生质地/管饲；取消安全冲突的未备餐订单并返回 `cancelled` |
| `/preferences` | `preferences[]` | elder,care,dietitian,admin | 长者自改口味标签 |
| `/family-input` | `text,tags?,author?,relation?` | family,care,admin | 家属提交，默认进入护理审核 |
| `/family-input/{id}/review` | `status:accepted|rejected` | care,dietitian,admin | 接受后并入偏好标签 |
| `/quota` | `diet,note?,date?` | care,dietitian,admin | 在营养师预设周上限内授予一次弹性配额 |

### 菜单、特殊餐、协同

| 路径 | 字段 | 角色 | 说明 |
| --- | --- | --- | --- |
| `/menu/preview` | `date,meal,items[]` | kitchen,dietitian,admin | 返回适配计数、覆盖、警告、发布 token |
| `/menu/publish` | 预览字段 + `token,acknowledge,override_reason` | kitchen,dietitian,admin | 高风险警告需确认+填写放行理由并审计；token 过期拒绝 |
| `/menu/suggest` | `date,meal` | kitchen,dietitian,admin | 安全覆盖优先的贪心配餐建议 |
| `/special` | `date,meal,diet,texture,items[],note` | care,dietitian,admin | 独立特殊餐医嘱；同餐已有特殊餐拒绝 |
| `/specials/{id}/advance` | `status:cooking|ready|checked|delivered` | kitchen,admin | `ready` 后必须扫码核对才能 checked/delivered |
| `/specials/{id}/check` | `code` | kitchen,admin | 双标签核对；错误码返回 409 并持久化差错审计 |
| `/outreach` | `date,meal,status:contacted|refused|ill|forgot|skip,note` | care,admin | 未选餐联系记录 |
| `/video` | `video,action:play|complete|dismiss,trigger?` | elder,family,care,admin | 记录观看/完成 |
| `/video/push` | `video,trigger?,note?` | care,dietitian,admin | 护理/营养师推送小课堂 |

### 治理

| 路径 | 字段 | 角色 | 说明 |
| --- | --- | --- | --- |
| `/rules` | `kind,from_dish,to_dish,nutrient,rationale` | dietitian,admin | 新建替代规则（草稿） |
| `/rules/{id}` | `status:approved|disabled` | dietitian,admin | 审核上线/停用 |
| `/notes` | `date,meal,text` | elder,family,care,dietitian,admin | 营养缺口备注；厨房端只读可见 |
| `/notes/{id}/done` | 无 | care,dietitian,admin | 完成备注 |
| `/settings` | `model?,quota?,menu?` | admin | 模型排序器、最小证据、配额上限、菜单参数 |

### 健康内容（v1.1.0）

| 路径 | 字段 | 角色 | 说明 |
| --- | --- | --- | --- |
| `/content/favorite` | `kind:article|dish|video,content_id,active` | elder,family,care,dietitian,admin | 收藏/取消；菜品同步旧收藏表；配餐端禁用 |
| `/content/view` | `kind,content_id,action:view|read|complete` | elder,family,care,dietitian,admin | 浏览/阅读历史；命中待读推送时标记已读 |
| `/content/assign` | `kind:article|video,content_id,note` | care,dietitian,admin | 推送已发布内容；草稿不可推送 |
| `/content/assignments/{id}/status` | `status:assigned|read|completed|dismissed` | elder,family,care,dietitian,admin | 更新阅读状态；个人只能改自己的 |
| `/content/article/{id}/review` | `status:published|draft|expired` | dietitian,admin | 审核发布、转草稿、下线；写审计 |
| `/content/import-url` | `url,category` | dietitian,admin | 仅官方 HTTPS 白名单；抓取摘要/摘录生成 draft；重复链接返回 existing |

**不提供** `/content/medication`、`/content/interaction`、条码或用药查询接口。

### AI 助手与私密关怀（v1.2.0）

| 路径 | 字段 | 角色 | 说明 |
| --- | --- | --- | --- |
| `/assistant/chat` | `message,date?,meal` | elder,family,care,dietitian,admin | DeepSeek/降级回答；带 citations、safety、mode、history；配餐端 403 |
| `/assistant/history` | `role,resident` | elder,family,care,dietitian,admin | 最近 30 条，按 resident+role 隔离 |
| `/assistant/clear` | `role,resident` | elder,family,care,dietitian,admin | 只清空该角色与长者的对话 |
| `/assistant/feedback` | `message_id,value:up|down` | elder,family,care,dietitian,admin | 回答反馈 |
| `/care-messages` | `role,resident` | elder,family,care,admin | 私密留言；读取即标记已读；配餐/营养师 403 |
| `/care-messages` POST | `text` | elder,family,care,admin | 最多 300 字 |

AI 回答不直接替用户下单或修改医嘱/档案；写操作必须经过核对—确认—回查流程（AI 7.0，见下文）且不能放宽过敏/吞咽/宗教/治疗饮食硬约束；急症、用药、提示注入由服务端规则拦截。

### 账号与日常膳食（v2.0.0）

默认 `SHANZHI_ACCOUNT_PORTAL=1` 时，服务只保留 `/api/health`、`/api/account/*` 与账号模块接口；本节之前的 `/api/state` 与 `/api/*` 动作接口以及 `/api/daily` 只属于 `SHANZHI_ACCOUNT_PORTAL=0` 的演示外壳。

| 路径前缀 | 鉴权与说明 |
| --- | --- |
| `/auth/login`、`/auth/me` | 账号密码登录返回 JWT；调用方在 `Authorization: Bearer <token>` 中携带 |
| `/supplier/register`、`/nutrition/register` | 机构入驻 / 营养师注册申请；提交后为待审核状态 |
| `/supplier/*` | 机构资料、菜品、每日菜单、订单与统计；审核通过后才能经营业务 |
| `/nutrition/*` | 服务对象、健康补充审核、菜单评估、菜品核对、服务授权与内容维护 |
| `/admin/*` | 账号列表、角色调整、启停与密码重置 |
| `/governance/*` | 平台概览与内容治理 |
| `/personal/*` | 居家推荐、计划、实际记录与当日摄入；按 `elder_id` 校验本人/已授权家属 |
| `/dining/*` | 机构供餐、家属账户与绑定、健康补充、机构目录与履约 |
| `/family/*`、`/institutions/*` | 家属连接/邀请、机构绑定申请与目录 |
| `/api/account/*` | 问膳知、私密留言、心愿、居家课程、护理看板与交付核对 |
| `/api/daily*` | 仅演示外壳可用：居家首页汇总、计划/订单/记录、社区/送餐供货与取餐码 |

`/api/daily` 的计划、订单、记录分表保存，变更携带 `revision` 做并发检查，冲突返回 `409`；`POST /api/daily/supply` 需要 `role=kitchen`，取餐时必须核对取餐码。账号与授权细节以 `backend/accounts/`、`backend/daily.py` 与 `tests/test_daily.py` 为准。

### 推荐理由与整餐营养分析（2026-12-15）

- `GET /dining/menus/{elder_id}?menu_date=` 的菜品增加 `recommended` 与 `reasons`：`recommended` 标记当前档案安全候选内排序前 3 名，`reasons` 最多返回 2 条可读理由，无理由时回退为“已按档案筛选，综合排序靠前”；
- `GET /nutrition/assessment/{profile_id}?menu_date=` 新增 `analysis`：`targets` 为能量、蛋白质、钠的每日目标，`rows` 按 `source`（`actual | order | plan`）和餐次给出 `foods`、`warnings`、`totals`（能量、蛋白质、脂肪、碳水、钠）；任一条目缺少某营养字段时该组该字段返回 `null`；存在待核实健康补充时返回提示并暂缓候选推荐；
- 「全部功能」分组 / 搜索为前端 `src/views/FeatureIndex.vue`，不新增后端接口。

### 长辈模式、三级家属授权与并发（2026-12-16）

| 能力 | 接口 / 规则 |
| --- | --- |
| 显示模式 | `GET /dining/people` 返回当前档案的 `display`（`standard` / `senior` / `null`）；`PUT /family/display/{pid}` 接受 `{mode}`，仅本人或具有 `manage` 权限的已关联家属可设置；长辈模式的一餐一屏选餐在 `MealDeck.vue` 完成，不改变安全过滤与每日目标 |
| 家属三级权限 | `FamilyScope`（`view` 日常关注 / `manage` 辅助管理 / `order` 代为选餐）；`PUT /family/scope/{fid}/{pid}` 仅长者本人可调整；`ensure_person(..., access)` 在服务端按级别强制校验；`GET /family/connections` 返回 `level`；`GET /family/activity/{pid}` 返回家人协助记录 |
| 邀请与同意 | `PUT /family/invitations/{id}` 接受 `{approve, level}`；同意时若尚无关联，建立 `FamilyLink` 并将所选 `level` 写入 `FamilyScope`；`GET /family/messages` 返回 `can_decide`，本人可拒绝或忽略 |
| 并发校验 | `POST /dining/orders/{elder_id}` 与 `PUT /personal/plans/{profile_id}` 接受 `expected_revision`；当前 revision 来自订单 `revision`（`submitted_at`）或计划 `revision`（`updated_at`），不一致返回 `409`；餐饮写入使用数据库锁串行提交 |
| 退餐边界 | 特殊餐或暂停供餐（`hold`）的订单不可直接取消，返回 `409` 并提示联系护理；`GET /dining/orders/{elder_id}` 返回 `family_name`、`special`、`care_meal`、`hold` 与履约信息 |
| 快速记录 | 饮食记录条目允许 `servings=0`（没有吃）；摄入与营养分析忽略 0 份条目；`analysis` 中备注以「快速估算」「按口述估算」「图片或手动输入」开头的实际饮食行会标记 `estimated=true` |

### 问膳知工具、工作助手与价格校验（2026-12-16）

| 能力 | 接口 / 规则 |
| --- | --- |
| 账号端问答 | `POST /api/account/ask` 对普通生活问题返回独立 `topic=life` 回答，不与餐食安全上下文混用；含餐食/健康/订餐词的问题仍走原安全上下文，存在待核实健康说明时仍可被拦截 |
| 口味与任务 | `GET/PUT /api/account/companion/notes/{person}`：`enabled`、`preferences`、`temporary`、`until`、`family_first`、`desktop`、`tasks`；保存带 `revision`，旧 revision 返回 409；口味字段拒绝过敏/禁忌/医嘱等词；桌面提醒仅本人、Windows 且本机请求可开启 |
| 拍照识别 | `POST /api/account/companion/photo/{person}`，`kind` 为 `food | label | menu | notice`，`image` 为压缩 JPEG 的 base64，`local` 选择本机或外部识别；本地食材需要 `models/` 模型（不随仓库）；返回文字，不写业务库；模型/OCR 不可用返回 503 |
| 营养师咨询与协助 | `GET/POST /api/account/companion/requests/{person}`（`POST` 需要 `manage` 权限）、`GET /api/account/companion/inbox`（营养师授权范围）、`PUT /api/account/companion/inbox/{rid}`（已有回复返回 409）、`GET/PUT /api/account/companion/family/{person}[/{mid}]`（用餐协助记录） |
| 工作助手 | `POST /api/account/companion/brief`，`role` 为 `admin | supplier | nutrition`，可选 `profile`、`day`、`question`；先返回当前权限范围的实时统计 `facts`，有 `question` 时才调用 DeepSeek 生成只基于统计的建议，不执行写操作 |
| 订单金额与机构校验 | `POST /dining/orders/{elder_id}` 新增 `expected_cents` 与 `expected_institution`；与当前菜品总价或供餐机构不一致时返回 409；`GET /dining/orders/{elder_id}` 增加 `serve_at` |
| 记录防覆盖 | `PUT /personal/records/{profile_id}` 新增 `create_only`；已有同餐记录时返回 409，原记录保留；页面按餐次查询后再保存 |

### AI 7.0 核对、办理与回查（2026-12-17）

| 能力 | 接口 / 规则 |
| --- | --- |
| 餐食核对与办理 | `POST /dining/assistant/{elder_id}`，请求 `day`、`meal`、`action`（`订餐 | 改餐 | 退餐`）、`dishes`、`revision`、`confirmation`；未带确认凭据时只重建当前菜单/订单/限制/价格/地点并返回 `confirmation`（约 180 秒有效）与核对结果；带凭据时校验签名、过期、revision、本人/授权身份，与订单提交/取消共用写锁，执行后回查；特殊餐、暂停供应、已锁定/开始配餐、机构变更和并发修改均拒绝或用回查确认 |
| 问法候选 | `POST /api/account/companion/interpret/{person}` 只读；未配置 DeepSeek 或命中安全前置检查时返回空建议；最多返回 5 个允许列表内短语，不返回确认动作、不执行操作 |
| 多事项与批量 | 批量订餐前端逐餐调用核对/确认接口，保留已有安排、按日预算、逐餐处理部分成功/失败；任一结果不确定时只允许回查，不自动重试。多事项入口先拆分并选择办理项，不预先提交 |
| 计划与记录修订 | `POST/PUT /personal/plans` 已有 `expected_revision`；`DELETE /personal/plans/{profile_id}/{plan_id}?expected_revision=` 与 `DELETE /personal/records/{profile_id}/{record_id}?expected_revision=` 同样校验；`GET /personal/records` 返回 `id`、`revision` 和餐次；`PUT /personal/records` 支持 `expected_revision` 与 `create_only` |
| 机构留言 | `POST /api/account/letters/{pid}/{channel}?family=` 在写锁内校验可选的 `expected_institution`；与当前所属机构不一致返回 409，避免把申请发给错误机构 |
| 页面助手 | 前端本地能力，无新增后端接口；只读取当前页面、滚动、聚焦安全按钮/本地导航和填写允许字段；敏感提交仍需本人操作 |
| 其他办理 | 提醒、口味记忆、收藏/点赞、家属授权、营养师授权、绑定申请、服务咨询等沿用各自既有接口；AI 层先核对、由本人确认后再调用，删除/取消同样回查 |

## 餐次与截止

| 餐次 | 供餐 | 截止 |
| --- | --- | --- |
| 早餐 | 07:30 | 前一天 21:00 |
| 午餐 | 11:30 | 当天 09:00 |
| 晚餐 | 17:30 | 当天 13:30 |

截止前可直接改单；截止后只能由护理发起调整。配餐端推进状态与特殊餐核对不受截止限制，但必须在供餐流程内。

## 安全判定顺序

1. 数据完整性（档案/菜品缺字段→排除）；
2. 管饲/特殊餐冲突；
3. 过敏原交集；
4. 民族/宗教/个人禁忌；
5. 质地等级与物理风险（骨刺、粗纤维、混合质地、粘稠）；
6. 咀嚼/吞咽/消化限制；
7. 治疗饮食（`avoid` 可为硬约束或弹性配额；`caution` 为改良）；
8. 弹性配额可用性；
9. 以上全部通过后，才进入协同排序。

任何一步失败都返回 `excluded`；排序层只接受 `allowed/modified`，并防御性丢弃越界候选（计入 `safety_violations`）。

## 错误码

- `403`：角色无权或代选/家属范围限制
- `404`：长者/订单/规则/视频不存在
- `409`：状态冲突（截止、已备餐、特殊餐重复、警告放行、配额用完、标签不匹配）
- `422`：字段格式/长度/日期范围错误

## 演示边界

演示角色切换不是认证；账号端 JWT、密码与权限是本地演示实现，默认密钥和演示密码必须替换；数据为示例；视频为本地分镜；没有真实消息、支付、医疗设备或生产审计。上线前须完成真实授权、机构数据治理、临床验证与安全评审。
