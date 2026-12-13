"""Health-classroom storyboard library and myth-busting prompts.

Production deployments can replace each storyboard with an actual MP4/WebM
(``url``) and keep the same trigger metadata. The bundled demo deliberately
ships only local, self-contained storyboards so the application works offline
and every caption remains screen-reader accessible.
"""
from __future__ import annotations

from typing import Any


def _video(key: str, title: str, summary: str, source: str, source_type: str,
           presenter: str, triggers: list[str], topics: list[str], tone: str,
           slides: list[tuple[str, str, int]], url: str = "") -> dict[str, Any]:
    return {
        "id": key,
        "title": title,
        "summary": summary,
        "source": source,
        "source_type": source_type,
        "presenter": presenter,
        "triggers": triggers,
        "topics": topics,
        "tone": tone,
        "url": url,
        "poster": "",
        "captions": True,
        "speech_rate": 0.85,
        "duration": sum(item[2] for item in slides),
        "slides": [
            {"art": art, "caption": caption, "duration": duration}
            for art, caption, duration in slides
        ],
    }


VIDEOS: list[dict[str, Any]] = [
    _video(
        "vitamin-in-meal",
        "您想补的维生素，藏在明天这顿饭里",
        "把“想补维生素”翻译成明天能吃到、嚼得动的具体菜品，并说明晒太阳与维生素D的关系。",
        "国家卫健委老龄健康司《老年人营养膳食》系列（演示分镜改编）", "national",
        "注册营养师 陈静", ["nutrition", "nutrition:vit_d", "nutrition:vit_b12"], 
        ["维生素D", "维生素B12", "维生素C", "晒太阳"], "amber",
        [
            ("bowl", "您说想补维生素，先别急着买保健品。", 7),
            ("fish", "明天中午的清蒸鱼，有维生素D和B12，去刺蒸软，好嚼。", 12),
            ("greens", "白灼菜心做软烂版，维生素C和叶酸也能吃进去。", 11),
            ("sun", "天气好时晒15分钟太阳，身体自己也能合成维生素D。", 10),
            ("heart", "看完就去选餐，护理会帮您确认。", 8),
        ],
    ),
    _video(
        "greens-for-teeth",
        "牙口不好，也能吃绿叶菜",
        "连续换掉绿叶菜往往不是不爱吃，而是咬不动。演示软烂、细碎、菜泥三种做法。",
        "康宁颐养院营养科 · 院内实拍脚本（演示分镜）", "institution",
        "营养师 陈静", ["reject:蔬食", "texture"], 
        ["咀嚼困难", "绿叶菜", "膳食纤维"], "green",
        [
            ("greens", "您最近三次都把绿叶菜换掉了。", 7),
            ("spoon", "不是您不爱吃，可能是菜梗太硬、嚼不动。", 10),
            ("bowl", "菜心去梗煮软，切段；再软一点就剁成细碎。", 12),
            ("heart", "明天午餐可以给您做软烂版，味道不变。", 10),
            ("greens", "牙口不好，也能吃到绿叶菜。", 6),
        ],
    ),
    _video(
        "congee-myth",
        "“只吃粥养胃”，这句话只说对了一半",
        "长期只吃粥会蛋白不足、肌肉流失。用软饭、蒸蛋、鱼泥做替代，既好嚼又有营养。",
        "康宁颐养院营养科 · 认知误区澄清（演示分镜）", "institution",
        "营养师 陈静", ["myth:粥", "nutrition:protein"], 
        ["养胃", "肌少症", "蛋白质"], "blue",
        [
            ("bowl", "“只吃粥养胃”，这句话只说对了一半。", 8),
            ("protein", "粥能量低、蛋白少，长期只吃粥，肌肉会掉得更快。", 12),
            ("fish", "软饭、蒸蛋、鱼泥，一样好嚼，蛋白质却高得多。", 12),
            ("heart", "明天午餐给您加一份鸡蛋羹，好吗？", 8),
        ],
    ),
    _video(
        "hidden-salt",
        "看不见的盐，藏在这几样东西里",
        "酱油、咸菜、加工肉、汤底都含盐。低盐不是没味道，用葱姜、番茄、香菇提鲜。",
        "国家卫健委老龄健康司《老年人营养膳食》系列（演示分镜改编）", "national",
        "营养师 陈静", ["nutrition:low_salt", "myth:清淡"], 
        ["低盐", "高血压", "钠"], "coral",
        [
            ("salt", "您觉得饭菜不咸，为什么血压还是高？", 8),
            ("bowl", "盐不只藏在盐罐里，酱油、咸菜、汤底、加工肉都有。", 12),
            ("greens", "低盐不是没味道，用葱姜、番茄、香菇提鲜。", 12),
            ("heart", "明天给您选少盐的清蒸鱼，汤汁少淋一点。", 10),
        ],
    ),
    _video(
        "protein-enough",
        "年纪大了，蛋白质更要吃够",
        "按体重算一算每天需要多少蛋白，再把鱼、蛋、豆腐分到三餐，避免一顿吃太多、一顿不吃。",
        "国家卫健委老龄健康司《老年人营养膳食》系列（演示分镜改编）", "national",
        "注册营养师 陈静", ["nutrition:protein", "frailty"], 
        ["蛋白质", "肌少症", "虚弱"], "blue",
        [
            ("protein", "年纪大了，蛋白质不是“少吃点”，而是要吃够。", 9),
            ("bowl", "大致按每公斤体重1克到1.2克，分到三餐更利于吸收。", 13),
            ("fish", "一条清蒸鱼、一碗鸡蛋羹、一块豆腐，都是优质蛋白。", 12),
            ("heart", "如果吃不下，少量多餐也算数。", 8),
        ],
    ),
    _video(
        "soft-not-mush",
        "软食不是越烂越好",
        "过度煮烂会损失营养、影响食欲，还可能有混合质地风险。正确做法是软而有形、湿润抱团。",
        "康宁颐养院营养科 · 吞咽照护培训（演示分镜）", "institution",
        "护理主管 刘敏", ["texture", "swallow"], 
        ["软食", "IDDSI", "吞咽"], "amber",
        [
            ("spoon", "软食不是越烂越好。", 7),
            ("bowl", "煮成一锅糊，营养流失，老人也容易没胃口。", 11),
            ("fish", "正确做法是软而有形、湿润抱团，比如去刺鱼块。", 13),
            ("heart", "质地等级由护理评估决定，不要自行加汤稀释。", 11),
        ],
    ),
    _video(
        "rice-and-sugar",
        "血糖高，主食到底怎么选",
        "主食不能不吃，关键是定量、粗细搭配、先菜后饭。弹性配额需要护理确认并记录。",
        "康宁颐养院营养科 · 糖尿病膳食（演示分镜）", "institution",
        "营养师 陈静", ["nutrition:diabetes", "quota"], 
        ["糖尿病", "主食", "血糖"], "green",
        [
            ("rice", "血糖高，主食不能一刀切地不吃。", 8),
            ("bowl", "定量、粗细搭配，先吃菜和蛋白，再吃主食。", 12),
            ("greens", "南瓜粥、白米饭升糖快，不是绝对不能吃，要看量和搭配。", 13),
            ("heart", "想吃高升糖的菜，可以走弹性配额，由护理确认。", 10),
        ],
    ),
    _video(
        "fish-bone-safe",
        "吃鱼补营养，先过“刺”这一关",
        "鱼刺是吞咽障碍老人的高风险因素。演示去刺、检查、鱼泥三种安全做法。",
        "康宁颐养院护理部 · 进食安全（演示分镜）", "institution",
        "护理主管 刘敏", ["swallow", "nutrition:vit_d"], 
        ["鱼刺", "吞咽安全", "去刺"], "coral",
        [
            ("fish", "鱼是好东西，但鱼刺是吞咽障碍老人的高风险。", 9),
            ("spoon", "先选用刺少的鲈鱼、鳕鱼，再做去刺处理。", 11),
            ("fishbone", "出餐前在亮光下逐块检查，不能只靠“小心点”。", 12),
            ("heart", "对重度吞咽困难，做成鱼泥更安全。", 8),
        ],
    ),
    _video(
        "drink-water",
        "不渴也要喝水",
        "老年人口渴感迟钝，脱水会引发便秘、意识模糊和跌倒。分次少量饮水，汤羹也算液体。",
        "国家卫健委老龄健康司《老年人营养膳食》系列（演示分镜改编）", "national",
        "护理主管 刘敏", ["hydration", "nutrition:fiber"], 
        ["饮水", "便秘", "脱水"], "blue",
        [
            ("water", "不渴，不代表身体不缺水。", 7),
            ("bowl", "老年人口渴感迟钝，夏天和发热时更要注意。", 11),
            ("spoon", "分次少量喝水，汤羹、粥也算液体。", 10),
            ("heart", "心衰或肾病患者请按医嘱控制总量。", 9),
        ],
    ),
]

VIDEO_BY_ID = {video["id"]: video for video in VIDEOS}

MYTHS: list[dict[str, Any]] = [
    {"id": "myth-congee", "label": "“只吃粥养胃”", "video": "congee-myth",
     "note": "长期只吃粥可能导致蛋白与能量不足"},
    {"id": "myth-meat", "label": "“吃肉上火”", "video": "protein-enough",
     "note": "适量优质蛋白对维持肌肉很重要"},
    {"id": "myth-soft", "label": "“软食越烂越好”", "video": "soft-not-mush",
     "note": "过度煮烂损失营养，还可能不合质地等级"},
    {"id": "myth-salt", "label": "“清淡就是不放盐”", "video": "hidden-salt",
     "note": "低盐也要注意酱油、汤底等隐形盐"},
    {"id": "myth-rice", "label": "“血糖高不能吃主食”", "video": "rice-and-sugar",
     "note": "主食要定量与搭配，而不是完全不吃"},
    {"id": "myth-fish", "label": "“鱼刺挑干净就行”", "video": "fish-bone-safe",
     "note": "吞咽障碍老人需要去刺或鱼泥处理"},
]
MYTH_BY_ID = {item["id"]: item for item in MYTHS}

TRIGGER_LABELS = {
    "nutrition": "搜索了模糊营养需求",
    "nutrition:vit_d": "档案提示维生素D不足风险",
    "nutrition:vit_b12": "用药或饮食提示B12不足风险",
    "nutrition:protein": "虚弱或蛋白摄入不足",
    "nutrition:low_salt": "低盐饮食与隐形盐",
    "nutrition:diabetes": "糖尿病主食选择",
    "nutrition:fiber": "膳食纤维与饮水",
    "reject:蔬食": "连续换掉绿叶菜",
    "myth:粥": "护理发现“只吃粥养胃”的认知误区",
    "myth:清淡": "护理发现“清淡”认知误区",
    "texture": "质地改良与吞咽安全",
    "swallow": "吞咽安全",
    "quota": "弹性配额与控糖",
    "frailty": "虚弱与肌少症风险",
    "hydration": "饮水与便秘",
    "care_push": "护理人员推送",
}
