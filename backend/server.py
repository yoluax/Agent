"""短视频智能体本地 HTTP API。仅依赖 Python 标准库。"""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import time
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock, Thread
from uuid import uuid4
from urllib.parse import parse_qs, quote, unquote, urlparse, urlsplit
from urllib.request import Request as UrlRequest, urlopen as url_open
from urllib.error import HTTPError as UrlHTTPError, URLError as UrlURLError

from agent import AgentError, generate
from apimart_video import compute_image_cost, generate_image, generate_keyframe, query_video, submit_video
import storage
from storage import StorageError
from templates import public_catalog


HOST = os.environ.get("AGENT_HOST", "127.0.0.1")
PORT = int(os.environ.get("AGENT_PORT", "8787"))
MAX_BODY_BYTES = 12 * 1024 * 1024
DOUYIN_RESOLVER = Path(__file__).resolve().parent / "douyin_resolver.js"
MEDIA_DIR = Path(__file__).resolve().parent / "media"
MEDIA_TYPES = {
    ".mp4": "video/mp4",
    ".m4v": "video/mp4",
    ".mov": "video/quicktime",
    ".webm": "video/webm",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
}

# 文案生成改为异步任务：提交后立即返回 job_id，前端轮询取结果，
# 避免长耗时模型调用撞上网关 60 秒超时。
_SCRIPT_JOBS: dict[str, dict] = {}
_SCRIPT_JOBS_LOCK = Lock()

_SMS_CODES: dict[str, dict] = {}
_SMS_LOCK = Lock()


def _sms_demo_mode() -> bool:
    return not os.environ.get("SMS_ACCESS_KEY_ID", "").strip()


def _normalize_phone(raw: str) -> str:
    digits = re.sub(r"\D", "", raw or "")
    if len(digits) == 11 and digits.startswith("1"):
        return digits
    return ""


def _send_sms_code(phone: str) -> dict:
    now = time.time()
    with _SMS_LOCK:
        record = _SMS_CODES.get(phone)
        if record and now - float(record.get("sentAt", 0)) < 60:
            raise ValueError("验证码发送过于频繁，请稍后再试。")
        code = str(uuid4().int % 1000000).zfill(6)
        _SMS_CODES[phone] = {"code": code, "sentAt": now, "expire": now + 300, "attempts": 0}
    if _sms_demo_mode():
        print(f"[SMS DEMO] {phone} -> {code}")
        return {"sent": True, "demo": True, "code": code}
    _dispatch_sms(phone, code)
    return {"sent": True, "demo": False}


def _verify_sms_code(phone: str, code: str) -> dict:
    now = time.time()
    with _SMS_LOCK:
        record = _SMS_CODES.get(phone)
        if not record or float(record.get("expire", 0)) < now:
            raise ValueError("验证码已过期，请重新获取。")
        if int(record.get("attempts", 0)) >= 5:
            raise ValueError("尝试次数过多，请重新获取验证码。")
        if str(record.get("code", "")) != str(code).strip():
            record["attempts"] = int(record.get("attempts", 0)) + 1
            raise ValueError("验证码不正确。")
        _SMS_CODES.pop(phone, None)
    digest = hashlib.md5(phone.encode("utf-8")).hexdigest()
    return {
        "uid": "10" + str(int(digest[:6], 16) % 1000000).zfill(6),
        "openid": "",
        "nickname": "微信用户",
        "phoneMasked": _mask_phone(phone),
        "vip": "灵感VIP",
        "vipExpire": "2026-11-18",
    }


def _dispatch_sms(phone: str, code: str) -> None:
    raise RuntimeError("短信服务未配置：请在服务器设置短信服务商参数（如 SMS_ACCESS_KEY_ID）。")


_WX_TOKEN_CACHE: dict[str, dict] = {}


def _wx_access_token(appid: str, secret: str) -> str:
    now = time.time()
    cached = _WX_TOKEN_CACHE.get(appid)
    if isinstance(cached, dict) and float(cached.get("expire", 0)) > now:
        return str(cached.get("token", ""))
    token_url = (
        "https://api.weixin.qq.com/cgi-bin/token?grant_type=client_credential"
        "&appid=" + quote(appid) + "&secret=" + quote(secret)
    )
    with url_open(token_url, timeout=10) as response:
        data = json.loads(response.read().decode("utf-8"))
    token = str(data.get("access_token", ""))
    expires_in = int(data.get("expires_in", 7200) or 7200)
    if token:
        _WX_TOKEN_CACHE[appid] = {"token": token, "expire": now + max(expires_in - 300, 60)}
    return token


def _wx_phone_number(access_token: str, phone_code: str) -> str:
    phone_url = "https://api.weixin.qq.com/wxa/business/getuserphonenumber?access_token=" + quote(access_token)
    body = json.dumps({"code": phone_code}).encode("utf-8")
    request = UrlRequest(phone_url, data=body, method="POST", headers={"content-type": "application/json"})
    with url_open(request, timeout=10) as response:
        data = json.loads(response.read().decode("utf-8"))
    return str((data.get("phone_info") or {}).get("phoneNumber", ""))


def _mask_phone(phone: str) -> str:
    digits = re.sub(r"\D", "", phone)
    if len(digits) == 11:
        return digits[:3] + "****" + digits[-4:]
    return ""


def _wechat_login(code: str, phone_code: str = "") -> dict:
    """用小程序登录 code 换取用户信息。配置了 WX_APPID/WX_SECRET 时走真实接口，否则返回演示账号。"""
    appid = os.environ.get("WX_APPID", "").strip()
    secret = os.environ.get("WX_SECRET", "").strip()
    if appid and secret and code:
        try:
            session_url = (
                "https://api.weixin.qq.com/sns/jscode2session?"
                "appid=" + quote(appid) + "&secret=" + quote(secret)
                + "&js_code=" + quote(code) + "&grant_type=authorization_code"
            )
            with url_open(session_url, timeout=10) as response:
                data = json.loads(response.read().decode("utf-8"))
            openid = str(data.get("openid", "")).strip()
            if openid:
                digest = hashlib.md5(openid.encode("utf-8")).hexdigest()
                phone_masked = ""
                if phone_code:
                    try:
                        token = _wx_access_token(appid, secret)
                        if token:
                            phone_masked = _mask_phone(_wx_phone_number(token, phone_code))
                    except Exception:
                        traceback.print_exc()
                return {
                    "uid": "10" + str(int(digest[:6], 16) % 1000000).zfill(6),
                    "openid": openid,
                    "nickname": "微信用户",
                    "phoneMasked": phone_masked,
                    "vip": "创客VIP",
                    "vipExpire": "2026-11-18",
                }
        except Exception:
            traceback.print_exc()
    uid = "10" + str(uuid4().int % 1000000).zfill(6)
    return {
        "uid": uid,
        "openid": "",
        "nickname": "微信用户",
        "phoneMasked": "139****" + str(uuid4().int % 9000 + 1000),
        "vip": "创客VIP",
        "vipExpire": "2026-11-18",
    }


def _run_script_job(job_id: str, payload: dict) -> None:
    try:
        result = generate("script", payload)
        with _SCRIPT_JOBS_LOCK:
            _SCRIPT_JOBS[job_id] = {"state": "done", "result": result}
    except AgentError as exc:
        with _SCRIPT_JOBS_LOCK:
            _SCRIPT_JOBS[job_id] = {"state": "failed", "error": str(exc)}
    except Exception as exc:
        traceback.print_exc()
        with _SCRIPT_JOBS_LOCK:
            _SCRIPT_JOBS[job_id] = {
                "state": "failed",
                "error": "生成异常：" + type(exc).__name__ + ": " + str(exc)[:300],
            }


def _run_image_job(job_id: str, merchant_id: str, payload: dict, dreams_cost: int) -> None:
    """后台执行异步生图：成功后写入资产库记录并扣梦想值。"""
    try:
        storage.update_image_job(job_id, state="processing")
        result = generate_image(payload)
        images = result.get("images") if isinstance(result, dict) else None
        images = images if isinstance(images, list) else []
        storage.update_image_job(
            job_id,
            state="succeeded",
            images_json=json.dumps(images, ensure_ascii=False),
        )
        # 生成成功才扣梦想值（定价留待最终确定，金额由调用方传入）
        if dreams_cost > 0:
            storage.deduct_dreams(merchant_id, dreams_cost)
    except AgentError as exc:
        storage.update_image_job(job_id, state="failed", error=str(exc)[:500])
    except Exception as exc:
        traceback.print_exc()
        storage.update_image_job(
            job_id,
            state="failed",
            error="生图异常：" + type(exc).__name__ + ": " + str(exc)[:300],
        )


def _resolve_douyin_share(raw: str) -> dict[str, str]:
    text = str(raw or "").strip()
    if not text or len(text) > 2000:
        raise AgentError("请粘贴有效的抖音分享文案或链接。")
    candidates = re.findall(r"https?://[^\s\"'<>，。]+", text)
    url = candidates[0].rstrip(".,!?;:!！?,，。)）]》") if candidates else text
    parsed = urlsplit(url)
    host = (parsed.hostname or "").lower().rstrip(".")
    allowed = (
        host == "douyin.com"
        or host.endswith(".douyin.com")
        or host == "iesdouyin.com"
        or host.endswith(".iesdouyin.com")
    )
    if parsed.scheme != "https" or not allowed or parsed.username or parsed.password:
        raise AgentError("只支持抖音 https 分享链接；请从抖音复制完整分享文案后重试。")
    if not DOUYIN_RESOLVER.is_file():
        raise AgentError("抖音解析器文件缺失，请检查 backend/vendor/dyextract。")
    command = os.environ.get("NODE_BINARY", "node").strip() or "node"
    try:
        result = subprocess.run(
            [command, str(DOUYIN_RESOLVER)],
            input=json.dumps({"url": url}, ensure_ascii=False),
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=30,
            cwd=str(DOUYIN_RESOLVER.parent),
            **({"creationflags": subprocess.CREATE_NO_WINDOW} if os.name == "nt" else {}),
        )
    except FileNotFoundError:
        raise AgentError("抖音链接解析需要 Node.js；请安装 Node.js 并重启后端。") from None
    except subprocess.TimeoutExpired:
        raise AgentError("抖音链接解析超时，请稍后重试或上传参考视频。") from None
    try:
        data = json.loads(result.stdout or "{}")
    except ValueError:
        raise AgentError("抖音解析器没有返回有效结果。") from None
    if result.returncode != 0 or not data.get("success"):
        raise AgentError(str(data.get("error") or "暂时无法解析这个抖音视频。")[:300])
    video_url = str(data.get("videoUrl") or "").strip()
    video = urlsplit(video_url)
    if video.scheme != "https" or not video.hostname or video.username or video.password:
        raise AgentError("解析器返回的视频地址不可用，请换一个公开的抖音视频链接。")
    return {
        "title": str(data.get("title") or "抖音视频")[:200],
        "author": str(data.get("author") or "")[:100],
        "cover": str(data.get("cover") or "")[:2000],
        "videoUrl": video_url,
    }


def _process_video_job(job_id: str, prompt_payload: dict[str, object], request_payload: dict[str, object]) -> None:
    """Generate a plan, optional image keyframe, and video off the request thread."""
    try:
        plan = generate("video_plan", prompt_payload)
        video_payload = dict(request_payload)
        generation_mode = str(request_payload.get("generationMode", "turbo")).strip()
        has_reference_image = bool(request_payload.get("imageBase64") or request_payload.get("imageUrl"))
        if generation_mode == "turbo" and not has_reference_image:
            storage.update_job(job_id, state="generating_image", plan_json=plan)
            video_payload["imageUrl"] = generate_keyframe(plan, prompt_payload)
        storage.update_job(job_id, state="submitting", plan_json=plan)
        video_task = submit_video(plan, video_payload)
        storage.update_job(
            job_id,
            state="submitted",
            provider_task_id=str(video_task["taskId"]),
            provider_status=str(video_task.get("status", "submitted")),
        )
    except AgentError as exc:
        try:
            storage.update_job(job_id, state="failed", error=str(exc))
        except Exception:
            pass
    except Exception:
        try:
            storage.update_job(job_id, state="failed", error="智能体处理失败，请稍后重试。")
        except Exception:
            pass


class AgentHandler(BaseHTTPRequestHandler):
    server_version = "MerchantVideoAgent/0.1"
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt: str, *args: object) -> None:
        # 不输出请求正文或密钥。
        sys.stderr.write("[%s] %s\n" % (self.log_date_time_string(), fmt % args))

    def _send(self, status: int, data: dict[str, object]) -> None:
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _serve_media(self, raw_name: str) -> None:
        name = unquote(raw_name)
        # 只允许 backend/media 下的单层文件名，避免目录穿越。
        if not name or "/" in name or "\\" in name or ".." in name:
            self._send(404, {"error": "文件不存在。"})
            return
        file_path = (MEDIA_DIR / name).resolve()
        try:
            file_path.relative_to(MEDIA_DIR.resolve())
        except ValueError:
            self._send(404, {"error": "文件不存在。"})
            return
        if not file_path.is_file():
            self._send(404, {"error": "文件不存在。"})
            return
        content_type = MEDIA_TYPES.get(file_path.suffix.lower(), "application/octet-stream")
        total = file_path.stat().st_size
        start, end = 0, total - 1
        range_header = self.headers.get("Range", "")
        if range_header.startswith("bytes="):
            spec = range_header[len("bytes="):].split(",", 1)[0]
            first, _, second = spec.partition("-")
            try:
                start = int(first) if first.strip() else 0
                end = int(second) if second.strip() else total - 1
            except ValueError:
                start, end = 0, total - 1
        start = max(0, min(start, total - 1))
        end = max(start, min(end, total - 1))
        length = end - start + 1
        self.send_response(206 if range_header else 200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(length))
        self.send_header("Accept-Ranges", "bytes")
        if range_header:
            self.send_header("Content-Range", f"bytes {start}-{end}/{total}")
        self.send_header("Cache-Control", "public, max-age=3600")
        self.end_headers()
        try:
            with file_path.open("rb") as handle:
                handle.seek(start)
                remaining = length
                while remaining > 0:
                    chunk = handle.read(min(65536, remaining))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    remaining -= len(chunk)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _proxy_video(self, video_url: str) -> None:
        """把 APIMart 成片通过本站域名转发下载，服务端只认自己的合法域名。"""
        parsed = urlsplit(video_url)
        if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
            self._send(400, {"error": "成片地址无效。"})
            return
        upstream_headers = {"User-Agent": "MerchantVideoAgent/0.1"}
        range_header = self.headers.get("Range", "")
        if range_header:
            upstream_headers["Range"] = range_header
        request = UrlRequest(video_url, headers=upstream_headers, method="GET")
        try:
            with url_open(request, timeout=120) as response:
                status = 206 if range_header and response.status == 206 else 200
                self.send_response(status)
                self.send_header("Content-Type", response.headers.get("Content-Type", "video/mp4"))
                length = response.headers.get("Content-Length")
                if length:
                    self.send_header("Content-Length", length)
                content_range = response.headers.get("Content-Range")
                if content_range:
                    self.send_header("Content-Range", content_range)
                self.send_header("Accept-Ranges", "bytes")
                self.send_header("Content-Disposition", 'attachment; filename="video.mp4"')
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                while True:
                    chunk = response.read(65536)
                    if not chunk:
                        break
                    self.wfile.write(chunk)
        except (UrlHTTPError, UrlURLError, TimeoutError, OSError):
            self._send(502, {"error": "成片下载失败，请稍后重试。"})
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _sse_send(self, event: str, data: dict[str, object]) -> None:
        """向流式响应写入一个 SSE 事件（HTTP/1.1 chunked）。"""
        payload = json.dumps(data, ensure_ascii=False)
        frame = "event: " + event + "\ndata: " + payload + "\n\n"
        raw = frame.encode("utf-8")
        self.wfile.write(("%X\r\n" % len(raw)).encode("ascii"))
        self.wfile.write(raw)
        self.wfile.write(b"\r\n")
        self.wfile.flush()

    def _sse_close(self) -> None:
        """结束 chunked 流式响应。"""
        try:
            self.wfile.write(b"0\r\n\r\n")
            self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _handle_video_stream(self, payload: dict[str, object]) -> None:
        """SSE 流式视频生成：把创意→方案→提交→生成→成片全程实时推给前端。

        与 /api/video/generate 的逻辑保持一致，只是把进度从「轮询」改成「流式推送」。
        事件统一为 `event: progress`，data 里带 stage 与阶段数据：
          planning / plan / keyframe / submitting / processing / done / failed
        """
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "keep-alive")
        self.send_header("X-Accel-Buffering", "no")
        self.end_headers()

        def emit(stage: str, **extra: object) -> None:
            try:
                self._sse_send("progress", {"stage": stage, **extra})
            except (BrokenPipeError, ConnectionResetError):
                raise

        job_id = ""
        try:
            # —— 与 /api/video/generate 相同的门店与输入准备 ——
            merchant_id = str(payload.get("merchantId", "")).strip()
            merchant_input = payload.get("merchant")
            if isinstance(merchant_input, dict):
                merchant = storage.save_merchant(merchant_input, merchant_id)
                merchant_id = merchant["id"]
            else:
                merchant_id = merchant_id or "local"
                merchant = storage.get_merchant(merchant_id)
                if merchant is None:
                    merchant = storage.save_merchant({"name": "我的门店"}, merchant_id)
                    merchant_id = merchant["id"]

            prompt_payload = dict(payload)
            prompt_payload["merchant"] = {
                key: value for key, value in merchant.items()
                if key not in {"id", "createdAt", "updatedAt"}
            }
            generation_mode = str(payload.get("generationMode", "turbo")).strip()
            if generation_mode not in {"turbo", "materials", "same_style"}:
                emit("failed", message="不支持的创作方式。")
                return
            prompt_payload["generationMode"] = generation_mode
            prompt_payload["referenceTitle"] = str(payload.get("referenceTitle", ""))[:200]
            prompt_payload["materialCount"] = len(payload.get("imageBase64List", [])) if isinstance(payload.get("imageBase64List"), list) else 0
            prompt_payload["hasReferenceImage"] = bool(payload.get("imageUrl") or payload.get("imageBase64") or prompt_payload["materialCount"])
            memory_context = storage.build_memory_context(merchant_id)
            if memory_context:
                prompt_payload["memoryContext"] = memory_context

            job = storage.create_job(merchant_id, payload)
            job_id = job["id"]

            # —— 阶段 1：生成视频方案 ——
            emit("planning", jobId=job_id, message="正在生成视频方案")
            plan = generate("video_plan", prompt_payload)
            storage.update_job(job_id, state="planning", plan_json=plan)
            emit("plan", jobId=job_id, plan=plan, message="视频方案已生成")

            # —— 阶段 2：关键帧（turbo 且无参考图时）——
            video_payload = dict(payload)
            has_reference_image = bool(payload.get("imageBase64") or payload.get("imageUrl"))
            if generation_mode == "turbo" and not has_reference_image:
                emit("keyframe", jobId=job_id, message="正在生成首帧画面")
                storage.update_job(job_id, state="generating_image", plan_json=plan)
                video_payload["imageUrl"] = generate_keyframe(plan, prompt_payload)

            # —— 阶段 3：提交视频任务 ——
            emit("submitting", jobId=job_id, message="正在提交视频生成任务")
            storage.update_job(job_id, state="submitting", plan_json=plan)
            video_task = submit_video(plan, video_payload)
            task_id = str(video_task["taskId"])
            storage.update_job(
                job_id,
                state="submitted",
                provider_task_id=task_id,
                provider_status=str(video_task.get("status", "submitted")),
            )
            emit("processing", jobId=job_id, taskId=task_id, message="视频生成中，请稍候")

            # —— 阶段 4：轮询视频状态并推送进度 ——
            while True:
                time.sleep(3)
                result = query_video(task_id)
                status = str(result.get("status", "unknown")).lower()
                video_url = str(result.get("videoUrl", "") or "")
                if any(token in status for token in ("succeed", "success", "complete", "finish", "done")) or (
                    video_url and "fail" not in status
                ):
                    storage.update_job(job_id, state="succeeded", provider_status=status, video_url=video_url)
                    emit("done", jobId=job_id, videoUrl=video_url, plan=plan, message="视频已生成")
                    return
                if any(token in status for token in ("fail", "error", "cancel", "expire", "reject")):
                    message = str(result.get("message", "") or "视频生成失败")
                    storage.update_job(job_id, state="failed", provider_status=status, error=message)
                    emit("failed", jobId=job_id, message=message)
                    return
                emit("processing", jobId=job_id, taskId=task_id, message="视频生成中，请稍候")
        except (BrokenPipeError, ConnectionResetError):
            pass
        except AgentError as exc:
            try:
                emit("failed", jobId=job_id or None, message=str(exc))
            except (BrokenPipeError, ConnectionResetError):
                pass
        except Exception:
            traceback.print_exc()
            try:
                emit("failed", jobId=job_id or None, message="智能体处理失败，请稍后重试。")
            except (BrokenPipeError, ConnectionResetError):
                pass
        finally:
            if job_id:
                try:
                    current = storage.get_job(job_id)
                    if current and current.get("state") not in {"succeeded", "failed"}:
                        storage.update_job(job_id, state="failed", error="流式连接中断，生成可能仍在后台进行。")
                except Exception:
                    pass
            self._sse_close()

    def do_OPTIONS(self) -> None:  # noqa: N802 - BaseHTTPRequestHandler API
        self.send_response(204)
        self.end_headers()

    def do_GET(self) -> None:  # noqa: N802 - BaseHTTPRequestHandler API
        parsed = urlparse(self.path)
        path = parsed.path
        if path.startswith("/media/"):
            self._serve_media(path[len("/media/"):])
            return
        if path == "/api/templates":
            self._send(200, public_catalog())
            return
        if path == "/api/script/status":
            job_id = parse_qs(parsed.query).get("job_id", [""])[0]
            with _SCRIPT_JOBS_LOCK:
                job = _SCRIPT_JOBS.get(job_id)
            if job is None:
                self._send(404, {"error": "找不到这个生成任务。"})
                return
            if job["state"] == "done":
                self._send(200, {"jobId": job_id, "status": "done", "result": job["result"]})
            elif job["state"] == "failed":
                self._send(200, {"jobId": job_id, "status": "failed", "error": job.get("error", "")})
            else:
                self._send(200, {"jobId": job_id, "status": "running"})
            return
        segments = [unquote(part) for part in path.strip("/").split("/") if part]
        if path == "/api/assets":
            merchant_id = parse_qs(parsed.query).get("merchantId", ["local"])[0] or "local"
            limit_value = parse_qs(parsed.query).get("limit", ["50"])[0]
            try:
                limit = max(1, min(100, int(limit_value)))
            except ValueError:
                limit = 50
            videos = storage.list_history(merchant_id, limit)
            images = storage.list_image_jobs(merchant_id, limit)
            assets = []
            for job in videos:
                url = str(job.get("videoUrl") or "").strip()
                if not url:
                    continue
                plan = job.get("plan") or {}
                assets.append(
                    {
                        "id": job["id"],
                        "type": "video",
                        "url": url,
                        "title": str(plan.get("title") or "").strip(),
                        "state": job["state"],
                        "createdAt": job["createdAt"],
                    }
                )
            for job in images:
                for url in (job.get("images") or []):
                    assets.append(
                        {
                            "id": job["id"],
                            "type": "image",
                            "url": str(url).strip(),
                            "title": "",
                            "state": job["state"],
                            "createdAt": job["createdAt"],
                        }
                    )
            assets.sort(key=lambda item: item.get("createdAt") or "", reverse=True)
            self._send(200, {"merchantId": merchant_id, "assets": assets})
            return
        if path == "/api/dreams/balance":
            merchant_id = parse_qs(parsed.query).get("merchantId", ["local"])[0] or "local"
            self._send(200, {"merchantId": merchant_id, "balance": storage.get_dreams_balance(merchant_id)})
            return
        if len(segments) == 4 and segments[:3] == ["api", "image", "jobs"]:
            job = storage.get_image_job(segments[3])
            if job is None:
                self._send(404, {"error": "找不到这个生图任务。"})
                return
            self._send(200, {"job": job})
            return
        if len(segments) == 3 and segments[:2] == ["api", "merchants"]:
            merchant = storage.get_merchant(segments[2])
            if merchant is None:
                self._send(404, {"error": "找不到这家商户。"})
                return
            self._send(200, {"merchant": merchant})
            return
        if len(segments) == 4 and segments[:2] == ["api", "merchants"] and segments[3] == "dashboard":
            try:
                dashboard = storage.get_dashboard(segments[2])
            except StorageError as exc:
                self._send(404, {"error": str(exc)})
                return
            self._send(200, {"dashboard": dashboard})
            return
        if len(segments) == 4 and segments[:2] == ["api", "merchants"] and segments[3] == "history":
            limit_value = parse_qs(parsed.query).get("limit", ["20"])[0]
            try:
                limit = max(1, min(50, int(limit_value)))
                history = storage.list_history(segments[2], limit)
            except ValueError:
                self._send(400, {"error": "limit 必须是 1 到 50 的整数。"})
                return
            self._send(200, {"merchantId": segments[2], "jobs": history})
            return
        if path == "/api/video/file":
            job_id = parse_qs(parsed.query).get("job_id", [""])[0]
            job = storage.get_job(job_id) if job_id else None
            video_url = str((job or {}).get("videoUrl") or "").strip()
            if not job or not video_url:
                self._send(404, {"error": "找不到可下载的成片。"})
                return
            self._proxy_video(video_url)
            return
        if path == "/api/video/status":
            query = parse_qs(parsed.query)
            job_id = query.get("job_id", [""])[0]
            if job_id:
                job = storage.get_job(job_id)
                if job is None:
                    self._send(404, {"error": "找不到这个生成任务。"})
                    return
                if job["state"] in {"succeeded", "failed"}:
                    self._send(
                        200,
                        {
                            "jobId": job_id,
                            "merchantId": job["merchantId"],
                            "status": job["state"],
                            "plan": job["plan"],
                            "video": {"status": job["state"], "videoUrl": job["videoUrl"]},
                            "error": job["error"],
                        },
                    )
                    return
                task_id = str(job.get("providerTaskId") or "")
                if not task_id:
                    self._send(200, {"jobId": job_id, "merchantId": job["merchantId"], "status": job["state"], "plan": job["plan"], "error": job["error"]})
                    return
                try:
                    provider_result = query_video(task_id)
                    provider_status = str(provider_result.get("status", "unknown")).lower()
                    provider_video = str(provider_result.get("videoUrl", "") or "")
                    if any(token in provider_status for token in ("succeed", "success", "complete", "finish", "done")) or (
                        provider_video and "fail" not in provider_status
                    ):
                        job_state = "succeeded"
                    elif any(token in provider_status for token in ("fail", "error", "cancel", "expire", "reject")):
                        job_state = "failed"
                    elif any(token in provider_status for token in ("process", "running", "generat")):
                        job_state = "processing"
                    else:
                        job_state = "submitted"
                    storage.update_job(
                        job_id,
                        state=job_state,
                        provider_status=provider_status,
                        video_url=provider_video,
                        error=provider_result.get("message", "") if job_state == "failed" else "",
                    )
                except AgentError as exc:
                    self._send(502, {"error": str(exc)})
                    return
                except StorageError as exc:
                    self._send(500, {"error": str(exc)})
                    return
                except Exception:
                    self._send(500, {"error": "查询视频任务失败，请稍后重试。"})
                    return
                self._send(
                    200,
                    {
                        "jobId": job_id,
                        "merchantId": job["merchantId"],
                        "status": job_state,
                        "plan": job["plan"],
                        "video": provider_result,
                    },
                )
                return
            task_id = query.get("task_id", [""])[0]
            try:
                result = query_video(task_id)
            except AgentError as exc:
                self._send(502, {"error": str(exc)})
                return
            except Exception:
                self._send(500, {"error": "查询视频任务失败，请稍后重试。"})
                return
            self._send(200, result)
            return
        if path != "/health":
            self._send(404, {"error": "接口不存在。"})
            return
        self._send(
            200,
            {
                "ok": True,
                "service": "merchant-short-video-agent",
                "mode": "live" if os.environ.get("AI_API_KEY", "").strip() else "demo",
            },
        )

    def do_POST(self) -> None:  # noqa: N802 - BaseHTTPRequestHandler API
        path = urlparse(self.path).path
        route_tasks = {"/api/ideas": "ideas", "/api/script": "script", "/api/review": "review"}
        is_video_generation = path == "/api/video/generate"
        is_image_generation = path == "/api/image/generate"
        is_merchant_upsert = path == "/api/merchants"
        is_video_feedback = path == "/api/video/feedback"
        is_douyin_resolve = path == "/api/douyin/resolve"
        is_wechat_login = path == "/api/auth/wechat-login"
        is_send_sms = path == "/api/auth/send-sms"
        is_sms_login = path == "/api/auth/sms-login"
        is_video_stream = path == "/api/video/stream"
        if path not in route_tasks and not is_video_generation and not is_image_generation and not is_merchant_upsert and not is_video_feedback and not is_douyin_resolve and not is_wechat_login and not is_send_sms and not is_sms_login and not is_video_stream:
            self._send(404, {"error": "接口不存在。"})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self._send(400, {"error": "请求长度无效。"})
            return
        if length <= 0 or length > MAX_BODY_BYTES:
            self._send(413 if length > MAX_BODY_BYTES else 400, {"error": "请求内容为空或超过 12 MB。"})
            return
        try:
            raw = self.rfile.read(length)
            payload = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._send(400, {"error": "请求必须是 UTF-8 JSON。"})
            return
        if not isinstance(payload, dict):
            self._send(400, {"error": "请求内容必须是 JSON 对象。"})
            return
        try:
            if is_video_stream:
                self._handle_video_stream(payload)
                return
            if is_wechat_login:
                code = str(payload.get("code", "")).strip()
                if not code:
                    self._send(400, {"error": "缺少登录 code。"})
                    return
                phone_code = str(payload.get("phoneCode", "")).strip()
                self._send(200, {"user": _wechat_login(code, phone_code)})
                return
            if is_send_sms:
                phone = _normalize_phone(str(payload.get("phone", "")))
                if not phone:
                    self._send(400, {"error": "请输入正确的手机号。"})
                    return
                try:
                    result = _send_sms_code(phone)
                except ValueError as exc:
                    self._send(429, {"error": str(exc)})
                    return
                except RuntimeError as exc:
                    self._send(500, {"error": str(exc)})
                    return
                self._send(200, result)
                return
            if is_sms_login:
                phone = _normalize_phone(str(payload.get("phone", "")))
                code = str(payload.get("code", "")).strip()
                if not phone or not code:
                    self._send(400, {"error": "请输入手机号和验证码。"})
                    return
                try:
                    user = _verify_sms_code(phone, code)
                except ValueError as exc:
                    self._send(400, {"error": str(exc)})
                    return
                self._send(200, {"user": user})
                return
            if path == "/api/script":
                job_id = uuid4().hex
                with _SCRIPT_JOBS_LOCK:
                    _SCRIPT_JOBS[job_id] = {"state": "running"}
                Thread(
                    target=_run_script_job,
                    args=(job_id, payload),
                    name="script-job-" + job_id[:8],
                    daemon=True,
                ).start()
                self._send(
                    202,
                    {
                        "jobId": job_id,
                        "status": "running",
                        "statusUrl": "/api/script/status?job_id=" + quote(job_id, safe=""),
                    },
                )
                return
            if is_douyin_resolve:
                result = _resolve_douyin_share(str(payload.get("url", "")))
                self._send(200, result)
                return
            if is_merchant_upsert:
                profile = payload.get("merchant", payload)
                merchant_id = str(payload.get("merchantId", "")).strip()
                result = storage.save_merchant(profile, merchant_id)
                self._send(200, {"merchant": result})
                return
            if is_video_feedback:
                result = storage.save_feedback(
                    str(payload.get("jobId", "")).strip(),
                    str(payload.get("feedbackType", "")).strip(),
                    str(payload.get("note", "")),
                    payload.get("metrics"),
                )
                self._send(201, {"feedback": result})
                return
            if is_image_generation:
                # 异步：创建任务后立即返回 jobId，后台线程生成，完成后进资产库并扣梦想值。
                merchant_id = str(payload.get("merchantId", "")).strip() or "local"
                size = str(payload.get("size") or "1:1")
                resolution = str(payload.get("resolution") or "1k")
                try:
                    count = int(payload.get("n") or 1)
                except (TypeError, ValueError):
                    count = 1
                dreams_cost = compute_image_cost(size, resolution, str(payload.get("quality") or "medium"), count)
                job = storage.create_image_job(merchant_id, payload, dreams_cost)
                Thread(
                    target=_run_image_job,
                    args=(job["id"], merchant_id, payload, dreams_cost),
                    name="image-job-" + job["id"][:8],
                    daemon=True,
                ).start()
                self._send(
                    202,
                    {
                        "jobId": job["id"],
                        "state": "pending",
                        "dreamsCost": dreams_cost,
                        "statusUrl": "/api/image/jobs/" + quote(job["id"], safe=""),
                    },
                )
                return
            if is_video_generation:
                merchant_id = str(payload.get("merchantId", "")).strip()
                merchant_input = payload.get("merchant")
                if isinstance(merchant_input, dict):
                    merchant = storage.save_merchant(merchant_input, merchant_id)
                    merchant_id = merchant["id"]
                else:
                    # 门店档案功能已下线：未显式提供门店时，自动复用/创建默认存档，
                    # 保证视频生成、历史与数据统计仍能正常工作。
                    merchant_id = merchant_id or "local"
                    merchant = storage.get_merchant(merchant_id)
                    if merchant is None:
                        merchant = storage.save_merchant({"name": "我的门店"}, merchant_id)
                        merchant_id = merchant["id"]
                prompt_payload = dict(payload)
                prompt_payload["merchant"] = {
                    key: value for key, value in merchant.items()
                    if key not in {"id", "createdAt", "updatedAt"}
                }
                generation_mode = str(payload.get("generationMode", "turbo")).strip()
                if generation_mode not in {"turbo", "materials", "same_style"}:
                    self._send(400, {"error": "不支持的创作方式。"})
                    return
                prompt_payload["generationMode"] = generation_mode
                prompt_payload["referenceTitle"] = str(payload.get("referenceTitle", ""))[:200]
                prompt_payload["materialCount"] = len(payload.get("imageBase64List", [])) if isinstance(payload.get("imageBase64List"), list) else 0
                prompt_payload["hasReferenceImage"] = bool(payload.get("imageUrl") or payload.get("imageBase64") or prompt_payload["materialCount"])
                memory_context = storage.build_memory_context(merchant_id)
                if memory_context:
                    prompt_payload["memoryContext"] = memory_context
                job = storage.create_job(merchant_id, payload)
                Thread(
                    target=_process_video_job,
                    args=(job["id"], prompt_payload, dict(payload)),
                    name="video-job-" + job["id"][:8],
                    daemon=True,
                ).start()
                status_url = "/api/video/status?job_id=" + quote(job["id"], safe="")
                self._send(
                    202,
                    {
                        "jobId": job["id"],
                        "merchantId": merchant_id,
                        "status": "planning",
                        "statusUrl": status_url,
                    },
                )
                return
            result = generate(route_tasks[path], payload)
        except StorageError as exc:
            self._send(400, {"error": str(exc)})
            return
        except AgentError as exc:
            if is_video_generation:
                try:
                    storage.update_job(job["id"], state="failed", error=str(exc))
                except Exception:
                    pass
            self._send(502, {"error": str(exc)})
            return
        except Exception:
            # 记录真实堆栈到服务端日志，便于排查；不向客户端暴露内部细节。
            traceback.print_exc()
            if is_video_generation and "job" in locals():
                try:
                    storage.update_job(job["id"], state="failed", error="智能体处理失败，请稍后重试。")
                except Exception:
                    pass
            self._send(500, {"error": "智能体处理失败，请稍后重试。"})
            return
        self._send(200, result)


def _lan_addresses() -> list[str]:
    addresses: list[str] = []
    try:
        import socket

        host_name = socket.gethostname()
        for info in socket.getaddrinfo(host_name, None):
            addr = info[4][0]
            if addr.count(".") == 3 and not addr.startswith("127.") and addr not in addresses:
                addresses.append(addr)
    except Exception:
        pass
    return addresses


def main() -> None:
    storage.initialize()
    server = ThreadingHTTPServer((HOST, PORT), AgentHandler)
    print(f"智能体 API 已启动：http://{HOST}:{PORT}")
    if HOST in {"0.0.0.0", ""}:
        for addr in _lan_addresses():
            print(f"  局域网/真机可访问：http://{addr}:{PORT}")
        print("  手机需与本电脑连接同一 Wi-Fi，并在微信开发者工具的真机调试中勾选“不校验合法域名”。")
    print("模式：" + ("模型 API" if os.environ.get("AI_API_KEY", "").strip() else "演示生成（尚未配置模型密钥）"))
    print("规则文件：" + str(Path(__file__).resolve().parents[1] / "agent.md"))
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n正在关闭服务…")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
