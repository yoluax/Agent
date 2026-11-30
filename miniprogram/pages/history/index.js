const api = require("../../utils/request");

const LABELS = {
  planning: "整理创意",
  submitting: "提交中",
  submitted: "等待生成",
  processing: "生成中",
  succeeded: "已完成",
  failed: "失败",
};

Page({
  data: { jobs: [], loading: true, error: "" },

  onShow() {
    this.loadHistory();
  },

  async loadHistory() {
    const merchantId = "local";
    this.setData({ loading: true, error: "" });
    try {
      const result = await api.getHistory(merchantId);
      const jobs = (result.jobs || []).map((job) => ({
        ...job,
        statusLabel: LABELS[job.state] || job.state,
        title: (job.plan && job.plan.title) || "短视频创作",
        dateLabel: this.formatDate(job.createdAt),
      }));
      this.setData({ jobs });
    } catch (error) {
      this.setData({ error: error.message || "读取记录失败，请稍后重试。" });
    } finally {
      this.setData({ loading: false });
    }
  },

  formatDate(value) {
    if (!value) return "";
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return value;
    const pad = (number) => ("0" + number).slice(-2);
    return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())} ${pad(date.getHours())}:${pad(date.getMinutes())}`;
  },

  openJob(event) {
    const jobId = event.currentTarget.dataset.id;
    wx.navigateTo({ url: "/pages/produce/index?jobId=" + encodeURIComponent(jobId) });
  },

  openCreate() {
    wx.navigateTo({ url: "/pages/create/index" });
  },

  emptyAction() {
    if (this.data.error) this.loadHistory();
    else this.openCreate();
  },
});
