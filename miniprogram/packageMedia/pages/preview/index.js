const { staticUrl } = require("../../../utils/config");

Page({
  data: {
    src: staticUrl("/media/tianpin.mp4"),
    statusBarHeight: 20,
  },

  onLoad(options) {
    let statusBarHeight = 20;
    try {
      const info = wx.getWindowInfo ? wx.getWindowInfo() : wx.getSystemInfoSync();
      statusBarHeight = info.statusBarHeight || 20;
    } catch (error) {
      statusBarHeight = 20;
    }
    let src = staticUrl("/media/tianpin.mp4");
    if (options && options.src) {
      try {
        src = decodeURIComponent(options.src);
      } catch (error) {
        src = options.src;
      }
    }
    this.setData({ src, statusBarHeight });
  },

  goBack() {
    wx.navigateBack({ delta: 1 });
  },

  useTemplate() {
    wx.navigateTo({ url: "/pages/explore/index" });
  },

  onVideoError(event) {
    const detail = event && event.detail ? event.detail : {};
    wx.showModal({
      title: "视频播放失败",
      content: (detail.errMsg || "无法加载视频") + "\n" + this.data.src,
      showCancel: false,
    });
  },
});
