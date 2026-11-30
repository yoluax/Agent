"""产品内可选的内容剧情与画面风格模板。"""

from __future__ import annotations

from typing import Any


CONTENT_TEMPLATES: list[dict[str, str]] = [
    {
        "id": "absurd_comedy",
        "name": "荒诞喜剧",
        "tag": "反差感",
        "description": "把熟悉的门店日常推向离谱但好懂的笑点。",
        "example": "老板宣布招牌菜今天不卖，结果全店都来抢。",
        "hookPattern": "用一句不合常理的话或动作开场，让观众立刻想问‘为什么’。",
        "beatPattern": "出现离谱规则 → 人物一本正经地升级执行 → 规则反噬或产生反差 → 门店体验顺势成为结尾。",
        "viewerPayoff": "给观众一个清楚、轻松、愿意转发给朋友的笑点。",
        "visitBridge": "让观众好奇到店后会不会遇到同样的人或情境，并看见招牌体验。",
        "guide": "从一个正常门店场景开始，加入一个反常识规则；让角色认真对待离谱设定，逐步升级，最后用明确笑点或反差收尾。荒诞要让人一眼看懂，并自然带到门店体验。",
    },
    {
        "id": "twist_drama",
        "name": "反转短剧",
        "tag": "有反转",
        "description": "先建立一种猜测，再用前面埋下的细节反转。",
        "example": "看起来老板在躲顾客，最后发现是在准备一场误会。",
        "hookPattern": "先抛一个容易误解的动作或结果，让观众猜原因。",
        "beatPattern": "建立误会 → 放入可回想的线索 → 误会升级 → 反转解释前面行为并带出门店。",
        "viewerPayoff": "让观众在结尾恍然大悟，觉得前面的细节有意思。",
        "visitBridge": "让反转揭示一个值得现场体验、参与或验证的门店特色。",
        "guide": "开头提出悬念，中间埋入可回想的线索，结尾反转要能解释前面的行为；不要只靠突然换场或无关信息制造反转。",
    },
    {
        "id": "owner_persona",
        "name": "老板/员工人设",
        "tag": "人物记忆点",
        "description": "围绕老板或员工的鲜明性格做连续小故事。",
        "example": "老板把每个点单都当成重要任务来部署。",
        "hookPattern": "用人物反常识的习惯、口头禅或动作开场。",
        "beatPattern": "人物特点亮相 → 这个特点影响顾客或同事 → 出现更夸张的后果 → 用人物与门店的互动收尾。",
        "viewerPayoff": "让观众记住一个有辨识度的人，期待下次再看他的故事。",
        "visitBridge": "让人想来门店看看这个人物，或亲自参与他制造的互动。",
        "guide": "让门店人物的一个具体性格特点推动剧情，安排有记忆点的动作或口头禅；人物表演自然、有辨识度，结尾让观众想去现场看看这个人。",
    },
    {
        "id": "customer_pov",
        "name": "顾客视角共鸣",
        "tag": "顾客共鸣",
        "description": "从普通顾客熟悉的生活瞬间切入。",
        "example": "朋友说随便吃，最后每个人都盯着同一道菜。",
        "hookPattern": "从普通人熟悉的纠结、嘴硬、社交场面或小愿望开场。",
        "beatPattern": "观众熟悉的处境 → 人物反应推动笑点或惊喜 → 门店场景给出情绪回报 → 轻松邀请观众参与。",
        "viewerPayoff": "让观众觉得‘这不就是我/我朋友’，获得共鸣、轻松感或被理解的感觉。",
        "visitBridge": "把熟悉的生活场景变成适合和朋友一起来门店体验的理由。",
        "guide": "以顾客的真实生活处境或内心吐槽开场，先让人产生‘我也这样’的共鸣，再用门店情境发展出笑点、惊喜或轻松感。",
    },
    {
        "id": "sensory_experience",
        "name": "食欲/体验冲击",
        "tag": "感官冲击",
        "description": "用强烈的感官画面和人物反应，让人想尝试商品或服务。",
        "example": "一口咬下去全桌停聊；或顾客体验后出现意料之外的反应。",
        "hookPattern": "用强烈的动作、声音、表情或体验结果抓住注意力，不只靠展示商品。",
        "beatPattern": "感官冲击或体验瞬间 → 人物出现出乎意料的反应 → 展示原因或体验变化 → 落到可以亲自尝试的门店现场。",
        "viewerPayoff": "让观众得到惊喜、爽感、好奇或‘我也想试试’的情绪回报。",
        "visitBridge": "给观众一个能亲自参与、品尝或体验的具体理由。",
        "guide": "前几秒给出有冲击力的感官画面或体验瞬间；餐饮题材突出食物近景和食欲，其他本地生活题材突出服务过程、互动或体验变化。穿插人物反应和节奏变化，不写成普通商品/服务说明片。",
    },
    {
        "id": "local_meme",
        "name": "地方梗/热点挑战",
        "tag": "本地热点",
        "description": "借本地生活习惯或用户提供的热点做可参与内容。",
        "example": "把本地人熟悉的排队、天气或下班路线拍成挑战。",
        "hookPattern": "用商家提供的本地说法、生活习惯或简单挑战让目标观众认出自己。",
        "beatPattern": "抛出本地梗或挑战 → 人物参与并升级 → 出现意外结果或共同笑点 → 邀请观众到店参与。",
        "viewerPayoff": "获得熟悉感、参与感，或一个适合评论和转发的本地话题。",
        "visitBridge": "让观众能到店复刻挑战、验证梗或和朋友一起参与。",
        "guide": "优先使用商家提供的地方梗、热点或本地生活信息；没有具体素材时只用常见生活场景，不虚构当地事实或热点。把梗转成简单、可看懂、与到店相关的剧情。",
    },
    {
        "id": "story_selling",
        "name": "AI剧情带货",
        "tag": "边看边买",
        "description": "用小剧情自然带出商品或套餐，让人边看边被种草。",
        "example": "顾客嫌贵要走，老板一秒反转报出隐藏套餐价。",
        "hookPattern": "用价格、选择困难或一场小误会开场，先制造‘到底值不值/要不要买’的悬念。",
        "beatPattern": "抛出购买犹豫或误解 → 用剧情化解（体验、对比、福利）→ 自然展示商品或套餐价值 → 给出到店/团购的行动理由。",
        "viewerPayoff": "看懂一个便宜或值得买的具体理由，产生种草和下单冲动。",
        "visitBridge": "把套餐、活动或价格优势变成观众愿意到店消费的具体理由。",
        "guide": "用一个小剧情冲突承载商品卖点，先让观众投入情节，再把价格、套餐、分量或体验自然带出；卖点要具体、可感知，避免生硬口播广告。结尾给出明确的到店、团购或活动行动。",
    },
    {
        "id": "explore_shop",
        "name": "AI探店视频",
        "tag": "沉浸探店",
        "description": "以第一视角走进门店，边逛边发现亮点。",
        "example": "第一次进店的客人，被一个意想不到的细节圈粉。",
        "hookPattern": "用‘第一次来这家店’的好奇视角，或进门就发现的一个意外亮点开场。",
        "beatPattern": "进门第一印象 → 边走边发现招牌、环境或隐藏亮点 → 出现惊喜或反差 → 落下一个值得来的具体理由。",
        "viewerPayoff": "像跟着镜头亲自逛了一遍，得到‘原来这家店是这样’的新鲜感。",
        "visitBridge": "让观众对某个空间、招牌或体验产生‘我也想去看看’的冲动。",
        "guide": "用顾客第一视角的探店路线推进，镜头依次带出环境、招牌、服务和细节；每个发现都要有人物反应或评价，避免变成流水账。结尾落到一个具体的到店理由。",
    },
]

VISUAL_STYLES: list[dict[str, str]] = [
    {
        "id": "cinematic",
        "name": "电影感大片",
        "description": "有电影光影、景别变化和情绪推进。",
        "guide": "使用有层次的电影光影、明确主体、前中后景和有目的的推拉摇移；画面精致但人物与门店仍是故事中心。",
    },
    {
        "id": "anime_3d",
        "name": "动漫/3D卡通",
        "description": "角色表情和动作更夸张，画面更有想象力。",
        "guide": "采用统一的动漫或3D卡通视觉，允许夸张表情、弹性动作和有趣的视觉比喻；镜头间保持角色外观、服装和场景一致。",
    },
    {
        "id": "stop_motion",
        "name": "定格动画",
        "description": "像手工摆拍一样逐格运动，适合食物和小物件故事。",
        "guide": "呈现手工定格质感、逐格移动和小物件表演；动作清晰可读，保留统一材质和光线，不要让画面变成无关的材料展示。",
    },
    {
        "id": "retro_vhs",
        "name": "复古录像带",
        "description": "带有旧录像带质感、日期感和怀旧氛围。",
        "guide": "使用复古录像带的颗粒、轻微色偏、手持镜头和怀旧色彩；不要生成难以辨认的长文字或假地址，剧情和菜品依然清晰。",
    },
    {
        "id": "fantasy",
        "name": "夸张奇幻",
        "description": "把普通门店元素变成超现实的视觉奇观。",
        "guide": "将菜品、餐具或店内物件转成夸张但与剧情相关的奇幻视觉；现实门店线索在结尾重新出现，形成反差和到店好奇。",
    },
    {
        "id": "immersive_closeup",
        "name": "沉浸式近景",
        "description": "贴近食物、手部动作和现场声音，带来临场感。",
        "guide": "多用近距离食物纹理、制作动作和桌边视角，利用现场环境声增强临场感；画面变化要有节奏，不能整条片子只有静态特写。",
    },
]

AUTO_CONTENT = {
    "id": "recommend",
    "name": "帮我推荐",
    "tag": "AI推荐",
    "description": "由智能体根据门店信息选择更合适的剧情模板。",
    "example": "根据门店人物、特色和目标自动选一个最有看点的方向。",
    "hookPattern": "根据门店信息选择最反常、最好懂或最容易引发共鸣的开场。",
    "beatPattern": "开场抓注意 → 中段升级看点 → 结尾兑现笑点、惊喜或体验 → 自然带到到店。",
    "viewerPayoff": "优先给观众有趣、共鸣、惊喜或参与感中的一种明确回报。",
    "visitBridge": "把剧情回报连接到一个观众愿意到店亲自体验的理由。",
    "guide": "根据门店人物、特色、目标和观众视角，选最容易做出强钩子、情绪回报与到店动机的剧情类型；避免默认写成普通介绍片。",
}

AUTO_VISUAL = {
    "id": "recommend",
    "name": "帮我推荐",
    "description": "由智能体选择最适合剧情的画面风格。",
    "guide": "选择能放大剧情看点且适合门店题材的画面方式；确保竖屏画面主体清楚、人物和场景连续。",
}


# 各内容模板的演示短视频与封面。视频/封面文件放到 backend/media/ 目录下，
# 这里填文件名即可（也可填完整 https 地址）。留空的模板不会展示演示视频，
# 前端会自动降级为原来的纯文字卡片。
DEMO_MEDIA: dict[str, dict[str, str]] = {
    # "absurd_comedy": {"video": "absurd_comedy.mp4", "cover": "absurd_comedy.jpg", "caption": "荒诞喜剧同款示例"},
}


def _demo_fields(template_id: str) -> dict[str, str]:
    media = DEMO_MEDIA.get(template_id) or {}
    video = str(media.get("video", "")).strip()
    if not video:
        return {}
    fields = {"previewVideoUrl": video if "://" in video else "/media/" + video.lstrip("/")}
    cover = str(media.get("cover", "")).strip()
    if cover:
        fields["previewCoverUrl"] = cover if "://" in cover else "/media/" + cover.lstrip("/")
    caption = str(media.get("caption", "")).strip()
    if caption:
        fields["previewCaption"] = caption
    return fields


def _resolve(value: Any, choices: list[dict[str, str]], default: dict[str, str]) -> dict[str, str]:
    candidate = str(value or "").strip().casefold()
    if not candidate:
        return default
    if candidate in {"auto", "recommend", "帮我推荐", "智能推荐"}:
        return default
    for choice in choices:
        if candidate in {choice["id"].casefold(), choice["name"].casefold()}:
            return choice
    return default


def resolve_content(value: Any) -> dict[str, str]:
    return _resolve(value, CONTENT_TEMPLATES, AUTO_CONTENT)


def resolve_visual(value: Any) -> dict[str, str]:
    return _resolve(value, VISUAL_STYLES, AUTO_VISUAL)


def public_catalog() -> dict[str, list[dict[str, str]]]:
    """返回前端展示用的公开字段，不暴露内部生成指导词。"""
    public_fields = ("id", "name", "description", "example", "tag")
    return {
        "contentTemplates": [
            {**{key: item[key] for key in public_fields}, **_demo_fields(item["id"])}
            for item in [AUTO_CONTENT, *CONTENT_TEMPLATES]
        ],
        "visualStyles": [
            {key: item[key] for key in public_fields if key in item}
            for item in [AUTO_VISUAL, *VISUAL_STYLES]
        ],
    }
