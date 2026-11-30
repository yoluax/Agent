const { staticUrl } = require("./config");

// 模板短视频映射：key = 模板 id，value = 静态托管中的相对路径。
// 新增视频：把 <id>.mp4 上传到静态托管的 media/ 目录，再在下面加一行即可。
const VIDEO_MAP = {
  tianpin: "/media/tianpin.mp4",
};

function videoUrl(id) {
  return VIDEO_MAP[id] ? staticUrl(VIDEO_MAP[id]) : "";
}

module.exports = { VIDEO_MAP, videoUrl };
