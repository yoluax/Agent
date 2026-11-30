"""APIMart adapter for Kling V4 video generation."""

from __future__ import annotations

import base64
import binascii
import json
import os
import re
import time
import uuid
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlsplit
from urllib.request import Request, urlopen

from agent import AgentError


MODEL = "kling-v4"
MAX_INLINE_IMAGE_CHARS = 10 * 1024 * 1024
MAX_IMAGE_BYTES = 7 * 1024 * 1024


def _api_key() -> str:
    key = os.environ.get("APIMART_API_KEY", "").strip()
    if not key:
        raise AgentError("还没有配置 APIMART_API_KEY。请在 backend/.env 中填写 ApiMart API Key。")
    return key


def _image_api_key() -> str:
    # 文生图可用独立密钥；未填写时复用 APIMart 主密钥。
    key = os.environ.get("APIMART_IMAGE_API_KEY", "").strip()
    if key:
        return key
    return _api_key()


def _base_url() -> str:
    return (os.environ.get("APIMART_API_BASE_URL", "").strip() or "https://api.apimart.ai").rstrip("/")


def _error_message(raw: str) -> str:
    try:
        payload = json.loads(raw)
    except ValueError:
        return raw[:500]
    if isinstance(payload, dict):
        error = payload.get("error")
        if isinstance(error, dict):
            return str(error.get("message") or error.get("code") or "请求失败")[:500]
        if isinstance(error, str):
            return error[:500]
        return str(payload.get("message") or "请求失败")[:500]
    return "请求失败"


def _request(
    method: str,
    path: str,
    body: dict[str, Any] | None = None,
    *,
    raw_data: bytes | None = None,
    content_type: str = "application/json",
    api_key: str | None = None,
) -> dict[str, Any]:
    if body is not None and raw_data is not None:
        raise ValueError("只允许 JSON 或原始请求体中的一种。")
    data = raw_data if raw_data is not None else (
        json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else None
    )
    key = api_key or _api_key()
    headers = {"Authorization": "Bearer " + key, "Accept": "application/json"}
    if data is not None:
        headers["Content-Type"] = content_type
    request = Request(_base_url() + path, data=data, headers=headers, method=method)
    try:
        with urlopen(request, timeout=90) as response:
            raw = response.read().decode("utf-8")
    except HTTPError as exc:
        try:
            detail = _error_message(exc.read().decode("utf-8"))
        except Exception:
            detail = ""
        key = os.environ.get("APIMART_API_KEY", "").strip()
        if key:
            detail = detail.replace(key, "[已隐藏]")
        image_key = os.environ.get("APIMART_IMAGE_API_KEY", "").strip()
        if image_key and image_key != key:
            detail = detail.replace(image_key, "[已隐藏]")
        raise AgentError(f"APIMart API 返回 HTTP {exc.code}。{detail}") from None
    except (URLError, TimeoutError):
        raise AgentError("暂时无法连接 APIMart API，请稍后重试。") from None
    try:
        result = json.loads(raw)
    except ValueError:
        raise AgentError("APIMart API 返回格式无法识别。") from None
    if not isinstance(result, dict):
        raise AgentError("APIMart API 返回结构无效。")
    if result.get("error"):
        raise AgentError("APIMart API 请求失败：" + _error_message(raw))
    return result


def _decode_image(encoded: str) -> tuple[bytes, str, str]:
    value = str(encoded or "").strip()
    if not value:
        raise AgentError("参考图片为空，请重新选择。")
    if len(value) > MAX_INLINE_IMAGE_CHARS:
        raise AgentError("图片数据过大，请压缩图片后再上传。")
    match = re.fullmatch(r"data:image/(jpeg|jpg|png);base64,(.+)", value, flags=re.IGNORECASE | re.DOTALL)
    if match:
        value = match.group(2)
    try:
        image_bytes = base64.b64decode(value, validate=True)
    except (ValueError, binascii.Error):
        raise AgentError("图片不是有效的 JPEG 或 PNG 文件。") from None
    if len(image_bytes) > MAX_IMAGE_BYTES:
        raise AgentError("图片文件过大，请压缩后重新上传。")
    if image_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
        return image_bytes, "image/png", "reference.png"
    if image_bytes.startswith(b"\xff\xd8\xff"):
        return image_bytes, "image/jpeg", "reference.jpg"
    raise AgentError("参考图片只支持 JPEG 或 PNG 格式。")


def _upload_image(encoded: str) -> str:
    image_bytes, mime_type, filename = _decode_image(encoded)
    boundary = "----AIGCagent" + uuid.uuid4().hex
    parts = [
        ("--" + boundary + "\r\n").encode("ascii"),
        f'Content-Disposition: form-data; name="file"; filename="{filename}"\r\n'.encode("ascii"),
        f"Content-Type: {mime_type}\r\n\r\n".encode("ascii"),
        image_bytes,
        ("\r\n--" + boundary + "--\r\n").encode("ascii"),
    ]
    result = _request(
        "POST",
        "/v1/uploads/images?retention_days=3",
        raw_data=b"".join(parts),
        content_type="multipart/form-data; boundary=" + boundary,
    )
    image_url = str(result.get("url") or "").strip()
    parsed = urlsplit(image_url)
    if parsed.scheme != "https" or not parsed.hostname:
        raise AgentError("APIMart 图片上传没有返回可用的 HTTPS 地址。")
    return image_url


def _image_url(raw_value: str, direct_url: str = "") -> str:
    url = str(direct_url or "").strip()
    if url:
        parsed = urlsplit(url)
        if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
            raise AgentError("图片链接必须是可由 APIMart 访问的 HTTPS 公网链接。")
        return url
    return _upload_image(raw_value)


def _public_video_url(value: str) -> str:
    url = str(value or "").strip()
    parsed = urlsplit(url)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise AgentError("参考视频需要可由 APIMart 访问的 HTTPS 公网链接。")
    return url


def _build_prompt(plan: dict[str, Any], duration: int) -> str:
    scenes: list[str] = []
    elapsed = 0
    shots = plan.get("shots")
    if isinstance(shots, list):
        for shot in shots:
            if not isinstance(shot, dict):
                continue
            try:
                shot_duration = max(1, int(shot.get("durationSeconds", 1)))
            except (TypeError, ValueError):
                shot_duration = 1
            description = str(shot.get("prompt") or "").strip()
            if description:
                scenes.append(f"{elapsed}–{elapsed + shot_duration}秒：{description}")
                elapsed += shot_duration
    if not scenes:
        prompt = str(plan.get("videoPrompt") or "").strip()
    else:
        prompt = "；".join(scenes)
    title = str(plan.get("title") or "").strip()
    hook = str(plan.get("openingHook") or "").strip()
    intro = f"生成一条9:16竖屏、约{duration}秒的门店获客短视频。"
    if title:
        intro += f"主题：{title}。"
    if hook:
        intro += f"开场钩子：{hook}。"
    continuity = "镜头按时间顺序自然衔接，人物、服装、商品和门店保持一致；画面有节奏变化，结尾落到具体的到店兴趣。"
    audio = "生成与画面匹配的自然对白、环境声和音效。"
    combined = "".join((intro, prompt, "。", continuity, audio))
    return combined[:12000]


def _build_image_prompt(plan: dict[str, Any], prompt_payload: dict[str, Any]) -> str:
    merchant = prompt_payload.get("merchant")
    merchant = merchant if isinstance(merchant, dict) else {}
    shots = plan.get("shots")
    first_shot = shots[0] if isinstance(shots, list) and shots and isinstance(shots[0], dict) else {}
    scene = str(first_shot.get("prompt") or "").strip()
    style = str(prompt_payload.get("visualStyle") or "").strip()
    hook = str(plan.get("openingHook") or "").strip()
    category = str(merchant.get("category") or "本地生活").strip()
    signature = str(merchant.get("signature") or merchant.get("offer") or "").strip()
    details = [
        "为一条商家获客短视频生成首帧关键画面，竖屏9:16，画面具有短视频开头的视觉吸引力。",
        f"门店类型：{category}。" if category else "",
        f"招牌商品或服务：{signature}。" if signature else "",
        f"开场看点：{hook}。" if hook else "",
        f"首镜画面：{scene}。" if scene else "",
        f"画面风格：{style}。" if style else "",
        "单张完整画面，不要拼图、分镜板或海报排版；主体清晰，构图适合竖屏手机观看，保留自然空间供后续镜头运动。",
        "不要生成文字、字幕、价格、地址、商标或水印。",
    ]
    return "".join(details)[:12000]


def generate_keyframe(plan: dict[str, Any], prompt_payload: dict[str, Any]) -> str:
    """Generate one keyframe and wait for APIMart's image task to finish.

    按用户选择的规格生成：比例（aspectRatio/size）、清晰度（resolution）、画质（quality）。
    用户未选择时回落到环境变量默认值。
    """
    model = os.environ.get("APIMART_IMAGE_MODEL", "gpt-image-2.5-flare").strip() or "gpt-image-2.5-flare"
    size = str(
        prompt_payload.get("aspectRatio")
        or prompt_payload.get("size")
        or os.environ.get("APIMART_IMAGE_SIZE", "9:16")
    ).strip() or "9:16"
    if size not in {"9:16", "16:9", "1:1", "4:3", "3:4"}:
        size = "9:16"
    resolution = str(
        prompt_payload.get("resolution") or os.environ.get("APIMART_IMAGE_RESOLUTION", "2k")
    ).strip().lower() or "2k"
    if resolution not in {"1k", "2k", "4k"}:
        resolution = "2k"
    quality = _QUALITY_MAP.get(
        str(prompt_payload.get("quality") or os.environ.get("APIMART_IMAGE_QUALITY", "medium")).strip().lower(),
        "medium",
    )
    image_key = _image_api_key()

    response = _request("POST", "/v1/images/generations", {
        "model": model,
        "prompt": _build_image_prompt(plan, prompt_payload),
        "n": 1,
        "size": size,
        "resolution": resolution,
        "quality": quality,
    }, api_key=image_key)
    task = _task_data(response)
    task_id = task.get("task_id") or task.get("id")
    if not task_id:
        raise AgentError("APIMart 文生图已响应，但没有返回图片任务 ID。")

    for _ in range(100):
        time.sleep(3)
        status_response = _request("GET", "/v1/tasks/" + quote(str(task_id), safe=""), api_key=image_key)
        task = _task_data(status_response)
        status = str(task.get("status") or "").strip().lower()
        if any(token in status for token in ("fail", "error", "cancel", "expire", "reject")):
            error = task.get("error")
            if isinstance(error, dict):
                error = error.get("message") or error.get("code")
            raise AgentError("APIMart 文生图失败：" + str(error or task.get("message") or "请稍后重试。")[:300])
        done = any(token in status for token in ("complete", "succeed", "success", "finish", "done", "ready"))
        image_url = _extract_image_url(task)
        if image_url:
            return image_url
        if done:
            raise AgentError("APIMart 文生图任务完成，但没有返回可用图片地址。")

    raise AgentError("文生图等待超时，请稍后查看任务或重新生成。")


def _extract_image_url(task: dict[str, Any]) -> str:
    """从多种返回结构里尽量取出第一张可用 https 图片地址。"""
    candidates: list[Any] = []
    result = task.get("result")
    if isinstance(result, dict):
        candidates.append(result.get("images"))
        candidates.append(result.get("image_url"))
        candidates.append(result.get("url"))
        candidates.append(result.get("output"))
    elif isinstance(result, list):
        candidates.append(result)
    candidates.append(task.get("images"))
    candidates.append(task.get("image_url"))
    candidates.append(task.get("url"))
    for candidate in candidates:
        url = _first_https(candidate)
        if url:
            return url
    return ""


def _first_https(value: Any) -> str:
    if isinstance(value, str):
        parsed = urlsplit(value.strip())
        if parsed.scheme == "https" and parsed.hostname and not parsed.username and not parsed.password:
            return value.strip()
        return ""
    if isinstance(value, dict):
        for key in ("url", "image_url", "imageUrl", "src"):
            found = _first_https(value.get(key))
            if found:
                return found
        for nested in value.values():
            found = _first_https(nested)
            if found:
                return found
        return ""
    if isinstance(value, list):
        for item in value:
            found = _first_https(item)
            if found:
                return found
    return ""


def _task_data(result: dict[str, Any]) -> dict[str, Any]:
    data = result.get("data")
    if isinstance(data, dict):
        return data
    if isinstance(data, list):
        task = next((item for item in data if isinstance(item, dict)), None)
        if task:
            return task
    return result


def _collect_urls(value: Any, urls: list[str]) -> None:
    if isinstance(value, str):
        url = _first_https(value)
        if url and url not in urls:
            urls.append(url)
    elif isinstance(value, dict):
        for nested in value.values():
            _collect_urls(nested, urls)
    elif isinstance(value, list):
        for item in value:
            _collect_urls(item, urls)


def _extract_image_urls(task: dict[str, Any]) -> list[str]:
    urls: list[str] = []
    result = task.get("result")
    if result is not None:
        _collect_urls(result, urls)
    if not urls:
        _collect_urls(task.get("images"), urls)
        _collect_urls(task.get("image_url"), urls)
        _collect_urls(task.get("url"), urls)
    return urls[:4]


_QUALITY_MAP = {"low": "low", "medium": "medium", "high": "high"}

# —— 梦想值费用计算（定价框架，金额可配置，留待最终定价）——
DREAM_COST_BASE = int(os.environ.get("DREAM_COST_BASE", "1"))


def compute_image_cost(size: str, resolution: str, quality: str, n: int) -> int:
    """按规格计算生图梦想值消耗。

    定价框架：基础价 × 清晰度系数 × 画质系数 × 数量。
    具体金额留待最终定价，当前用 DREAM_COST_BASE（默认 1）做占位。
    """
    base = max(0, DREAM_COST_BASE)
    resolution_factor = {"1k": 1, "2k": 2, "4k": 4}.get(str(resolution or "").lower(), 1)
    quality_factor = {"low": 1.0, "medium": 1.5, "high": 2.0}.get(str(quality or "").lower(), 1.0)
    try:
        count = max(1, min(4, int(n)))
    except (TypeError, ValueError):
        count = 1
    return int(round(base * resolution_factor * quality_factor * count))


def generate_image(raw_payload: dict[str, Any]) -> dict[str, Any]:
    """通用文生图 / 图生图：提交 APIMart 图片任务并等待结果，返回图片地址列表。"""
    prompt = str(raw_payload.get("prompt") or "").strip()
    if len(prompt) < 5:
        raise AgentError("图片提示词至少需要 5 个字符。")
    model = str(raw_payload.get("model") or os.environ.get("APIMART_IMAGE_MODEL", "gpt-image-2.5-flare")).strip() or "gpt-image-2.5-flare"
    size = str(raw_payload.get("size") or "1:1").strip() or "1:1"
    resolution = str(raw_payload.get("resolution") or "1k").strip().lower() or "1k"
    if resolution not in {"1k", "2k", "4k"}:
        resolution = "1k"
    quality = _QUALITY_MAP.get(str(raw_payload.get("quality") or "medium").strip().lower(), "medium")
    try:
        n = int(raw_payload.get("n") or 1)
    except (TypeError, ValueError):
        n = 1
    n = max(1, min(4, n))
    image_key = _image_api_key()

    body: dict[str, Any] = {
        "model": model,
        "prompt": prompt[:4000],
        "n": n,
        "size": size,
        "resolution": resolution,
        "quality": quality,
    }
    reference = raw_payload.get("referenceImage")
    if reference:
        body["image_urls"] = [_image_url(str(reference), str(raw_payload.get("referenceImageUrl") or ""))]

    response = _request("POST", "/v1/images/generations", body, api_key=image_key)
    task = _task_data(response)
    task_id = task.get("task_id") or task.get("id")
    if not task_id:
        raise AgentError("APIMart 生图已响应，但没有返回图片任务 ID。")

    for _ in range(60):
        time.sleep(2)
        status_response = _request("GET", "/v1/tasks/" + quote(str(task_id), safe=""), api_key=image_key)
        task = _task_data(status_response)
        status = str(task.get("status") or "").strip().lower()
        if any(token in status for token in ("fail", "error", "cancel", "expire", "reject")):
            error = task.get("error")
            if isinstance(error, dict):
                error = error.get("message") or error.get("code")
            raise AgentError("APIMart 生图失败：" + str(error or task.get("message") or "请稍后重试。")[:300])
        images = _extract_image_urls(task)
        if images:
            return {"images": images, "taskId": str(task_id)}
        if any(token in status for token in ("complete", "succeed", "success", "finish", "done", "ready")):
            raise AgentError("APIMart 生图完成，但没有返回可用图片地址。")

    raise AgentError("生图等待超时，请稍后重试。")


def submit_video(plan: dict[str, Any], raw_payload: dict[str, Any]) -> dict[str, Any]:
    try:
        duration = int(plan.get("durationSeconds", raw_payload.get("duration", 15)))
    except (TypeError, ValueError):
        duration = 15
    duration = max(3, min(30, duration))
    # 用户选择的清晰度/比例优先，环境变量只做默认。
    resolution = str(
        raw_payload.get("resolution") or os.environ.get("APIMART_VIDEO_RESOLUTION", "720p")
    ).strip().lower()
    if resolution not in {"720p", "1080p"}:
        resolution = "720p"
    aspect_ratio = str(
        raw_payload.get("aspectRatio") or raw_payload.get("ratio") or "9:16"
    ).strip() or "9:16"
    if aspect_ratio not in {"9:16", "16:9", "1:1"}:
        aspect_ratio = "9:16"

    generation_mode = str(raw_payload.get("generationMode", "turbo")).strip()
    body: dict[str, Any] = {
        "model": MODEL,
        "prompt": _build_prompt(plan, duration),
        "resolution": resolution,
        "duration": duration,
        "aspect_ratio": aspect_ratio,
    }

    if generation_mode == "same_style":
        video_url = _public_video_url(str(raw_payload.get("referenceVideoUrl", "")))
        body["video_urls"] = [video_url]
        body["omni_reference_task_type"] = "reference"
        body["prompt"] = (
            "参考 @Video1 的镜头节奏、运镜和视觉风格，结合门店方案重新创作，不照搬原视频的人物、对白、音乐或标识。"
            + body["prompt"]
        )[:12000]
    elif generation_mode == "materials":
        image_values = raw_payload.get("imageBase64List")
        if not isinstance(image_values, list) or not image_values:
            raise AgentError("请至少选择一张门店照片。")
        if len(image_values) > 4:
            raise AgentError("一次最多选择4张门店照片。")
        urls = [_upload_image(str(value or "")) for value in image_values]
        body["image_with_roles"] = [
            {"url": url, "role": "reference_image"}
            for url in urls
        ]
        body["omni_reference_task_type"] = "reference"
        body["prompt"] = (
            "把 @Image1 等参考图中的门店、商品或服务自然融入剧情，保留主要外观特征。"
            + body["prompt"]
        )[:12000]
    else:
        image_url = _image_url(
            str(raw_payload.get("imageBase64", "")),
            str(raw_payload.get("imageUrl", "")),
        ) if raw_payload.get("imageBase64") or raw_payload.get("imageUrl") else ""
        if image_url:
            body["image_urls"] = [image_url]

    result = _request("POST", "/v1/videos/generations", body)
    data = _task_data(result)
    task_id = data.get("task_id") or data.get("id") or result.get("task_id") or result.get("id")
    if not task_id:
        raise AgentError("APIMart 已响应，但没有返回视频任务 ID。")
    return {
        "taskId": str(task_id),
        "status": str(data.get("status") or result.get("status") or "pending"),
        "model": MODEL,
        "resolution": resolution,
        "aspectRatio": aspect_ratio,
        "durationSeconds": duration,
        "generationMode": generation_mode,
        "requestId": result.get("request_id"),
    }


def _video_result_url(data: dict[str, Any]) -> str:
    candidates = [data.get("result"), data.get("output"), data.get("videos")]
    for candidate in candidates:
        if isinstance(candidate, dict):
            candidate = candidate.get("videos") or candidate.get("video") or candidate.get("url")
        if isinstance(candidate, list):
            for item in candidate:
                if isinstance(item, dict):
                    url = item.get("url") or item.get("video_url")
                    if isinstance(url, list) and url:
                        url = url[0]
                    if url:
                        return str(url)
                elif isinstance(item, str) and item.startswith("https://"):
                    return item
        elif isinstance(candidate, str) and candidate.startswith("https://"):
            return candidate
    url = data.get("video_url") or data.get("url")
    if isinstance(url, list):
        url = url[0] if url else ""
    return str(url or "")


def query_video(task_id: str) -> dict[str, Any]:
    task_id = str(task_id).strip()
    if not task_id or len(task_id) > 200:
        raise AgentError("task_id 无效。")
    result = _request("GET", "/v1/videos/generations/" + quote(task_id, safe=""))
    data = _task_data(result)
    error = data.get("error")
    message = str(error.get("message") if isinstance(error, dict) else error or data.get("message") or "")
    return {
        "taskId": str(data.get("task_id") or data.get("id") or task_id),
        "status": str(data.get("status") or "unknown"),
        "message": message,
        "videoUrl": _video_result_url(data),
        "requestId": result.get("request_id"),
    }
