const api = require("../../utils/request");

const RATIOS = [
  { id: "9:16", name: "9:16" },
  { id: "16:9", name: "16:9" },
  { id: "3:4", name: "3:4" },
  { id: "4:3", name: "4:3" },
];

const COST_MAP = { 5: 38, 10: 68, 15: 98 };

const DURATIONS = [
  { value: 5, label: "5 秒" },
  { value: 10, label: "10 秒" },
  { value: 15, label: "15 秒" },
];

const CLARITIES = [{ value: "720p", label: "720p" }];

const TALENTS = [
  { id: "t1", name: "妲己洛丽塔少女", emoji: "👩‍🎤", grad: 1 },
  { id: "t2", name: "清冷禁欲学长", emoji: "🧑‍💼", grad: 2 },
  { id: "t3", name: "清冷贵气学长", emoji: "🧑‍🎓", grad: 3 },
  { id: "t4", name: "暗夜骑士少年", emoji: "🧛", grad: 4 },
  { id: "t5", name: "甜心邻家少女", emoji: "👧", grad: 5 },
  { id: "t6", name: "高级感混血模特", emoji: "💃", grad: 6 },
];

Page({
  data: {
    statusBarHeight: 20,
    points: 10,
    images: [],
    storeName: "",
    sellText: "",
    talentTab: "assets",
    talentKeyword: "",
    talents: TALENTS,
    talentSelected: "",
    genderLabel: "性别",
    ageLabel: "年龄",
    regionLabel: "地域",
    ratios: RATIOS,
    ratio: "9:16",
    durations: DURATIONS,
    duration: 5,
    cost: COST_MAP[5],
    clarities: CLARITIES,
    model: "Seedance",
    clarity: "720p",
    openSelect: "",
    submitting: false,
  },

  onLoad() {
    let statusBarHeight = 20;
    try {
      const info = wx.getWindowInfo ? wx.getWindowInfo() : wx.getSystemInfoSync();
      statusBarHeight = info.statusBarHeight || 20;
    } catch (error) {
      statusBarHeight = 20;
    }
    const points = wx.getStorageSync("points");
    this._allTalents = TALENTS;
    this.setData({ statusBarHeight, points: typeof points === "number" ? points : 10 });
  },

  goBack() {
    wx.navigateBack({ delta: 1 });
  },

  chooseImages() {
    const remaining = 7 - this.data.images.length;
    if (remaining <= 0) {
      wx.showToast({ title: "最多上传 7 张", icon: "none" });
      return;
    }
    wx.chooseMedia({
      count: remaining,
      mediaType: ["image"],
      sourceType: ["album", "camera"],
      success: (res) => {
        const paths = (res.tempFiles || []).map((file) => file.tempFilePath);
        this.setData({ images: this.data.images.concat(paths).slice(0, 7) });
      },
    });
  },

  removeImage(event) {
    const index = Number(event.currentTarget.dataset.index);
    const images = this.data.images.slice();
    images.splice(index, 1);
    this.setData({ images });
  },

  onStoreName(event) {
    this.setData({ storeName: event.detail.value });
  },

  onSellInput(event) {
    this.setData({ sellText: event.detail.value });
  },

  aiWrite() {
    const name = this.data.storeName.trim() || "本店";
    const text = `${name}：人均不高，招牌好吃好喝，环境适合拍照打卡，位置好找，团购下单更优惠。`;
    this.setData({ sellText: text.slice(0, 200) });
    wx.showToast({ title: "AI已生成卖点，可继续修改", icon: "none" });
  },

  selectTalentTab(event) {
    this.setData({ talentTab: event.currentTarget.dataset.tab });
  },

  onTalentSearch(event) {
    const keyword = event.detail.value.trim();
    const all = this._allTalents || TALENTS;
    const talents = keyword ? all.filter((item) => item.name.indexOf(keyword) >= 0) : all;
    this.setData({ talentKeyword: event.detail.value, talents });
  },

  pickGender() {
    this.pickFilter(["全部", "女性", "男性"], "genderLabel");
  },

  pickAge() {
    this.pickFilter(["全部", "18-25", "26-35", "36+"], "ageLabel");
  },

  pickRegion() {
    this.pickFilter(["全部", "本地", "同城", "外地"], "regionLabel");
  },

  pickFilter(options, key) {
    wx.showActionSheet({
      itemList: options,
      success: (res) => {
        this.setData({ [key]: options[res.tapIndex] });
      },
    });
  },

  selectTalent(event) {
    const id = event.currentTarget.dataset.id;
    this.setData({ talentSelected: this.data.talentSelected === id ? "" : id });
  },

  selectRatio(event) {
    this.setData({ ratio: event.currentTarget.dataset.id });
  },

  toggleSelect(event) {
    const key = event.currentTarget.dataset.key;
    this.setData({ openSelect: this.data.openSelect === key ? "" : key });
  },

  closeSelect() {
    this.setData({ openSelect: "" });
  },

  selectDurationOption(event) {
    const duration = Number(event.currentTarget.dataset.value);
    this.setData({ duration, cost: COST_MAP[duration] || this.data.cost, openSelect: "" });
  },

  selectClarityOption(event) {
    this.setData({ clarity: event.currentTarget.dataset.value, openSelect: "" });
  },

  async onGenerate() {
    if (this.data.submitting) return;
    if (!this.data.images.length) {
      wx.showToast({ title: "请至少上传 1 张门店/产品图", icon: "none" });
      return;
    }
    if (!this.data.storeName.trim()) {
      wx.showToast({ title: "请填写门店名称", icon: "none" });
      return;
    }

    this.setData({ submitting: true });
    wx.showLoading({ title: "正在生成", mask: true });
    try {
      const result = await api.generateVideo({
        storeName: this.data.storeName,
        sellPoints: this.data.sellText,
        styleTemplate: "explore_shop",
        aspectRatio: this.data.ratio,
        duration: String(this.data.duration),
        model: "Seedance",
        clarity: "720p",
        talentId: this.data.talentSelected,
        imageCount: this.data.images.length,
      });
      wx.hideLoading();
      if (result && result.jobId) {
        wx.setStorageSync("latestVideoJob", {
          jobId: result.jobId,
          plan: result.plan,
          status: result.status,
          video: result.video,
        });
        wx.navigateTo({ url: "/pages/produce/index?jobId=" + encodeURIComponent(result.jobId) });
      } else {
        wx.showToast({ title: "已提交生成", icon: "none" });
      }
    } catch (error) {
      wx.hideLoading();
      wx.showModal({
        title: "生成未完成",
        content: (error && error.message) || "后端生成服务未连接，已保存你的设置。",
        showCancel: false,
      });
    } finally {
      this.setData({ submitting: false });
    }
  },
});
