const { videoUrl } = require("../../utils/media");

// 「热门应用」：优先映射到你现有的创作方式，没有对应能力的一律「即将上线」。
const APPS = [
  { id: "explore", name: "探店视频", desc: "第一视角逛店发现亮点", emoji: "🏠", grad: 1, action: "create", template: "explore_shop" },
  { id: "trend", name: "同城爆流", desc: "本地梗 + 门店剧情", emoji: "🔥", grad: 2, action: "localTrend" },
  { id: "selling", name: "AI剧情带货", desc: "把卖点演进故事里", emoji: "🛒", grad: 3, action: "create", template: "story_selling" },
  { id: "remix", name: "一键生同款", desc: "粘贴抖音分享即可", emoji: "✨", grad: 5, action: "remix" },
  { id: "image_style", name: "图片剪同款", desc: "上传参考照片，AI生成同款风格", emoji: "📷", grad: 4, action: "image_style" },
  { id: "absurd", name: "荒诞喜剧", desc: "离谱但好懂的笑点", emoji: "😂", grad: 2, action: "create", template: "absurd_comedy" },
  { id: "twist", name: "反转短剧", desc: "先埋线索再反转", emoji: "🎭", grad: 1, action: "create", template: "twist_drama" },
  { id: "persona", name: "老板人设", desc: "围绕人物做连续故事", emoji: "🧑‍🍳", grad: 3, action: "create", template: "owner_persona" },
  { id: "sensory", name: "感官冲击", desc: "食欲与体验拉满", emoji: "🍗", grad: 4, action: "create", template: "sensory_experience" },
  { id: "pov", name: "顾客共鸣", desc: "从熟悉的生活瞬间切入", emoji: "🙋", grad: 5, action: "create", template: "customer_pov" },
  { id: "photoid", name: "AI证件照", desc: "一键生成证件照", emoji: "🪪", grad: 1, action: "soon" },
  { id: "ecom", name: "AI电商主图", desc: "商品主图快速出图", emoji: "🛍️", grad: 2, action: "soon" },
];

// 「热门模板」：与参考一致的行业/服务卡片。用户提供图片后填到 cover 即可。
const GALLERY = [
  { id: "g1", label: "服装", cat: "宣传图", emoji: "👗", isVideo: false, grad: 1, cover: "/assets/home/fuzhuang.jpg" },
  { id: "g2", label: "菜单", cat: "宣传图", emoji: "📋", isVideo: false, grad: 2, cover: "/assets/home/caidan.jpg" },
  { id: "g3", label: "房地产", cat: "宣传图", emoji: "🏠", isVideo: false, grad: 4, cover: "/assets/home/fangdichan.jpg" },
  { id: "g4", label: "白底主图", cat: "宣传图", emoji: "👜", isVideo: false, grad: 3, cover: "/assets/home/baidi.jpg" },
  { id: "g5", label: "快餐店", cat: "探店", emoji: "🍗", isVideo: true, grad: 2, cover: "" },
  { id: "g6", label: "甜品店", cat: "探店", emoji: "🍰", isVideo: true, grad: 4, cover: "/assets/home/tianpin.jpg", videoSrc: videoUrl("tianpin") },
  { id: "g7", label: "婚纱店", cat: "探店", emoji: "💍", isVideo: true, grad: 5, cover: "" },
  { id: "g8", label: "美发店", cat: "短剧带货", emoji: "💇", isVideo: true, grad: 1, cover: "" },
  { id: "g9", label: "便利店", cat: "AI带货", emoji: "🏪", isVideo: true, grad: 3, cover: "" },
  { id: "g10", label: "火锅店", cat: "AI带货", emoji: "🍲", isVideo: true, grad: 2, cover: "" },
  { id: "g11", label: "口播带货", cat: "IP口播", emoji: "🎤", isVideo: true, grad: 5, cover: "" },
];

const CATEGORIES = [
  { id: "all", name: "全部" },
  { id: "宣传图", name: "宣传图" },
  { id: "探店", name: "探店" },
  { id: "AI带货", name: "AI带货" },
  { id: "短剧带货", name: "短剧带货" },
  { id: "IP口播", name: "IP口播" },
];

Page({
  data: {
    statusBarHeight: 20,
    points: 0,
    activeTab: "template",
    categories: CATEGORIES,
    activeCategory: "all",
    gallery: GALLERY,
    filteredTemplates: [],
    apps: APPS,
    scrollLeft: 0,
  },

  onLoad() {
    let statusBarHeight = 20;
    let windowWidth = 375;
    try {
      const info = wx.getWindowInfo ? wx.getWindowInfo() : wx.getSystemInfoSync();
      statusBarHeight = info.statusBarHeight || 20;
      windowWidth = info.windowWidth || 375;
    } catch (error) {
      statusBarHeight = 20;
      windowWidth = 375;
    }
    this._winW = windowWidth;
    this._catIndex = 0;
    this.setData({ statusBarHeight });
    this.applyFilter("all");
  },

  onReady() {
    this.measureCats();
  },

  measureCats() {
    const query = wx.createSelectorQuery();
    query.select(".cat-scroll").boundingClientRect();
    query.selectAll(".cat-pill").boundingClientRect();
    query.exec((res) => {
      const view = res[0];
      const items = res[1] || [];
      if (!view || !items.length) return;
      this._catOffsets = items.map((item) => Math.max(0, item.left - view.left));
    });
  },

  onShow() {
    this.measureCats();
  },

  applyFilter(categoryId) {
    const activeCategory = categoryId || "all";
    const filtered = activeCategory === "all"
      ? this.data.gallery
      : this.data.gallery.filter((item) => item.cat === activeCategory);
    this.setData({ activeCategory, filteredTemplates: filtered });
  },

  switchTopTab(event) {
    this.setData({ activeTab: event.currentTarget.dataset.tab });
  },

  selectCategory(event) {
    const id = event.currentTarget.dataset.id;
    const idx = this.data.categories.findIndex((item) => item.id === id);
    if (idx >= 0) this._catIndex = idx;
    this.applyFilter(id);
  },

  onCatScroll(event) {
    this._scrollX = event.detail.scrollLeft;
  },

  catNext() {
    if (!this._catOffsets || !this._catOffsets.length) {
      this.measureCats();
    }
    const max = this.data.categories.length - 1;
    const idx = Math.min((this._catIndex || 0) + 1, max);
    this._catIndex = idx;
    const cat = this.data.categories[idx];
    const x = this._catOffsets && this._catOffsets[idx] != null ? this._catOffsets[idx] : 0;
    this.applyFilter(cat.id);
    this.setData({ scrollLeft: x });
  },

  openTemplate(event) {
    const id = event && event.currentTarget ? event.currentTarget.dataset.id : "";
    const item = this.data.gallery.find((entry) => entry.id === id);
    if (item && item.videoSrc) {
      wx.navigateTo({ url: "/packageMedia/pages/preview/index?src=" + encodeURIComponent(item.videoSrc) });
      return;
    }
    if (item && !item.isVideo) {
      // 图片 / 宣传图类模板：进入商品图DIY（图片剪同款）
      wx.navigateTo({ url: "/pages/image_diy/index?template=" + encodeURIComponent(item.label || "") });
      return;
    }
    wx.navigateTo({ url: "/pages/explore/index" });
  },

  openApp(event) {
    const action = event.currentTarget.dataset.action;
    const template = event.currentTarget.dataset.template;
    if (action === "soon") {
      wx.showToast({ title: "该功能即将上线", icon: "none" });
      return;
    }
    if (action === "localTrend") {
      this.openLocalTrend();
      return;
    }
    if (action === "remix") {
      wx.navigateTo({ url: "/pages/remix/index" });
      return;
    }
    if (action === "image_style") {
      wx.navigateTo({ url: "/pages/image_diy/index" });
      return;
    }
    if (template) {
      wx.navigateTo({ url: "/pages/create/index?template=" + encodeURIComponent(template) });
      return;
    }
    wx.navigateTo({ url: "/pages/create/index" });
  },

  openCreate() {
    wx.navigateTo({ url: "/pages/create/index" });
  },

  openLocalTrend() {
    wx.navigateTo({ url: "/pages/create/index?flow=local-trend&template=local_meme" });
  },

  onBannerTap() {
    this.openCreate();
  },
});
