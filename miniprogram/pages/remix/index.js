const api = require("../../utils/request");

Page({
  data: {
    merchant: null,
    shareText: "",
    source: null,
    resolving: false,
    submitting: false,
    goal: "把参考视频的节奏和画面风格，改编成吸引附近顾客到店的门店剧情",
  },

  onLoad() {
    const merchant = wx.getStorageSync("merchantProfile") || { id: "local", name: "默认门店" };
    this.setData({ merchant });
  },

  onShareInput(event) {
    this.setData({ shareText: event.detail.value, source: null });
  },

  onGoalInput(event) {
    this.setData({ goal: event.detail.value });
  },

  pasteClipboard() {
    wx.getClipboardData({
      success: (result) => {
        const shareText = String(result.data || "");
        if (!shareText) {
          wx.showToast({ title: "剪贴板里没有内容", icon: "none" });
          return;
        }
        this.setData({ shareText, source: null });
      },
      fail: () => wx.showToast({ title: "读取剪贴板失败，请长按粘贴", icon: "none" }),
    });
  },

  async resolveLink() {
    if (this.data.resolving) return;
    if (!this.data.shareText.trim()) {
      wx.showToast({ title: "先粘贴抖音分享文案或链接", icon: "none" });
      return;
    }
    this.setData({ resolving: true });
    wx.showLoading({ title: "正在解析视频", mask: true });
    try {
      const source = await api.resolveDouyin(this.data.shareText.trim());
      if (!source.videoUrl) throw new Error("没有解析出可用视频，请换一个分享链接。");
      this.setData({ source });
      wx.hideLoading();
    } catch (error) {
      wx.hideLoading();
      wx.showModal({ title: "视频解析失败", content: error.message || "请确认后端已启动，再试一次。", showCancel: false });
    } finally {
      this.setData({ resolving: false });
    }
  },

  async generateRemix() {
    if (this.data.submitting) return;
    if (!this.data.source || !this.data.source.videoUrl) {
      wx.showToast({ title: "先解析一个抖音视频", icon: "none" });
      return;
    }
    this.setData({ submitting: true });
    wx.showLoading({ title: "正在为门店构思同款", mask: true });
    try {
      const result = await api.generateVideo({
        merchantId: this.data.merchant.id,
        generationMode: "same_style",
        referenceVideoUrl: this.data.source.videoUrl,
        referenceTitle: this.data.source.title || "",
        goal: this.data.goal.trim() || "改编成吸引附近顾客到店的门店剧情",
        styleTemplate: "local_meme",
        visualStyle: "recommend",
        duration: "15",
        aspectRatio: "9:16",
      });
      wx.setStorageSync("latestVideoJob", { jobId: result.jobId, status: result.status });
      wx.hideLoading();
      wx.navigateTo({ url: "/pages/produce/index?jobId=" + encodeURIComponent(result.jobId) });
    } catch (error) {
      wx.hideLoading();
      wx.showModal({ title: "同款视频没有提交", content: error.message || "请稍后重试。", showCancel: false });
    } finally {
      this.setData({ submitting: false });
    }
  },
});
