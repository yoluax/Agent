const api = require("../../utils/request");

const STATUS_LABELS = {
  pending: "图片生成任务已发起，正在处理",
  processing: "图片生成任务已发起，正在处理",
  succeeded: "图片已生成",
  failed: "生成失败",
};

Page({
  data: {
    jobId: "",
    state: "pending",
    statusLabel: "图片生成任务已发起，正在处理",
    images: [],
    error: "",
    savingImage: false,
  },

  onLoad(options) {
    const jobId = decodeURIComponent(options.jobId || "");
    this.setData({ jobId });
    this.refreshStatus();
  },

  onShow() {
    if (this.data.jobId && !["succeeded", "failed"].includes(this.data.state)) {
      this.startPolling();
    }
  },

  onHide() { this.stopPolling(); },
  onUnload() { this.stopPolling(); },

  startPolling() {
    this.stopPolling();
    this._pollTimer = setInterval(() => this.refreshStatus(), 3000);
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
      const result = await api.getImageJob(this.data.jobId);
      const job = result && result.job;
      if (!job) throw new Error("找不到任务");
      const state = job.state || "pending";
      const images = Array.isArray(job.images) ? job.images : [];
      this.setData({
        state,
        statusLabel: STATUS_LABELS[state] || "图片生成中",
        images,
        error: job.error || "",
      });
      if (state === "succeeded" || state === "failed") this.stopPolling();
    } catch (error) {
      this.setData({ statusLabel: "暂时无法更新进度" });
    } finally {
      this._polling = false;
    }
  },

  previewImage(event) {
    const index = Number(event.currentTarget.dataset.index);
    const cur = this.data.images[index];
    if (cur) wx.previewImage({ current: cur, urls: this.data.images });
  },

  saveImage(event) {
    const index = Number(event.currentTarget.dataset.index);
    const url = this.data.images[index];
    if (!url || this.data.savingImage) return;
    this.setData({ savingImage: true });
    wx.showLoading({ title: "正在下载", mask: true });
    wx.downloadFile({
      url,
      success: (res) => {
        if (res.statusCode !== 200 || !res.tempFilePath) {
          wx.hideLoading();
          this.setData({ savingImage: false });
          wx.showToast({ title: "下载失败", icon: "none" });
          return;
        }
        wx.saveImageToPhotosAlbum({
          filePath: res.tempFilePath,
          success: () => {
            wx.hideLoading();
            this.setData({ savingImage: false });
            wx.showToast({ title: "已保存到相册", icon: "success" });
          },
          fail: (err) => {
            wx.hideLoading();
            this.setData({ savingImage: false });
            const detail = String((err && err.errMsg) || "");
            if (/auth|authorize|permission/i.test(detail)) {
              wx.showModal({
                title: "需要相册权限",
                content: "保存需要相册权限，请去设置开启。",
                confirmText: "去设置",
                success: (r) => { if (r.confirm) wx.openSetting(); },
              });
            } else {
              wx.showToast({ title: "保存失败，请重试", icon: "none" });
            }
          },
        });
      },
      fail: () => {
        wx.hideLoading();
        this.setData({ savingImage: false });
        wx.showToast({ title: "下载失败，请检查网络", icon: "none" });
      },
    });
  },

  goGallery() {
    wx.switchTab({ url: "/pages/gallery/index" });
  },

  createAnother() {
    wx.redirectTo({ url: "/pages/image_diy/index" });
  },
});
