"""HealthGuard-inspired content hub: reviewed knowledge articles + recipe encyclopedia.

HealthGuard is an Android health-info app (knowledge / recipes / drug lookup).
This module deliberately keeps only the first two content types and adds the
safety/governance rules the original demo lacks: review status, sources,
expiry, role visibility, and no medication lookup of any kind.
"""
from __future__ import annotations

from datetime import date as Date
from typing import Any

from .domain import CATALOG, TEXTURES, today

CONTENT_CATEGORIES: list[dict[str, Any]] = [
    {"id": "nutrition", "label": "营养基础", "desc": "蛋白质、钙、维生素与一餐搭配", "tone": "green", "art": "bowl"},
    {"id": "texture", "label": "咀嚼与吞咽", "desc": "软食、细碎、糊化与进食安全", "tone": "amber", "art": "spoon"},
    {"id": "chronic", "label": "慢病饮食", "desc": "糖尿病、高血压、痛风与肾病", "tone": "blue", "art": "heart"},
    {"id": "safety", "label": "食品安全", "desc": "温度、剩菜、打包与交叉污染", "tone": "coral", "art": "shield"},
    {"id": "care", "label": "照护技巧", "desc": "食欲、认知障碍与进食环境", "tone": "purple", "art": "hands"},
    {"id": "mind", "label": "心理与活动", "desc": "睡眠、活动与情绪支持", "tone": "green", "art": "sun"},
]
CATEGORY_BY_ID = {item["id"]: item for item in CONTENT_CATEGORIES}

CONTENT_SOURCES: list[dict[str, Any]] = [
    {
        "id": "dietary_guide",
        "name": "中国居民膳食指南（2022）",
        "url": "https://www.cnsoc.org/",
        "license": "公开指南，本文改写为机构科普",
        "publisher": "中国营养学会",
        "note": "原则性建议；具体份量由机构营养师按个体调整。",
    },
    {
        "id": "nhc",
        "name": "国家卫健委老龄健康司老年健康教育系列",
        "url": "http://www.nhc.gov.cn/",
        "license": "公开健康教育资料，本文改写为演示科普",
        "publisher": "国家卫生健康委员会",
        "note": "用于科普框架；本仓库不复制原视频或原文。",
    },
    {
        "id": "iddsi",
        "name": "IDDSI 吞咽障碍饮食标准框架",
        "url": "https://iddsi.org/",
        "license": "公开标准框架，本项目为独立解读",
        "publisher": "International Dysphagia Diet Standardisation Initiative",
        "note": "本院质地等级需由护理/营养师按 IDDSI 现场验证。",
    },
    {
        "id": "institution",
        "name": "康宁颐养院营养科/护理部（演示内容）",
        "url": "",
        "license": "本项目原创演示文本",
        "publisher": "康宁颐养院",
        "note": "演示数据，不是真实机构制度或临床建议。",
    },
    {
        "id": "food_safety",
        "name": "餐饮服务食品安全操作规范（演示引用）",
        "url": "https://www.samr.gov.cn/",
        "license": "公开规范，本文提炼为演示要点",
        "publisher": "市场监管总局",
        "note": "具体留样、温度和消毒要求以机构制度与当地监管为准。",
    },
]
SOURCE_BY_ID = {item["id"]: item for item in CONTENT_SOURCES}


def _p(text: str) -> dict[str, Any]:
    return {"type": "p", "text": text}


def _h(text: str) -> dict[str, Any]:
    return {"type": "h", "text": text}


def _list(*items: str) -> dict[str, Any]:
    return {"type": "list", "items": list(items)}


def _note(text: str) -> dict[str, Any]:
    return {"type": "note", "text": text}


def _article(
    key: int, title: str, summary: str, category: str, tags: list[str], art: str,
    tone: str, minutes: int, source: str, reviewer: str, status: str,
    blocks: list[dict[str, Any]], *, related_dishes: list[int] | None = None,
    related_video: str = "", featured: bool = False, days_ago: int = 30,
) -> dict[str, Any]:
    return {
        "id": key, "title": title, "summary": summary, "category": category,
        "tags": tags, "art": art, "tone": tone, "read_minutes": minutes,
        "source": source, "reviewer": reviewer, "status": status,
        "blocks": blocks, "related_dishes": related_dishes or [],
        "related_video": related_video, "featured": featured, "days_ago": days_ago,
        "disclaimer": "本文为康养科普与演示内容，不替代医生、营养师或护理人员的个体化评估。",
    }


ARTICLES: list[dict[str, Any]] = [
    _article(
        1, "老年人一餐怎么搭配，才不白吃", "一餐里同时有主食、优质蛋白和蔬菜，比只喝粥更稳。",
        "nutrition", ["一餐搭配", "蛋白质", "蔬菜"], "bowl", "green", 4, "dietary_guide",
        "营养师 陈静", "published", [
            _p("很多老人一餐只有一碗粥加一点咸菜，热量和蛋白质都不够。时间久了，肌肉和抵抗力都会下降。"),
            _h("记住三个格子"),
            _list("主食：米饭、面条、粥、薯类，按咀嚼能力做软。",
                  "优质蛋白：鱼、蛋、禽肉、豆腐、奶，每餐至少一种。",
                  "蔬菜：煮软的绿叶菜、瓜茄类，颜色尽量多一点。"),
            _p("如果一餐吃不下太多，可以把三餐改成少量多餐，但每一小餐仍尽量带上一点蛋白质。"),
            _note("吞咽或咀嚼受限时，质地改良比“少吃”更重要；请让护理确认等级。"),
        ], related_dishes=[1, 18, 21, 14], related_video="protein-enough", featured=True,
    ),
    _article(
        2, "蛋白质：上了年纪更要每餐吃一点", "按体重粗略估算，再把鱼、蛋、豆腐分到三餐。",
        "nutrition", ["蛋白质", "肌少症", "虚弱"], "protein", "blue", 4, "dietary_guide",
        "营养师 陈静", "published", [
            _p("年纪大了，蛋白质不是“少吃点”，而是要吃够并分到三餐。一次吃很多、另外两餐不吃，利用效率反而差。"),
            _h("怎么估"),
            _p("大致按每公斤体重 1.0–1.2 克蛋白质安排，具体要结合肾功能和医生意见。60 公斤的老人，一天大约 60–72 克。"),
            _list("早餐：鸡蛋羹或牛奶。", "午餐：清蒸鱼、香菇鸡或豆腐。", "晚餐：鱼丸、蒸蛋或软烂的肉末。"),
            _note("肾功能不全、痛风急性期或正在住院的老人，蛋白质目标要由医生/营养师单独制定。"),
        ], related_dishes=[1, 2, 18, 21, 27], related_video="protein-enough",
    ),
    _article(
        3, "补钙：牛奶、豆腐和芝麻酱怎么选", "骨头汤里的钙很少，真正有用的是奶、豆制品和带骨小鱼。",
        "nutrition", ["钙", "骨质疏松", "奶制品"], "calcium", "amber", 3, "dietary_guide",
        "营养师 陈静", "published", [
            _p("骨头汤看起来白，其实钙并不多。补钙更可靠的来源是奶类、豆腐、豆干、芝麻酱和带骨小鱼。"),
            _list("每天一到两份奶或酸奶；乳糖不耐受可选无乳糖奶。",
                  "豆腐、豆干换着吃；内酯豆腐钙较少，卤水/石膏豆腐更好。",
                  "芝麻酱少量拌菜，能量高，注意份量。"),
            _p("维生素 D 帮助钙吸收，天气允许时每天户外活动一会儿；具体补充剂请咨询医生。"),
            _note("肾结石、肾功能异常或正在服用特殊药物者，补钙方案需个体化。"),
        ], related_dishes=[7, 19, 21, 24], related_video="vitamin-in-meal",
    ),
    _article(
        4, "维生素D：晒一会儿太阳，再吃一口鱼", "老年人皮肤合成能力下降，食物来源又少，维D缺口很常见。",
        "nutrition", ["维生素D", "晒太阳", "鱼类"], "sun", "amber", 3, "nhc",
        "营养师 陈静", "published", [
            _p("维生素D主要靠阳光合成，食物里含量高的不多。机构老人户外活动少，是缺乏的高风险人群。"),
            _list("天气允许时，避开正午暴晒，晒手臂和脸 10–20 分钟。",
                  "餐桌上安排清蒸鱼、鳕鱼、蛋黄等。",
                  "行动不便的老人可推轮椅到户外或窗边，注意保暖和防晒。"),
            _p("是否需要补充剂、补多少，应由医生根据化验和用药决定，不要自行长期大剂量服用。"),
            _note("鱼类过敏的老人不要用鱼补；可用蛋黄、强化食品，并请医生评估。"),
        ], related_dishes=[1, 18, 29], related_video="vitamin-in-meal", featured=True,
    ),
    _article(
        5, "便秘别只吃香蕉：纤维、水和活动一起做", "把绿叶菜煮软、主食换一点粗粮，再提醒分次喝水。",
        "nutrition", ["便秘", "膳食纤维", "饮水"], "fiber", "green", 3, "institution",
        "营养师 陈静", "published", [
            _p("便秘不是单纯“缺香蕉”。膳食纤维不够、喝水少、活动少、某些药物都会影响排便。"),
            _list("蔬菜煮软切碎，每天尽量有绿叶菜或瓜茄类。",
                  "主食里加一点燕麦、小米、红薯，注意血糖和吞咽。",
                  "分次少量喝水；汤羹也算液体，但心衰/肾病要按医嘱限量。",
                  "能走动就每天走几步，卧床老人做踝泵和腹部按摩。"),
            _note("突然便秘、腹胀明显或便血，要及时报告医生，不要只靠饮食调整。"),
        ], related_dishes=[7, 10, 17, 23, 28], related_video="drink-water",
    ),
    _article(
        6, "牙口不好，绿叶菜也能吃", "不是把菜藏起来，而是去梗、煮软、切碎，保留颜色和营养。",
        "texture", ["咀嚼困难", "绿叶菜", "软食"], "greens", "green", 3, "iddsi",
        "护理主管 刘敏", "published", [
            _p("很多老人不是不爱吃绿叶菜，而是菜梗太硬、嚼不动。直接换掉，会让纤维和维生素越吃越少。"),
            _h("三种做法"),
            _list("软食：去老梗，煮软切段，淋少量汤汁。",
                  "细碎：切碎后拌入软饭或蛋羹，保持湿润。",
                  "糊化：打泥过筛，适合重度咀嚼/吞咽困难。"),
            _p("颜色深一点的菜（菜心、菠菜、西兰花）营养密度更高；先焯水再快煮，减少出水。"),
            _note("如果老人最近连续换掉绿叶菜，先问“是不是咬不动”，不要直接判定挑食。"),
        ], related_dishes=[7, 8, 10], related_video="greens-for-teeth",
    ),
    _article(
        7, "软食不是越烂越好", "软而有形、湿润抱团，比一锅糊更安全，也更有食欲。",
        "texture", ["软食", "IDDSI", "吞咽"], "spoon", "amber", 4, "iddsi",
        "护理主管 刘敏", "published", [
            _p("把什么菜都煮成一锅糊，营养会流失，老人也容易没胃口。软食的目标是“好嚼、好咽、有形状”。"),
            _list("切小、煮软、保持湿润，不干不散。",
                  "肉类去骨去筋，逆纹切或剁碎；鱼要彻底去刺。",
                  "汤泡饭、汤中带固体、粘稠成团的食物，对吞咽困难者反而危险。"),
            _p("质地等级由护理评估决定，不能靠“多煮一会儿”自行判断。每一餐按同一等级制作，避免忽软忽硬。"),
            _note("IDDSI 等级需要现场测试（如叉子压、勺子倾斜、吞咽试验），本演示只做概念说明。"),
        ], related_dishes=[1, 3, 6, 14], related_video="soft-not-mush",
    ),
    _article(
        8, "吞咽困难：一口量、坐姿和空咽", "比“吃慢点”更具体的是：半勺、坐直、咽完再下一口。",
        "texture", ["吞咽", "呛咳", "进食姿势"], "swallow", "coral", 4, "institution",
        "护理主管 刘敏", "published", [
            _p("吞咽困难老人的风险不只是“噎住”，还包括食物进入气道后引发吸入性肺炎。"),
            _h("每餐先做三件事"),
            _list("坐直，头略前倾，脚踩实；卧床老人尽量抬高床头。",
                  "用小勺，一次半勺到一勺，咽完再下一口。",
                  "每几口做一次空咽，检查口腔有没有残留。"),
            _p("不要边吃边说话、边看电视；吃完保持坐姿 30 分钟再躺下。"),
            _note("出现持续咳嗽、发热、声音湿哑或进食后气促，要立即停止经口进食并报告医生。"),
        ], related_dishes=[1, 3, 18, 23], related_video="fish-bone-safe",
    ),
    _article(
        9, "糖尿病主食：定量、搭配、顺序", "主食不能一刀切不吃，关键是总量、粗细搭配和先菜后饭。",
        "chronic", ["糖尿病", "主食", "血糖"], "rice", "blue", 4, "dietary_guide",
        "营养师 陈静", "published", [
            _p("完全不吃主食容易低血糖、乏力，之后反而吃更多。更稳的做法是定量、搭配和进食顺序。"),
            _list("每餐主食定量，用固定小碗，不随意加饭。",
                  "粗细搭配：白米里加小米、燕麦、杂豆，注意煮软。",
                  "先吃菜和蛋白质，再吃主食，细嚼慢咽。",
                  "粥煮得越烂、越稀，升糖通常越快；不要用粥代替所有主食。"),
            _note("使用胰岛素或磺脲类药物者，主食量和进餐时间要严格配合医嘱，避免低血糖。"),
        ], related_dishes=[14, 15, 23, 28], related_video="rice-and-sugar",
    ),
    _article(
        10, "高血压：看不见的盐藏在哪里", "酱油、咸菜、加工肉和汤底，往往比盐罐更咸。",
        "chronic", ["高血压", "低盐", "钠"], "salt", "coral", 3, "dietary_guide",
        "营养师 陈静", "published", [
            _p("很多老人觉得自己做饭“没放多少盐”，但酱油、蚝油、豆瓣酱、咸菜、火腿和浓汤里都有钠。"),
            _list("用葱姜、番茄、香菇、柠檬提鲜，逐步减盐。",
                  "汤菜少喝汤底，尤其是外面买的浓汤。",
                  "看包装营养成分表的钠含量，不只看“咸不咸”。"),
            _p("低盐不等于没味道，也不等于所有人都要用低钠盐；肾功能异常者使用低钠盐前必须问医生。"),
            _note("如果正在服用降压药，不要自行停药或大幅改变饮食，先和医生沟通。"),
        ], related_dishes=[1, 7, 10, 14], related_video="hidden-salt",
    ),
    _article(
        11, "痛风：少喝浓汤，少碰内脏和酒", "嘌呤不只在肉里，浓肉汤、火锅汤和部分海鲜也很高。",
        "chronic", ["痛风", "嘌呤", "低嘌呤"], "gout", "purple", 4, "dietary_guide",
        "营养师 陈静", "published", [
            _p("痛风和高尿酸人群要关注总嘌呤，尤其是内脏、浓肉汤、部分海鲜和酒精。"),
            _list("肉可以吃，但不要喝久炖的浓汤；汤里嘌呤高。",
                  "避免动物内脏、沙丁鱼、凤尾鱼、浓火锅汤。",
                  "酒精尤其是啤酒会影响尿酸排出。",
                  "多喝水，除非心衰/肾病医生限制。"),
            _note("急性发作期饮食控制不能替代药物；不要自行加药或停药。"),
        ], related_dishes=[7, 10, 14, 18, 21], related_video="protein-enough",
    ),
    _article(
        12, "肾病：钾和磷，别自己猜", "香蕉、橙子、坚果、奶和加工食品都可能影响钾磷，需按化验调整。",
        "chronic", ["肾病", "钾", "磷"], "kidney", "blue", 4, "institution",
        "营养师 陈静", "published", [
            _p("肾功能下降时，钾和磷排出变慢，可能出现高钾血症和皮肤瘙痒、骨病。但限制得太狠又会营养不良。"),
            _p("所以不要凭“听说”禁食所有蔬果奶类，要看化验、用药和透析方案。"),
            _list("蔬菜可先切小、焯水再炒，减少部分钾。",
                  "少用低钠盐（常含钾），除非医生允许。",
                  "加工食品、浓汤、坚果和奶类的量要个体化。"),
            _note("肾病饮食必须由肾内科/营养师制定；本演示不提供个体化处方。"),
        ], related_dishes=[7, 14, 17, 21], related_video="drink-water",
    ),
    _article(
        13, "剩菜、温度和打包：机构食品安全三件事", "熟食及时冷藏、彻底复热、生熟分开，比“看起来没坏”可靠。",
        "safety", ["食品安全", "剩菜", "温度"], "shield", "coral", 3, "food_safety",
        "食品安全员 赵师傅", "published", [
            _p("老人抵抗力弱，一顿受污染的食物可能造成严重后果。机构里最关键的是温度、时间和交叉污染。"),
            _list("熟食在室温下不要放太久，及时冷藏；再次食用要彻底复热。",
                  "生熟砧板、刀具、容器分开；处理生肉后洗手。",
                  "特殊餐和普通餐分开打包，标签写清姓名、饮食类型和制作时间。"),
            _p("留样、消毒、冷链和复热温度按机构制度与当地监管执行；本演示只做提醒。"),
            _note("发现异味、胀袋、包装破损或温度异常，立即停止出餐并报告。"),
        ], related_dishes=[], related_video="fish-bone-safe",
    ),
    _article(
        14, "食欲差：少量多餐，怎么加", "每顿少一点，但增加餐次；先保证蛋白质，再谈量。",
        "care", ["食欲差", "少量多餐", "体重下降"], "appetite", "purple", 3, "institution",
        "营养师 陈静", "published", [
            _p("老人食欲差时，强迫“吃完一大碗”往往适得其反。可以把一天分成 5–6 次小餐，每次少一点。"),
            _list("先吃蛋白质和能量密度高的部分，再吃蔬菜。",
                  "用软饭、蒸蛋、鱼泥、豆腐等小份高营养食物。",
                  "两餐之间加酸奶、豆浆、水果泥，避免只喝清汤。"),
            _p("连续一周吃得少、体重下降或乏力加重，要报告医生/营养师，评估是否需要口服营养补充。"),
            _note("呛咳、腹胀、恶心或吞咽疼痛要先查原因，不要只靠“加餐”。"),
        ], related_dishes=[1, 18, 21, 17], related_video="protein-enough",
    ),
    _article(
        15, "认知障碍老人吃饭：环境比劝说更有用", "减少噪音、固定位置、一次只给一两样，往往比反复劝更有效。",
        "care", ["认知障碍", "进食环境", "照护"], "mind", "purple", 4, "institution",
        "护理主管 刘敏", "draft", [
            _p("认知障碍老人可能忘记吃饭、认不出食物，或因环境嘈杂而焦躁。反复劝说容易变成对抗。"),
            _list("固定座位、固定餐具，减少电视和人群噪音。",
                  "一次只摆一两样食物，避免选择过多。",
                  "用简单短句提示“这是鱼，慢慢吃”，配合手势。",
                  "允许用手拿软食，保持尊严，不强迫。"),
            _p("记录吃了什么、吃了多少、情绪如何；持续拒食要排查疼痛、便秘、口腔问题和抑郁。"),
            _note("本文为照护教育草稿，需护理主管/营养师审核后发布。"),
        ], related_dishes=[18, 23], related_video="congee-myth",
    ),
    _article(
        16, "夏季凉菜：爽口背后有风险", "凉菜不经过高温，切配、存放和交叉污染要更严格。",
        "safety", ["凉菜", "夏季", "微生物"], "salad", "coral", 3, "food_safety",
        "食品安全员 赵师傅", "expired", [
            _p("凉菜不经过彻底加热，是微生物风险较高的一类食品。老人、孕妇和免疫力低者尤其要注意。"),
            _list("现做现吃，缩短常温存放时间。",
                  "生熟分开，使用专用砧板和容器。",
                  "不在室温下长时间摆放，不反复回温。"),
            _note("本文已过期，仅保留作内容治理演示；请以最新机构制度和监管要求为准。"),
        ], related_dishes=[], related_video="",
    ),
    _article(
        17, "午后活动与睡眠：白天动一点，晚上睡稳一点", "规律活动、午睡别太久，比晚上反复补觉更有帮助。",
        "mind", ["睡眠", "活动", "情绪"], "walk", "green", 3, "nhc",
        "护理主管 刘敏", "published", [
            _p("白天活动不足、午睡过长，晚上容易睡不着；睡不好又会影响食欲和情绪。"),
            _list("上午或午后安排 10–20 分钟温和活动，量力而行。",
                  "午睡控制在 30 分钟左右，避免傍晚补觉。",
                  "睡前减少浓茶、咖啡和大量饮水，保持房间安静。"),
            _p("持续失眠、情绪低落或白天嗜睡，要报告医生，排查疼痛、呼吸和药物因素。"),
            _note("活动方案需结合跌倒风险、心肺功能和护理评估，不追求步数。"),
        ], related_dishes=[], related_video="drink-water",
    ),
]


def article_status(article: dict[str, Any], at: Date | None = None) -> str:
    """Return the effective status, treating a past expiry as expired."""
    status = str(article.get("status", "draft"))
    expires = str(article.get("expires_at") or "")
    if status == "published" and expires and expires[:10] < (at or today()).isoformat():
        return "expired"
    return status


def visible_to(article: dict[str, Any], role: str) -> bool:
    if role in {"dietitian", "admin"}:
        return True
    if role in {"elder", "family", "care"}:
        return article_status(article) == "published"
    return False


def source_for(article: dict[str, Any]) -> dict[str, Any]:
    return SOURCE_BY_ID.get(str(article.get("source")), {
        "id": article.get("source"), "name": article.get("source", ""), "url": "",
        "license": "", "publisher": "", "note": "",
    })


def article_summary(article: dict[str, Any], *, status: str | None = None) -> dict[str, Any]:
    effective = status or article_status(article)
    category = CATEGORY_BY_ID.get(str(article.get("category")), {})
    return {
        "id": article["id"], "title": article["title"], "summary": article["summary"],
        "category": article.get("category"), "category_label": category.get("label", ""),
        "category_tone": category.get("tone", "green"), "tags": article.get("tags", []),
        "art": article.get("art", "book"), "tone": article.get("tone", "green"),
        "read_minutes": article.get("read_minutes", 3), "status": effective,
        "reviewer": article.get("reviewer", ""), "source": source_for(article).get("name", ""),
        "source_id": article.get("source"), "published_at": article.get("published_at", ""),
        "external_url": article.get("external_url", ""), "source_url": article.get("source_url", ""),
        "body_mode": article.get("body_mode", "full"),
        "expires_at": article.get("expires_at", ""), "featured": bool(article.get("featured")),
        "related_dishes": article.get("related_dishes", []),
        "related_video": article.get("related_video", ""),
        "disclaimer": article.get("disclaimer", ""),
    }


def article_detail(article: dict[str, Any]) -> dict[str, Any]:
    data = article_summary(article)
    data.update({
        "blocks": article.get("blocks", []),
        "source_detail": source_for(article),
        "reviewer": article.get("reviewer", ""),
        "reviewed_at": article.get("reviewed_at", ""),
        "updated_at": article.get("updated_at", ""),
    })
    return data


def _method_for(dish: dict[str, Any]) -> str:
    category = dish.get("category")
    tags = set(dish.get("tags", []))
    if category == "汤羹":
        return "汤锅加足水，煮沸后转小火炖至食材软烂；少盐，汤中固体切小，避免混合质地。"
    if category == "主食":
        if "粥" in tags:
            return "米淘洗后加水煮至软烂，按需打泥或过滤；糖尿病老人注意粥的升糖速度。"
        if "面食" in tags:
            return "面条煮软剪短；汤底少盐，配料切细。"
        return "按份量蒸煮至软硬合适，不反复加热；软食版增加水量。"
    if category == "配菜":
        return "蔬菜洗净切小，白灼或快炒至软；粗梗去筋，避免生硬和过油。"
    return "蒸、炖或快炒至中心熟透；肉类去骨去筋，鱼去刺，出锅前尝味不加盐。"


RECIPE_OVERRIDES: dict[int, dict[str, Any]] = {
    1: {"method": "鲈鱼去鳞去内脏，姜葱铺底，水开后蒸 8–10 分钟；出锅淋少量少盐豉油。", "prep": 25,
        "tips": ["出餐前在亮光下逐块检查鱼刺。", "软食版去刺蒸软，糊化版打泥过筛。"]},
    3: {"method": "冬瓜切厚片，猪肉末加蛋清和少量盐拌匀，酿入后蒸至熟透。", "prep": 30,
        "tips": ["猪肉末要炒散/蒸透，避免大块肉馅。", "低盐版不额外加盐，用香菇提鲜。"]},
    7: {"method": "菜心洗净去老梗，沸水焯至软，淋少量油和蒜末。", "prep": 15,
        "tips": ["软食版去梗切段；细碎版剁碎拌汤汁。", "不要用大量蚝油/酱油提味。"]},
    11: {"method": "排骨焯水后与玉米、胡萝卜同炖至软烂；去骨去玉米芯后再分餐。", "prep": 60,
        "tips": ["汤中带固体，吞咽困难者需过滤或打泥。", "痛风老人少喝浓肉汤。"]},
    18: {"method": "鸡蛋打散加温水，过筛后中小火蒸至凝固，淋少量香油。", "prep": 20,
        "tips": ["蒸老一点更适合细碎版；糊化版蒸熟后打泥。", "鸡蛋过敏者禁用。"]},
    19: {"method": "面包去边，用温牛奶浸软；牛奶过敏者换成温水或配方允许的替代品。", "prep": 8,
        "tips": ["面包粘口，吞咽困难者不建议直接吃。", "糖尿病老人注意糖和份量。"]},
    25: {"method": "五花肉焯水后小火炖至酥烂，撇去浮油，切小块；不额外加糖。", "prep": 80,
        "tips": ["高脂、低盐饮食者需谨慎；清真/素食禁忌不适用。", "软食版去肥油切小，糊化版打泥过筛。"]},
    26: {"method": "馄饨沸水煮至浮起，汤底少盐；软食版煮软，细碎版剪碎。", "prep": 25,
        "tips": ["馄饨汤含盐，低盐老人少喝汤。", "猪肉/小麦过敏或清真禁忌者禁用。"]},
    29: {"method": "鳕鱼解冻后姜葱铺底，水开后蒸 8–10 分钟；出锅去刺。", "prep": 25,
        "tips": ["鳕鱼刺少但仍需逐块检查。", "鱼类过敏者禁用；可用蒸蛋替代蛋白质。"]},
}


def recipe_detail(dish: dict[str, Any]) -> dict[str, Any]:
    override = RECIPE_OVERRIDES.get(int(dish["id"]), {})
    method = override.get("method") or _method_for(dish)
    default_texture = dish.get("texture", "regular")
    variants = []
    for level in dish.get("textures", []):
        meta = TEXTURES.get(level, {})
        variants.append({
            "value": level, "label": meta.get("label", level), "iddsi": meta.get("iddsi"),
            "note": (dish.get("texture_notes") or {}).get(level, ""),
        })
    steps = [
        f"备料：{ '、'.join(dish.get('ingredients', [])) }。生熟分开，先核对过敏原和饮食禁忌。",
        method,
        "质地：按护理评估选择"
        + "、".join(f"{item['label']}（IDDSI {item['iddsi']}）" for item in variants if item["iddsi"])
        + "；不同质地分开制作，不靠多加汤水凑数。",
        "出餐：核对姓名、饮食类型和标签；热食保持热度，汤羹避免长时间放置；特殊餐按双标签核对。",
    ]
    tips = list(override.get("tips") or [
        "所有份量和营养值为演示估算，出餐前以机构配方和营养师审核为准。",
        "老人第一次尝试新做法时，护理应在旁观察有无呛咳、过敏或不适。",
    ])
    return {
        "dish": dish["id"], "name": dish["name"], "category": dish["category"],
        "image": dish.get("image", ""), "tags": dish.get("tags", []),
        "ingredients": dish.get("ingredients", []), "allergens": dish.get("allergens", []),
        "nutrition": {
            "kcal": dish.get("kcal"), "protein": dish.get("protein"),
            "fat": dish.get("fat"), "carbs": dish.get("carbs"), "fiber": dish.get("fiber"),
            "sodium": dish.get("sodium"), "calcium": dish.get("calcium"),
            "vit_d": dish.get("vit_d"), "vit_b12": dish.get("vit_b12"),
        },
        "default_texture": default_texture,
        "texture_variants": variants, "steps": steps, "tips": tips,
        "prep_minutes": override.get("prep", 20 if dish["category"] != "汤羹" else 45),
        "servings": 1,
        "disclaimer": "做法为演示示意，实际配方、过敏原和质地等级需由机构营养师/护理核实。",
    }


def recipe_summary(dish: dict[str, Any]) -> dict[str, Any]:
    detail = recipe_detail(dish)
    return {
        "dish": dish["id"], "name": dish["name"], "category": dish["category"],
        "image": dish.get("image", ""), "tags": dish.get("tags", []),
        "kcal": dish.get("kcal"), "protein": dish.get("protein"),
        "sodium": dish.get("sodium"), "prep_minutes": detail["prep_minutes"],
        "servings": detail["servings"], "steps_count": len(detail["steps"]),
        "texture_variants": detail["texture_variants"],
    }
