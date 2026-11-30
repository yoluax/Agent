const { API_BASE_URL } = require("./config");

function requestFailureMessage(error) {
  const detail = String((error && error.errMsg) || "").trim();
  if (/url not in domain list/i.test(detail)) {
    return "请求域名未通过小程序校验。开发者工具本地调试请在“详情-本地设置”启用不校验合法域名；真机需配置 HTTPS 合法域名。";
  }
  if (/timeout/i.test(detail)) {
    return "连接智能体服务超时，请确认后端已启动并检查网络。";
  }
  if (/127\.0\.0\.1|localhost/i.test(API_BASE_URL)) {
    return `无法连接本机智能体服务（${API_BASE_URL}）。请先运行 backend\\start_local.bat，并保持服务窗口开启。`;
  }
  return detail ? `网络请求失败：${detail}` : "无法连接智能体服务，请检查网络和服务地址。";
}

function request(path, options = {}) {
  const baseUrl = API_BASE_URL.replace(/\/$/, "");
  return new Promise((resolve, reject) => {
    wx.request({
      url: baseUrl + path,
      method: options.method || "GET",
      data: options.data,
      header: { "content-type": "application/json" },
      timeout: options.timeout || 20000,
      success(response) {
        const data = response.data || {};
        if (response.statusCode >= 200 && response.statusCode < 300) {
          resolve(data);
          return;
        }
        reject({
          statusCode: response.statusCode,
          message: data.error || "请求没有成功，请稍后重试。",
        });
      },
      fail(error) {
        reject({
          message: requestFailureMessage(error),
          errMsg: error.errMsg || "",
        });
      },
    });
  });
}

const encode = encodeURIComponent;

// 轮询文案异步任务结果：后端模型耗时较长，先提交拿 jobId，再定时查询。
function pollScriptStatus(jobId) {
  const startedAt = Date.now();
  const maxWaitMs = 240000;
  return new Promise((resolve, reject) => {
    const tick = () => {
      request("/api/script/status?job_id=" + encodeURIComponent(jobId), { timeout: 20000 })
        .then((res) => {
          if (res && res.status === "done") {
            resolve(res.result);
            return;
          }
          if (res && res.status === "failed") {
            reject({ message: res.error || "文案生成失败，请重试。" });
            return;
          }
          if (Date.now() - startedAt > maxWaitMs) {
            reject({ message: "文案生成超时，请稍后重试。" });
            return;
          }
          setTimeout(tick, 2000);
        })
        .catch((err) => {
          if (Date.now() - startedAt > maxWaitMs) {
            reject(err || { message: "文案生成超时，请稍后重试。" });
            return;
          }
          setTimeout(tick, 2000);
        });
    };
    tick();
  });
}

// —— 流式视频生成（SSE + 自动降级）——
// 优先用 /api/video/stream 流式接收进度；当基础库不支持流式、连接中断或网关超时时，
// 自动降级为「提交任务 + 轮询状态」，保证一定拿到成片。
// onProgress 每个阶段回调一次，resolve 时返回 done 事件数据（含 videoUrl、plan、jobId）。

// 检测微信基础库是否支持流式接收（onChunkReceived 需基础库 2.51.0+）。
function supportsStreaming() {
  try {
    const version = String((wx.getSystemInfoSync() || {}).SDKVersion || "0.0.0");
    const parts = version.split(".").map((n) => parseInt(n, 10) || 0);
    const major = parts[0] || 0;
    const minor = parts[1] || 0;
    if (major > 2) return true;
    if (major === 2 && minor > 51) return true;
    return major === 2 && minor === 51 && (parts[2] || 0) >= 0;
  } catch (error) {
    return false;
  }
}

// 查询视频任务状态（模块级，供降级轮询使用）。
function getVideoStatus(jobId) {
  return request("/api/video/status?job_id=" + encode(jobId), { timeout: 70000 });
}

// 轮询视频任务直到完成（降级与兜底共用）。
function pollVideoUntilDone(jobId, onProgress) {
  return new Promise((resolve, reject) => {
    const startedAt = Date.now();
    const maxWaitMs = 600000;
    const tick = () => {
      getVideoStatus(jobId)
        .then((result) => {
          const status = (result && result.status) || "submitted";
          const videoUrl = (result && result.video && result.video.videoUrl) || "";
          if (onProgress) {
            onProgress({
              stage: status === "succeeded" ? "done" : (status === "failed" ? "failed" : "processing"),
              jobId,
              plan: result && result.plan,
              videoUrl,
              message: (result && result.error) || "",
            });
          }
          if (status === "succeeded") {
            resolve({ stage: "done", jobId, plan: result && result.plan, videoUrl });
            return;
          }
          if (status === "failed") {
            reject({ message: (result && result.error) || "视频生成失败" });
            return;
          }
          if (Date.now() - startedAt > maxWaitMs) {
            reject({ message: "视频生成超时，请稍后重试。" });
            return;
          }
          setTimeout(tick, 5000);
        })
        .catch((error) => {
          if (Date.now() - startedAt > maxWaitMs) {
            reject(error || { message: "视频生成超时，请稍后重试。" });
            return;
          }
          setTimeout(tick, 5000);
        });
    };
    tick();
  });
}

// 非流式兜底：提交任务 + 轮询。
function generateVideoAndPoll(data, onProgress) {
  return request("/api/video/generate", { method: "POST", data, timeout: 120000 }).then((submitted) => {
    const jobId = submitted && submitted.jobId;
    if (!jobId) throw { message: "视频任务创建失败，请重试。" };
    if (onProgress) onProgress({ stage: "submitting", jobId, message: "正在提交视频生成" });
    return pollVideoUntilDone(jobId, onProgress);
  });
}

function generateVideoStream(data, onProgress) {
  // 基础库不支持流式接收，直接走非流式兜底。
  if (!supportsStreaming()) {
    return generateVideoAndPoll(data, onProgress);
  }
  const baseUrl = API_BASE_URL.replace(/\/$/, "");
  return new Promise((resolve, reject) => {
    let textBuffer = "";
    let settled = false;
    let jobId = "";

    function settle(fn, arg) {
      if (!settled) {
        settled = true;
        fn(arg);
      }
    }

    function fallback() {
      if (settled) return;
      if (jobId) {
        // 流式中断但已有 jobId：轮询续接，不重复提交。
        pollVideoUntilDone(jobId, onProgress).then(
          (result) => settle(resolve, result),
          (error) => settle(reject, error)
        );
      } else {
        // 连提交都没成功：走非流式重新提交。
        generateVideoAndPoll(data, onProgress).then(
          (result) => settle(resolve, result),
          (error) => settle(reject, error)
        );
      }
    }

    function handleText(text) {
      textBuffer += text;
      let idx;
      while ((idx = textBuffer.indexOf("\n\n")) !== -1) {
        const raw = textBuffer.slice(0, idx);
        textBuffer = textBuffer.slice(idx + 2);
        let dataStr = "";
        raw.split("\n").forEach((line) => {
          if (line.indexOf("data:") === 0) dataStr += line.slice(5).trim();
        });
        if (!dataStr) continue;
        try {
          const payload = JSON.parse(dataStr);
          if (payload.jobId) jobId = payload.jobId;
          if (onProgress) onProgress(payload);
          if (payload.stage === "done") settle(resolve, payload);
          else if (payload.stage === "failed") settle(reject, { message: payload.message || "视频生成失败" });
        } catch (error) {
          // 忽略跨 chunk 的碎片，等下一个完整事件。
        }
      }
    }

    wx.request({
      url: baseUrl + "/api/video/stream",
      method: "POST",
      data,
      header: { "content-type": "application/json" },
      timeout: 600000,
      success(response) {
        if (typeof response.onChunkReceived === "function") {
          response.onChunkReceived((chunk) => {
            handleText(bytesToUtf8(new Uint8Array(chunk.data)));
          });
        } else {
          fallback();
        }
      },
      fail() {
        fallback();
      },
      complete() {
        if (!settled) fallback();
      },
    });
  });
}

// 简易 UTF-8 解码（chunk 是 ArrayBuffer，数据量小，按完整事件解码）。

// 简易 UTF-8 解码（chunk 是 ArrayBuffer，数据量小，按完整事件解码）。
function bytesToUtf8(bytes) {
  let out = "";
  let i = 0;
  while (i < bytes.length) {
    const b = bytes[i];
    if (b < 0x80) {
      out += String.fromCharCode(b);
      i += 1;
    } else if (b < 0xE0) {
      out += String.fromCharCode(((b & 0x1f) << 6) | (bytes[i + 1] & 0x3f));
      i += 2;
    } else if (b < 0xF0) {
      out += String.fromCharCode(((b & 0x0f) << 12) | ((bytes[i + 1] & 0x3f) << 6) | (bytes[i + 2] & 0x3f));
      i += 3;
    } else {
      const cp = ((b & 0x07) << 18) | ((bytes[i + 1] & 0x3f) << 12) | ((bytes[i + 2] & 0x3f) << 6) | (bytes[i + 3] & 0x3f);
      const code = cp - 0x10000;
      out += String.fromCharCode(0xd800 + (code >> 10), 0xdc00 + (code & 0x3ff));
      i += 4;
    }
  }
  return out;
}

module.exports = {
  request,
  generateVideoStream,
  wechatLogin(code, phoneCode) {
    return request("/api/auth/wechat-login", {
      method: "POST",
      data: { code, phoneCode: phoneCode || "" },
      timeout: 20000,
    });
  },
  sendSms(phone) {
    return request("/api/auth/send-sms", {
      method: "POST",
      data: { phone },
      timeout: 15000,
    });
  },
  smsLogin(phone, code) {
    return request("/api/auth/sms-login", {
      method: "POST",
      data: { phone, code },
      timeout: 15000,
    });
  },
  getTemplates() {
    return request("/api/templates");
  },
  generateScript(data) {
    return request("/api/script", {
      method: "POST",
      data,
      timeout: 20000,
    }).then((submitted) => {
      const jobId = submitted && submitted.jobId;
      if (!jobId) {
        throw { message: "文案任务创建失败，请重试。" };
      }
      return pollScriptStatus(jobId);
    });
  },
  generateVideo(data) {
    return request("/api/video/generate", {
      method: "POST",
      data,
      timeout: 120000,
    });
  },
  generateImage(data) {
    // 异步提交：后端立即返回 jobId，生成在后台进行，结果进资产库。
    return request("/api/image/generate", {
      method: "POST",
      data,
      timeout: 20000,
    });
  },
  getAssets(merchantId) {
    return request("/api/assets?merchantId=" + encode(merchantId || "local") + "&limit=100");
  },
  getDreamsBalance(merchantId) {
    return request("/api/dreams/balance?merchantId=" + encode(merchantId || "local"));
  },
  getImageJob(jobId) {
    return request("/api/image/jobs/" + encode(jobId));
  },
  resolveDouyin(url) {
    return request("/api/douyin/resolve", {
      method: "POST",
      data: { url },
      timeout: 45000,
    });
  },
  getVideoStatus,
  getHistory(merchantId) {
    return request("/api/merchants/" + encode(merchantId) + "/history?limit=30");
  },
  getDashboard(merchantId) {
    return request("/api/merchants/" + encode(merchantId) + "/dashboard");
  },
  sendFeedback(jobId, feedbackType, note = "", metrics = {}) {
    return request("/api/video/feedback", {
      method: "POST",
      data: { jobId, feedbackType, note, metrics },
    });
  },
};
