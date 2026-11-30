# 商家获客视频智能体后端（本地开发版）

当前后端覆盖餐饮和其他本地生活商家，支持小程序本地开发流程：先按门店资料生成并审核文案，再选创作方式、出镜方式、画面风格和声音氛围，最后通过 APIMart 的 Kling V4 自动生成视频。文字生成、图生视频、门店照片参考和参考视频同款统一使用 `kling-v4`。正式部署仍需公网 HTTPS、微信合法域名、登录鉴权和视频存储。

## 本地配置与启动

Python 3.10 或更新版本；不需要安装第三方 Python 包。智能体从 `backend/.env` 读取运行配置；项目根目录的 `.env` 不会被加载。视频服务使用 `APIMART_API_KEY`，默认 API 域名为 `https://api.apimart.ai`，模型为 `kling-v4`，默认输出 720p。商家档案、任务和反馈默认保存在 `backend/data/agent.sqlite3`；该目录已加入忽略规则，不会提交到代码仓库。

在 `backend/.env` 中填写 APIMart 视频 API Key：

```dotenv
APIMART_API_KEY=你的APIMart_API_Key
APIMART_API_BASE_URL=https://api.apimart.ai
APIMART_VIDEO_RESOLUTION=720p

# 可选：文生图（首帧）单独密钥；留空则复用 APIMART_API_KEY
APIMART_IMAGE_API_KEY=
APIMART_IMAGE_MODEL=gpt-image-2.5-flare
APIMART_IMAGE_SIZE=9:16
APIMART_IMAGE_RESOLUTION=2k
APIMART_IMAGE_QUALITY=medium
```

抖音分享链接解析另外需要 Node.js 18 或更新版本；文字生成、图生视频和门店照片参考不依赖 Node.js。

```powershell
python backend/server.py
```

Windows 下也可以双击 `backend/start_local.bat` 启动；保存门店资料、读取模板和作品记录时需要保持后端服务运行。脚本会先检查 `127.0.0.1:8787/health`，避免重复启动。

服务默认只监听 `127.0.0.1:8787`。修改项目根目录的 `agent.md` 会影响之后的新生成。不要把 API 密钥放到小程序代码或商家档案中。

## 商家档案与记忆

### `POST /api/merchants`

创建或更新商家档案。至少提供 `name`；可提供 `category`、`location`、`signature`、`offer`、`targetAudience`、`personality`、`promotion`、`preferredStyles`、`avoidTopics` 等信息。返回的 `merchant.id` 后续用于重复生成。

### `GET /api/merchants/{merchant_id}`

读取已保存的商家档案。

### `GET /api/merchants/{merchant_id}/history?limit=20`

读取最近生成任务和成片状态，`limit` 最大为 50。

### `GET /api/merchants/{merchant_id}/dashboard`

返回该商家的生成任务状态、作品反馈数量，以及反馈中传入的 `views`、`inquiries`、`bookings`、`visits` 汇总。统计只聚合已明确提交的反馈指标，不把生成数量或播放量自动解释为获客结果，适合小程序后续的经营数据页。

### `POST /api/video/feedback`

保存某条视频的反馈，`feedbackType` 可为 `liked`、`disliked`、`published`、`rejected` 或 `edited`。可一并传入 `note` 和播放、互动、咨询等 `metrics`。后续生成会参考商家档案、最近 5 条内容及反馈类型、备注和数据，用于个性化并减少剧情重复。

这版实现的是**结构化商家记忆**，暂未接入文档知识库、RAG 或向量检索。等接入真实菜单、品牌资料和足量内容后，再根据实际检索需求决定是否增加知识库。

## 模型接口

### `GET /api/templates`

返回内容剧情模板和画面风格目录。若某内容模板登记了演示短视频，会附带 `previewVideoUrl`、`previewCoverUrl`、`previewCaption` 字段（相对路径或完整 https 地址），首页据此展示“同款演示”并支持一键生成同款。

### 演示短视频（同款展示）

把竖屏 mp4 和封面放到 `backend/media/` 目录，然后在 `backend/templates.py` 的 `DEMO_MEDIA` 里按模板 id 登记文件名：

```python
DEMO_MEDIA = {
    "absurd_comedy": {"video": "absurd_comedy.mp4", "cover": "absurd_comedy.jpg", "caption": "荒诞喜剧同款示例"},
}
```

后端通过 `GET /media/<文件名>` 提供视频（支持 Range，便于拖动和真机播放）。未登记或文件缺失时，前端对应卡片自动降级为纯文字，不影响使用。修改后需重启后端。真机播放时，如视频域名非当前服务域名，需在小程序后台配置 downloadFile / 媒体域名。

### `POST /api/ideas`、`POST /api/script`、`POST /api/review`

分别生成创意方向、脚本或发布数据复盘。小程序创作流程先调用 `/api/script`：提交 `merchant`、`goal`、`styleTemplate` 和 `duration`，智能体会直接按门店资料生成标题、开场钩子、分镜、到店理由和发布配文；用户确认后才进入后续创作步骤。一键成片接口接收已确认的 `script`，将分镜整理为 Kling V4 可用的连续视频提示词，保留已确认的故事内容。

### `POST /api/video/generate`

请求中传 `merchantId` 复用档案；也可传 `merchant` 对象让服务端创建/更新档案。`styleTemplate` 和 `visualStyle` 可使用模板 ID 或名称。Kling V4 支持 3–30 秒、720p 或 1080p；当前小程序默认提交 15 秒、720p。`generationMode` 默认 `turbo`，有 `imageBase64` 时转为图生视频；`materials` 接受最多 4 张门店参考照片；`same_style` 接受已解析的公开参考视频地址。照片和参考视频只随当前任务发送，不写入生成历史。

```json
{
  "merchantId": "保存档案后返回的 ID",
  "goal": "吸引附近年轻人到店",
  "styleTemplate": "twist_drama",
  "visualStyle": "anime_3d",
  "castMode": "老板/员工剧情",
  "voiceStyle": "喜剧夸张",
  "script": {
    "title": "已确认的文案标题",
    "hook": "开场钩子",
    "reasonToVisit": "观众想到店体验的理由",
    "caption": "发布配文",
    "scenes": [
      { "time": "0–4秒", "shot": "门店内景", "action": "老板抛出反常识开场", "line": "今天这份不卖" },
      { "time": "4–10秒", "shot": "顾客和员工反应", "action": "误会逐步升级", "line": "那我们刚刚点的是什么？" },
      { "time": "10–15秒", "shot": "招牌商品与顾客体验", "action": "揭晓反转并邀请到店", "line": "你也来试试看" }
    ]
  },
  "duration": "15",
  "aspectRatio": "9:16",
  "imageUrl": "可选的、可灵可访问的 HTTPS 图片链接"
}
```

也可以传 `imageBase64`（JPEG/PNG，约 7 MB 以内）或公网 HTTPS `imageUrl`。本地图片会由后端上传到 APIMart 的三天素材存储，再把返回的公网地址作为 `image_urls` 首帧提交；图片地址不会写入门店档案或任务历史。APIMart 的三天上传额度用尽后，账户设置可能产生素材存储费用。接口会先返回 HTTP `202`、本地 `jobId` 和 `statusUrl`；文案方案和视频提交在后台线程继续执行，客户端通过状态接口轮询。后端通过 APIMart Kling V4 任务接口查询状态，不会重复提交生成任务。服务重启时仍停留在 `planning` 或 `submitting` 的任务会被标记为失败，避免一直显示等待。

使用 `generationMode: "materials"` 时传 `imageBase64List`（最多 4 张 JPEG/PNG），图片先上传至 APIMart，再通过 Kling V4 参考图模式提交。使用 `generationMode: "same_style"` 时传 `referenceVideoUrl` 和可选的 `referenceTitle`；小程序先调用链接解析接口取得视频地址，之后 Kling V4 参考视频的节奏、运镜和画面风格，再结合门店资料重新创作。带参考视频的任务会按 APIMart 规则额外计算输入视频时长费用。

### `POST /api/douyin/resolve`

请求 `{ "url": "抖音分享文案或 https 分享链接" }`，返回标题、作者、封面和参考视频地址。此解析器基于 MIT 许可的 [DyExtract](https://github.com/Hartcher1996/DyExtract) 自托管源码，保留了上游许可证和署名；它使用抖音非官方页面接口，平台调整后可能需要更新。此接口仅负责解析链接，不生成视频。

### `GET /api/video/status?job_id=...`

查询本地任务和可灵任务状态。任务成功时返回可灵成片链接。可灵生成结果链接有保留期限；目前后端尚未把 MP4 下载到自有对象存储。

### `GET /api/video/file?job_id=...`

把成片通过本站域名转发下载（支持 Range）。小程序“保存到手机相册”走这个地址，因此微信 `downloadFile` 合法域名只需配置你自己的域名，无需配置 APIMart 的域名。

## 当前边界

- SQLite 用于单实例本地试点；正式多商家上线前需要接入云端数据库、登录鉴权和商家数据隔离。
- 当前 API 没有登录鉴权、限流、账单控制和对象存储；不能直接公开部署。
- 图片素材库和文案历史目前保存在小程序当前设备，不会跨设备同步；选中的参考图只在提交视频任务时上传给 APIMart。
- 当前没有自动下载视频、字幕烧录、成片长期保存或超长视频拼接；Kling V4 会生成音频，但不能保证口播内容逐字准确。
- 微信小程序正式调用还需要部署可公网访问的 HTTPS 服务并配置合法域名。
- 抖音链接解析仅支持抖音 HTTPS 分享链接；短链解析依赖 Node.js 和非官方页面接口，失效时可换公开分享链接重试。视频生成要求 APIMart Key、可用额度和可用的 Kling V4 模型权限。
- 不配置 DeepSeek Key 时，内容接口使用明确标记的演示生成；不配置 APIMart Key 时，视频任务会明确失败，不会伪装成片已生成。
