const api = require("../../utils/request");

const CATEGORIES = ["全部", "种草探店", "喜剧反转", "人物视角", "感官体验", "本地创意"];

Page({
  data: {
    categories: CATEGORIES,
    selectedCategory: "全部",
    templates: [],
    visibleTemplates: [],
    loading: true,
    error: "",
  },

  onShow() {
    if (!this.data.templates.length) this.loadTemplates();
  },

  async loadTemplates() {
    this.setData({ loading: true, error: "" });
    try {
      const result = await api.getTemplates();
      const templates = (result.contentTemplates || []).filter((item) => item.id !== "recommend");
      this.setData({ templates }, () => this.applyCategory());
    } catch (error) {
      this.setData({ error: error.message || "模板加载失败，请检查服务连接。" });
    } finally {
      this.setData({ loading: false });
    }
  },

  chooseCategory(event) {
    this.setData({ selectedCategory: event.currentTarget.dataset.value }, () => this.applyCategory());
  },

  applyCategory() {
    const category = this.data.selectedCategory;
    const groups = {
      "种草探店": ["story_selling", "explore_shop"],
      "喜剧反转": ["absurd_comedy", "twist_drama"],
      "人物视角": ["owner_persona", "customer_pov"],
      "感官体验": ["sensory_experience"],
      "本地创意": ["local_meme"],
    };
    const visibleTemplates = category === "全部"
      ? this.data.templates
      : this.data.templates.filter((item) => (groups[category] || []).includes(item.id));
    this.setData({ visibleTemplates });
  },

  startWithTemplate(event) {
    const id = event.currentTarget.dataset.id;
    wx.navigateTo({ url: "/pages/create/index?template=" + encodeURIComponent(id) });
  },
});
