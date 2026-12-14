# 健康知识、菜谱与内容治理

本模块借鉴 [HealthGuard](https://github.com/yihaoBeta/HealthGuard) 的信息架构：健康知识、养生菜谱、收藏/历史。它是 2017 年的 Android 健康资讯 App，使用 MVP/Retrofit/RxJava/GreenDao 与天狗云 API；本项目**没有复用其代码、图片或数据**，只采用“分类内容 + 收藏/历史”的产品思路，并按养老机构场景增加了审核、来源、有效期、角色隔离与菜谱安全校验。

> 本项目**不提供药品速查**：没有药品库、条码扫描、居民用药查询或食物-药物相互作用判断。护理档案中的用药字段仍只作内部记录与营养风险提示。

## 1. 内容模型

### 文章 `knowledge_articles`

- `title / summary / blocks`：标题、摘要、结构化正文（段落、标题、列表、提示）；
- `category / tags`：营养基础、咀嚼吞咽、慢病饮食、食品安全、照护技巧、心理与活动；
- `source / reviewer / reviewed_at / expires_at`：来源、审核人、审核时间、有效期；
- `status`：`published`（已发布）、`draft`（草稿）、`expired`（过期/下线）；
- `related_dishes / related_video`：关联菜谱和饮食小课堂；
- `art / tone / read_minutes`：界面图标、色调、预计阅读时间；
- `disclaimer`：科普免责声明。

### 菜谱

菜谱不另建一份重复菜品数据，而是在现有 `CATALOG` 上增加：

- 做法步骤、准备时间、份量；
- 食材、过敏原、营养估算；
- 质地变体（普食/软食/细碎/糊化及 IDDSI 等级）；
- 按居民档案实时计算的 `safety`（复用 `safety.evaluate_dish`）；
- 是否在本餐菜单内、加菜请求入口。

### 收藏 / 历史 / 推送

- `content_favorites`：居民、类型（`article/dish/video`）、内容 ID；菜品收藏同步旧 `favorites`，兼容推荐事件；
- `content_history`：浏览、阅读、完成；
- `content_assignments`：护理/营养师推送文章或视频，状态 `assigned/read/completed/dismissed`；
- `content_sources`：来源名称、URL、许可、出版方、备注。

## 2. 谁能看到什么

| 角色 | 文章 | 菜谱 | 收藏/历史/推送 | 内容治理 |
|---|---|---|---|---|
| 长者 / 家属 | 仅已发布且未过期 | 全部 + 本人安全校验 | 仅本人 | 无 |
| 护理 | 已发布且未过期 | 全部 + 当前长者校验 | 当前长者 | 推送、查看阅读状态 |
| 配餐 | 无 | 做法/质地只读，无临床校验 | 无 | 无 |
| 营养师 | 全部（含草稿/过期） | 全部 + 当前长者校验 | 当前长者 | 审核、发布、下线 |
| 管理员 | 全部 | 全部 | 当前长者 | 审核、来源、统计、审计 |

老人端只显示 `published` 且未过期文章；草稿和过期内容只对营养师/管理员可见。菜谱的 `safety` 不会返回给配餐端。

## 3. 审核与来源

- 新文章默认 `draft`，营养师/管理员审核后才能 `published`；
- 发布时设置 `reviewed_at` 和有效期；过期后自动对老人/护理隐藏；
- 来源须登记名称、出版方、许可和备注；演示文章为原创改写，不复制外部全文；
- 所有文章带“非临床建议”声明；涉及疾病、吞咽、肾病等内容必须由机构专业人员复核；
- 推送只允许已发布文章/视频，推送与阅读状态写入审计日志。

### 官方链接导入（A1）

管理端/营养师在「内容库」粘贴官方链接后，系统只抓取标题、摘要和短摘录，生成 `draft`，不会直接给老人看。

- 只允许 HTTPS，域名白名单：`nhc.gov.cn`、`cnsoc.org`、`chinacdc.cn`、`cncaprc.gov.cn`、`lndx.edu.cn`（含子域名）；
- 解析到内网/回环/保留地址的链接直接拒绝，防 SSRF；
- 只保存摘要/短摘录 + 原文链接，不复制全文；页面过大、非 HTML、重定向过多会拒绝；
- 同一 canonical URL 重复导入会返回已有文章，不重复建草稿；
- 导入内容标记为“官方来源/摘要导入”，必须审核后才能发布；
- 文章详情显示“阅读官方原文”，原文链接只做外链，不嵌入未知页面。

> 如果提示“解析到非公网地址”，通常是本机 DNS/加速器把官方域名映射到了保留地址。请在正常网络或配置可信公共 DNS 后重试；不要为了导入而关闭 SSRF 校验。

![管理端 · 官方链接导入](screenshots/content-import.jpg)

## 4. API

```text
GET  /api/content/article/{id}?role=&resident=
GET  /api/content/recipe/{id}?role=&resident=&date=&meal=
GET  /api/content/search?q=&role=&resident=&date=
POST /api/content/favorite        {role,resident,kind,content_id,active}
POST /api/content/view            {role,resident,kind,content_id,action}
POST /api/content/assign          {role,resident,kind,content_id,note}
POST /api/content/assignments/{id}/status  {role,resident,status}
POST /api/content/article/{id}/review      {role,resident,status}
POST /api/content/import-url               {role,resident,url,category}
```

`/api/state` 增加 `content` 字段，但只返回文章摘要、菜谱摘要、收藏/历史/推送摘要；正文和做法通过详情接口懒加载。

## 5. 测试

`tests/test_content.py` 覆盖：

- 角色可见性、草稿/过期隐藏；
- 文章详情、来源、无药品字段；
- 菜谱安全校验与配餐端无临床字段；
- 收藏/历史/阅读回写推送；
- 护理推送、草稿不可推送、营养师审核发布；
- 官方域名/SSRF 拦截、导入草稿、重复链接、发布后可见；
- 配餐端权限、内容搜索范围。

运行：

```bash
python -B -m unittest tests.test_content -v
```

## 6. 边界

- 文章和菜谱是健康教育/演示内容，不是临床处方；
- 菜谱营养值、过敏原、质地等级需机构复核；
- 内容只代表演示数据，不宣称健康效果；
- 不包含药品查询、用药建议、条码或药物-食物相互作用；
- 外部内容接入前必须确认许可、来源和审核人。
- 官方链接导入不是通用爬虫：不绕过登录/付费墙，不自动发布，不复制全文；正式上线前需由法务/机构确认转载与引用范围。
