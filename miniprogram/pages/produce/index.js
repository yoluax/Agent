const api = require("../../utils/request");
const { API_BASE_URL } = require("../../utils/config");

const STATUS_LABELS = {
  planning: "正在整理创意",
  submitting: "正在提交视频生成",
  submitted: "已提交，等待生成",
  processing: "视频生成中",
  succeeded: "视频已生成",
  failed: "生成失败",
};

Page({
  data: {
    jobId: "",
    plan: null,
    status: "submitted",
    statusLabel: "正在查询任务",
    videoUrl: "",
    error: "",
    feedbackSent: false,
    feedbackBusy: false,
    savingVideo: false,
  },

  onLoad(options) {
    const jobId = decodeURIComponent(options.jobId || "");
    const latest = wx.getStorageSync("latestVideoJob");
    this.setData({
      jobId,
      plan: latest && latest.jobId === jobId ? latest.plan : null,
      status: latest && latest.jobId === jobId ? latest.status : "submitted",
      statusLabel: STATUS_LABELS[latest && latest.jobId === jobId ? latest.status : "submitted"],
    });
    this.refreshStatus();
  },

  onShow() {
    if (this.data.jobId && !["succeeded", "failed"].includes(this.data.status)) this.startPolling();
  },

  onHide() {
    this.stopPolling();
  },

  onUnload() {
    this.stopPolling();
  },

  startPolling() {
    this.stopPolling();
    this._pollTimer = setInterval(() => this.refreshStatus(), 5000);
  },

  stopPolling() {
    if (this._pollTimer) {
      clearInterval(this._pollTimer);
      this._pollTimer = null;
    }
  },

  async refreshStatus() {
    if (!this.data.jobId || this._polling) return;
    this._polling = true;
    try {
      const result = await api.getVideoStatus(this.data.jobId);
      const videoUrl = (result.video && result.video.videoUrl) || "";
      const status = result.status || "submitted";
      this.setData({
        plan: result.plan || this.data.plan,
        status,
        statusLabel: STATUS_LABELS[status] || "视频处理中",
        videoUrl,
        error: result.error || (status === "failed" && result.video ? result.video.message : "") || "",
      });
      if (status === "succeeded" || status === "failed") this.stopPolling();
    } catch (error) {
      this.setData({ statusLabel: "暂时无法更新进度" });
    } finally {
      this._polling = false;
    }
  },

  async sendFeedback(event) {
    if (this.data.feedbackBusy || this.data.feedbackSent) return;
    const feedbackType = event.currentTarget.dataset.type;
    this.setData({ feedbackBusy: true });
    try {
      await api.sendFeedback(this.data.jobId, feedbackType);
      this.setData({ feedbackSent: true });
      wx.showToast({ title: "收到，会参考你的反馈", icon: "none" });
    } catch (error) {
      wx.showToast({ title: error.message || "反馈没能保存", icon: "none" });
    } finally {
      this.setData({ feedbackBusy: false });
    }
  },

  copyCaption() {
    const caption = this.data.plan && this.data.plan.caption;
    if (!caption) return;
    wx.setClipboardData({ data: caption });
  },

  saveVideo() {
    if (this.data.savingVideo) return;
    if (!this.data.videoUrl) {
      wx.showToast({ title: "视频还没生成完成", icon: "none" });
      return;
    }
    this.setData({ savingVideo: true });
    wx.showLoading({ title: "正在下载视频", mask: true });

    const saveToAlbum = (filePath) => {
      wx.saveVideoToPhotosAlbum({
        filePath,
        success: () => wx.showToast({ title: "已保存到相册", icon: "success" }),
        fail: (error) => {
          const detail = String((error && error.errMsg) || "");
          if (/auth|authorize|permission/i.test(detail)) {
            wx.showModal({
              title: "需要相册权限",
              content: "保存视频需要访问手机相册，请重新打开并允许权限。",
              confirmText: "去设置",
              success: (result) => {
                if (result.confirm) wx.openSetting();
              },
            });
          } else if (/cancel/i.test(detail)) {
            wx.showToast({ title: "已取消保存", icon: "none" });
          } else {
            wx.showModal({ title: "保存失败", content: "请稍后重试，或裁剪视频长度后再保存。", showCancel: false });
          }
        },
        complete: () => {
          wx.hideLoading();
          this.setData({ savingVideo: false });
        },
      });
    };

    wx.downloadFile({
      url: API_BASE_URL.replace(/\/$/, "") + "/api/video/file?job_id=" + encodeURIComponent(this.data.jobId),
      success: (download) => {
        if (download.statusCode !== 200 || !download.tempFilePath) {
          wx.hideLoading();
          this.setData({ savingVideo: false });
          wx.showToast({ title: "视频下载失败，请稍后重试", icon: "none" });
          return;
        }
        saveToAlbum(download.tempFilePath);
      },
      fail: (error) => {
        wx.hideLoading();
        this.setData({ savingVideo: false });
        const detail = String((error && error.errMsg) || "");
        if (/url not in domain list/i.test(detail)) {
          wx.showModal({
            title: "下载域名未配置",
            content: "当前视频地址域名未加入小程序下载合法域名。正式版需在后台配置 downloadFile 合法域名。",
            showCancel: false,
          });
          return;
        }
        wx.showToast({ title: "视频下载失败，请检查网络", icon: "none" });
      },
    });
  },

  copyVideoUrl() {
    if (!this.data.videoUrl) return;
    wx.setClipboardData({
      data: this.data.videoUrl,
      success: () => wx.showToast({ title: "成片链接已复制", icon: "none" }),
    });
  },

  previewVideo() {
    if (!this.data.videoUrl) return;
    wx.previewMedia({
      sources: [{ url: this.data.videoUrl, type: "video" }],
      current: 0,
    });
  },

  createAnother() {
    wx.redirectTo({ url: "/pages/create/index" });
  },

  onShareAppMessage() {
    return {
      title: (this.data.plan && this.data.plan.title) || "看看这条门店短视频",
      path: "/pages/home/index",
    };
  },
});
