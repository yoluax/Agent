const api = require("../../utils/request");

Page({
  data: {
    jobCount: 0,
    doneCount: 0,
    doneRate: 0,
    loading: true,
  },

  onShow() {
    const merchantId = "local";
    const assets = wx.getStorageSync("merchantImageAssets:" + merchantId) || [];
    this.setData({
      assetCount: Array.isArray(assets) ? assets.length : 0,
    });
    this.loadJobs(merchantId);
  },

  async loadJobs(merchantId) {
    this.setData({ loading: true });
    try {
      const result = await api.getHistory(merchantId);
      const jobs = (result && result.jobs) || [];
      const doneCount = jobs.filter((job) => job.state === "succeeded").length;
      const jobCount = jobs.length;
      this.setData({
        jobCount,
        doneCount,
        doneRate: jobCount ? Math.round((doneCount / jobCount) * 100) : 0,
        loading: false,
      });
    } catch (error) {
      this.setData({ loading: false });
    }
  },

  openHistory() {
    wx.switchTab({ url: "/pages/history/index" });
  },
});
