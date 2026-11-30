// ============================================================
// 接口地址配置（改这里即可切换环境）
// 1) 电脑模拟器调试：http://127.0.0.1:8787
// 2) 手机真机调试：本电脑局域网 IP（手机与电脑同一 Wi-Fi）
// 3) 当前线上（腾讯云 CloudBase 云托管）：见下方 HTTPS 域名
// 4) 正式上线：可绑定备案自定义域名后改这里
// ============================================================
const API_BASE_URL = "https://aigcagent-348744-13-1507466198.sh.run.tcloudbase.com";
const STATIC_BASE_URL = "https://yoyo-d4gkv4k8n6197b378-1507466198.tcloudbaseapp.com";

function mediaUrl(path) {
  if (!path) return "";
  if (/^https?:\/\//i.test(path)) return path;
  const base = API_BASE_URL.replace(/\/$/, "");
  return base + (path.charAt(0) === "/" ? path : "/" + path);
}

function staticUrl(path) {
  if (!path) return "";
  if (/^https?:\/\//i.test(path)) return path;
  const base = STATIC_BASE_URL.replace(/\/$/, "");
  return base + (path.charAt(0) === "/" ? path : "/" + path);
}

module.exports = { API_BASE_URL, STATIC_BASE_URL, mediaUrl, staticUrl };
