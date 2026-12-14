# 第三方素材与参考说明

本项目代码采用 [MIT License](LICENSE)。以下素材/参考不适用 MIT 许可证，请分别遵守原始许可。

## 菜品照片

`public/dishes/1-24.webp` 来自 Wikimedia Commons 与 [Anduin2017/HowToCook](https://github.com/Anduin2017/HowToCook)。`public/dishes/25-29.webp` 是这 24 张照片中同类菜品的裁切/调色派生图，仅作演示外观示意。

具体原图、作者、许可证与派生关系见 [docs/photos.md](docs/photos.md)。再分发时请保留原许可与署名；原作者未参与本系统的膳食建议。

## 饮食小课堂

`backend/content.py` 中的分镜、字幕与插图由本项目生成，不包含第三方视频文件。生产接入国家卫健委老龄健康司等权威视频或院内实拍时，须另行取得授权并替换 `video.url`，不得用演示分镜冒充官方内容。

## 健康知识与菜谱文本

`backend/health_content.py` 中的文章为演示科普改写，不是外部文章全文；来源、发布方、许可和审核提示随文章存储，可在管理端查看。菜谱做法、营养和质地变体是演示数据，出餐前需机构营养师/护理复核。

[HealthGuard](https://github.com/yihaoBeta/HealthGuard) 仅作为“健康知识/养生菜谱/收藏”信息架构参考，其仓库未声明许可证；本项目未复制其代码、截图、图片或天狗云数据，也未采用其药品速查模块。

[elderdiet-app](https://github.com/dreamingwill/elderdiet-app) 仅作为 AI 对话、档案上下文和私密家庭关怀的产品思路参考，其仓库未声明许可证；本项目未复制其 Java/Expo 代码、图片或数据，也未采用公开分享墙、点赞排行或 LLM 直接生成整份膳食计划。

## Food.com 数据

Food.com 交互与菜谱数据**不随仓库分发**。离线实验脚本只读取用户本地提供的 CSV，用于模型比较；使用前请遵守 Food.com/Kaggle 的数据条款。报告只保留聚合指标，不包含用户 ID 或评论。

## 算法与标准参考

ALS/BPR/NCF 的公式与评测口径参考公开论文、[implicit](https://github.com/benfred/implicit) 和 [Microsoft Recommenders](https://github.com/microsoft/recommenders) 的公开实现思路；本项目使用 NumPy/SciPy 独立实现，未复制其代码。

吞咽质地等级参考 [IDDSI](https://iddsi.org/) 的公开框架；本项目不是 IDDSI 官方产品，质地等级需机构按标准验证。

更多开源项目与采用边界见 [docs/references.md](docs/references.md)。

## 运行时依赖

FastAPI（MIT）、Vue（MIT）、Vite（MIT）、lucide（ISC）等依赖的许可证以各自发行包为准。
