/*
 * Self-hosted Douyin share-link resolver CLI.
 * Core parser source is MIT-licensed and retained under vendor/dyextract.
 */
const core = require("./vendor/dyextract/lib/core.js");

console.log = (...args) => process.stderr.write(args.join(" ") + "\n");
console.warn = (...args) => process.stderr.write(args.join(" ") + "\n");

let input = "";
process.stdin.setEncoding("utf8");
process.stdin.on("data", (chunk) => { input += chunk; });
process.stdin.on("end", async () => {
  try {
    const request = JSON.parse(input || "{}");
    const parsed = await core.buildParseResponse(String(request.url || ""));
    const item = parsed && parsed.payload;
    if (!item || item.success !== true || item.type !== "video" || !item.play_url) {
      throw new Error("分享链接没有解析出可用视频。");
    }
    process.stdout.write(JSON.stringify({
      success: true,
      title: item.title || "抖音视频",
      author: item.author || "",
      cover: item.cover || "",
      videoUrl: item.play_url,
      itemId: item.item_id || "",
    }));
  } catch (error) {
    process.stdout.write(JSON.stringify({
      success: false,
      error: String((error && error.message) || "抖音视频解析失败。").slice(0, 300),
    }));
    process.exitCode = 1;
  }
});
