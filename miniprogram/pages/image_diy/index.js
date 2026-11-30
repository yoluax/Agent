const api = require("../../utils/request");

const MODELS = [
  { id: "gpt-image-2.5-flare", name: "GP-image 2.5", tag: "最火最强生图模型" },
];

const RATIOS = [
  { key: "16:9", pw: 84, ph: 47 },
  { key: "9:16", pw: 47, ph: 84 },
  { key: "1:1", pw: 64, ph: 64 },
  { key: "4:3", pw: 80, ph: 60 },
];

const RESOLUTIONS = [
  { id: "1k", label: "1K标清" }, { id: "2k", label: "2K高清" }, { id: "4k", label: "4K超清" },
];

const QUALITIES = [
  { id: "low", label: "低画质", value: "low" },
  { id: "medium", label: "标准画质", value: "medium" },
  { id: "high", label: "高画质", value: "high" },
  { id: "ultra", label: "超高画质", value: "high" },
  { id: "extreme", label: "极致画质", value: "high" },
];

Page({
  data: {
    mode: "text",
    prompt: "",
    promptLen: 0,
    models: MODELS,
    modelId: MODELS[0].id,
    modelName: MODELS[0].name,
    modelTag: MODELS[0].tag,
    ratios: RATIOS,
    ratio: "",
    resolutions: RESOLUTIONS,
    resolution: "",
    qualities: QUALITIES,
    quality: "",
    counts: [1, 2, 3, 4],
    count: 0,
    referenceImage: "",
    generating: false,
    canGenerate: false,
    cost: 0,
    focusPrompt: false,
    highlight: "",
    resultImages: [],
  },

  onLoad() {},

  computeCost(state) {
    // 梦想值消耗函数：后续按用户选择的规格（比例/清晰度/画质/数量）计算。
    // 目前尚未定义，统一为 0。
    void state;
    return 0;
  },

  updateCanGenerate(extra) {
    const state = { ...this.data, ...(extra || {}) };
    const canGenerate = state.prompt.trim().length >= 5
      && Boolean(state.ratio && state.resolution && state.quality && state.count)
      && (state.mode !== "reference" || Boolean(state.referenceImage));
    this.setData({ canGenerate, cost: this.computeCost(state) });
  },

  switchMode(e) {
    const mode = e.currentTarget.dataset.mode;
    this.setData({ mode, resultImages: [] }, () => this.updateCanGenerate());
  },

  onPromptInput(e) {
    const v = e.detail.value || "";
    this.setData({ prompt: v, promptLen: v.length }, () => this.updateCanGenerate());
  },

  guideToField(field, message, focusPrompt) {
    wx.showToast({ title: message, icon: "none" });
    this.setData({ highlight: field, focusPrompt: Boolean(focusPrompt) });
    const query = wx.createSelectorQuery();
    query.select("#" + field).boundingClientRect();
    query.selectViewport().scrollOffset();
    query.exec((result) => {
      const rect = result[0];
      const viewport = result[1];
      if (!rect || !viewport) return;
      wx.pageScrollTo({ scrollTop: Math.max(0, viewport.scrollTop + rect.top - 32), duration: 260 });
    });
    if (focusPrompt) {
      setTimeout(() => this.setData({ focusPrompt: false }), 700);
    }
    setTimeout(() => {
      if (this.data.highlight === field) this.setData({ highlight: "" });
    }, 1300);
  },

  selectRatio(e) {
    this.setData({ ratio: e.currentTarget.dataset.key }, () => this.updateCanGenerate());
  },

  selectResolution(e) {
    this.setData({ resolution: e.currentTarget.dataset.id }, () => this.updateCanGenerate());
  },

  selectQuality(e) {
    this.setData({ quality: e.currentTarget.dataset.id }, () => this.updateCanGenerate());
  },

  selectCount(e) {
    this.setData({ count: Number(e.currentTarget.dataset.count) }, () => this.updateCanGenerate());
  },

  chooseReference() {
    wx.chooseMedia({
      count: 1,
      mediaType: ["image"],
      sourceType: ["album", "camera"],
      success: (result) => {
        const file = result.tempFiles && result.tempFiles[0];
        if (file) this.setData({ referenceImage: file.tempFilePath }, () => this.updateCanGenerate());
      },
    });
  },

  removeReference(e) {
    e.stopPropagation();
    this.setData({ referenceImage: "" }, () => this.updateCanGenerate());
  },

  previewReference() {
    if (this.data.referenceImage) {
      wx.previewImage({ current: this.data.referenceImage, urls: [this.data.referenceImage] });
    }
  },

  previewResult(e) {
    const urls = this.data.resultImages;
    const cur = urls[Number(e.currentTarget.dataset.index)];
    if (cur) wx.previewImage({ current: cur, urls });
  },

  compressAndReadImage(filePath) {
    return new Promise((resolve, reject) => {
      wx.compressImage({ src: filePath, quality: 75, success: (compressed) => {
        wx.getFileSystemManager().readFile({
          filePath: compressed.tempFilePath,
          encoding: "base64",
          success: (result) => {
            if (result.data.length > 9 * 1024 * 1024) {
              reject(new Error("图片压缩后仍太大，请换一张小一些的图片。"));
              return;
            }
            resolve(result.data);
          },
          fail: () => reject(new Error("读取图片失败，请重新选择。")),
        });
      }, fail: () => reject(new Error("图片压缩失败，请重新选择。")) });
    });
  },

  async startCreate() {
    if (this.data.generating) return;
    if ((this.data.prompt || "").trim().length < 5) {
      this.guideToField("prompt-card", "请填写至少 5 个字符的图片提示词", true);
      return;
    }
    if (this.data.mode === "reference" && !this.data.referenceImage) {
      this.guideToField("reference-card", "请先上传参考图");
      return;
    }
    if (!this.data.ratio) {
      this.guideToField("ratio-card", "请选择图片比例");
      return;
    }
    if (!this.data.resolution) {
      this.guideToField("resolution-card", "请选择清晰度");
      return;
    }
    if (!this.data.quality) {
      this.guideToField("quality-card", "请选择画质");
      return;
    }
    if (!this.data.count) {
      this.guideToField("count-card", "请选择生成数量");
      return;
    }
    this.setData({ highlight: "" });
    this.setData({ generating: true });
    try {
      const quality = (QUALITIES.find((q) => q.id === this.data.quality) || QUALITIES[0]).value;
      const payload = {
        mode: this.data.mode,
        prompt: this.data.prompt.trim(),
        model: this.data.modelId,
        size: this.data.ratio,
        resolution: this.data.resolution,
        quality,
        n: this.data.count,
      };
      if (this.data.mode === "reference" && this.data.referenceImage) {
        payload.referenceImage = await this.compressAndReadImage(this.data.referenceImage);
      }
      // 异步提交：立即返回 jobId，后台生成，结果进资产库
      const submitted = await api.generateImage(payload);
      const jobId = submitted && submitted.jobId;
      if (!jobId) throw new Error("生图任务提交失败，请重试。");
      this.setData({ generating: false });
      wx.navigateTo({ url: "/pages/image_produce/index?jobId=" + encodeURIComponent(jobId) });
    } catch (error) {
      this.setData({ generating: false });
      wx.showModal({
        title: "提交失败",
        content: (error && error.message) || "请确认后端已启动，再重新生成。",
        showCancel: false,
      });
    }
  },
});
