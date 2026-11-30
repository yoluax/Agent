const api = require("../../utils/request");

const CAST_MODES = [
  { id: "merchant_scene", name: "老板/员工剧情", description: "门店人物出镜演一段有反差的小故事" },
  { id: "customer_pov", name: "顾客视角", description: "像顾客亲自到店体验，代入感更强" },
  { id: "animated", name: "动漫角色", description: "用夸张卡通人物演绎剧情" },
  { id: "product_character", name: "特色拟人", description: "把招牌商品或服务变成故事角色" },
];

const VOICE_STYLES = [
  { id: "natural", name: "自然对白", description: "像店里真实聊天，轻松不刻意" },
  { id: "funny", name: "喜剧夸张", description: "情绪更明显，适合反转和荒诞剧情" },
  { id: "warm", name: "轻松温暖", description: "语气亲切，适合体验和生活服务" },
  { id: "energetic", name: "热闹有劲", description: "节奏更快，适合活动和多人互动" },
];

Page({
  data: {
    merchant: null,
    step: 1,
    progressPercent: 25,
    stepNames: ["生成文案", "出镜方式", "配音", "剪辑"],
    contentTemplates: [],
    visualStyles: [],
    selectedContentDescription: "",
    castModes: CAST_MODES,
    voiceStyles: VOICE_STYLES,
    selectedContent: "",
    selectedContentName: "请选择一个创作方向",
    selectedVisual: "recommend",
    selectedVisualName: "帮我推荐",
    flow: "standard",
    flowLabel: "",
    castMode: "merchant_scene",
    castModeName: CAST_MODES[0].name,
    voiceStyle: "natural",
    voiceStyleName: VOICE_STYLES[0].name,
    goal: "吸引附近顾客到店",
    script: null,
    scriptReady: false,
    scriptHistory: [],
    showHistory: false,
    referenceImage: "",
    loadingTemplates: true,
    loadingScript: false,
    submitting: false,
    imageStyleMode: false,
  },

  onLoad(options) {
    const merchant = wx.getStorageSync("merchantProfile") || { id: "local", name: "默认门店" };
    const flow = options.flow === "local-trend" ? "local-trend" : (options.flow === "image_style" ? "image_style" : "standard");
    const requestedTemplate = options.template ? decodeURIComponent(options.template) : "";
    this.setData({
      merchant,
      selectedContent: requestedTemplate,
      flow,
      flowLabel: flow === "local-trend" ? "同城爆流视频" : (flow === "image_style" ? "图片剪同款" : ""),
      goal: flow === "local-trend" ? "吸引附近顾客刷到后想来店里体验" : (flow === "image_style" ? "基于参考图生成同款风格视频" : this.data.goal),
      imageStyleMode: flow === "image_style",
    });
    this.loadCopyHistory(merchant.id);
    const draftImage = wx.getStorageSync("createReferenceImage");
    if (draftImage) {
      this.setData({ referenceImage: draftImage });
      wx.removeStorageSync("createReferenceImage");
    }
    this.loadTemplates();
  },

  onShow() {
    const draftImage = wx.getStorageSync("createReferenceImage");
    if (draftImage && this.data.merchant) {
      this.setData({ referenceImage: draftImage });
      wx.removeStorageSync("createReferenceImage");
    }
  },

  async loadTemplates() {
    try {
      const result = await api.getTemplates();
      const contentTemplates = result.contentTemplates || [];
      const visualStyles = result.visualStyles || [];
      const selectedContent = contentTemplates.some((item) => item.id === this.data.selectedContent)
        ? this.data.selectedContent
        : "";
      const selectedItem = contentTemplates.find((item) => item.id === selectedContent) || {};
      const selectedVisual = visualStyles.some((item) => item.id === this.data.selectedVisual)
        ? this.data.selectedVisual
        : "recommend";
      const visualItem = visualStyles.find((item) => item.id === selectedVisual) || {};
      this.setData({
        contentTemplates,
        visualStyles,
        selectedContent,
        selectedContentName: selectedItem.name || "请选择一个创作方向",
        selectedContentDescription: this.data.imageStyleMode
          ? "上传一张参考照片，AI 将参考它的画面与风格生成同款视频。"
          : (selectedItem.description || "先挑一个喜欢的视频方向，再让 AI 结合门店资料写文案。"),
        selectedVisual,
        selectedVisualName: visualItem.name || "帮我推荐",
      });
    } catch (error) {
      wx.showToast({ title: error.message || "模板加载失败，请稍后重试", icon: "none" });
    } finally {
      this.setData({ loadingTemplates: false });
    }
  },

  loadCopyHistory(merchantId) {
    const scriptHistory = wx.getStorageSync(this.historyKey(merchantId)) || [];
    this.setData({ scriptHistory: Array.isArray(scriptHistory) ? scriptHistory : [] });
  },

  historyKey(merchantId) {
    return "creativeCopyHistory:" + merchantId;
  },

  async generateCopy() {
    if (this.data.loadingScript || !this.data.merchant) return;
    if (this.data.loadingTemplates || !this.data.selectedContent) {
      wx.showToast({ title: "先选一个创作方向", icon: "none" });
      return;
    }
    this.setData({ loadingScript: true, scriptReady: false, script: null });
    try {
      const result = await api.generateScript({
        merchant: this.data.merchant,
        goal: this.data.goal.trim() || "吸引附近顾客到店",
        styleTemplate: this.data.selectedContent,
        intensity: "更有梗",
        duration: "15",
      });
      const script = result && result.scenes ? result : null;
      if (!script) throw new Error("文案结果不完整，请重新生成。");
      const record = {
        id: String(Date.now()),
        title: script.title || "门店创意文案",
        script,
        styleTemplate: this.data.selectedContent,
        styleName: this.data.selectedContentName,
        goal: this.data.goal,
        createdAt: new Date().toISOString(),
      };
      const scriptHistory = [record, ...this.data.scriptHistory].slice(0, 20);
      wx.setStorageSync(this.historyKey(this.data.merchant.id), scriptHistory);
      this.setData({ script, scriptHistory, scriptReady: true });
    } catch (error) {
      wx.showModal({
        title: "文案没有生成",
        content: error.message || "请确认后端服务已启动，再重新生成。",
        showCancel: false,
      });
    } finally {
      this.setData({ loadingScript: false });
    }
  },

  onGoalInput(event) {
    this.setData({ goal: event.detail.value, scriptReady: false });
  },

  selectContent(event) {
    const id = event.currentTarget.dataset.id;
    const item = this.data.contentTemplates.find((option) => option.id === id);
    this.setData({
      selectedContent: id,
      selectedContentName: item ? item.name : "帮我推荐",
      selectedContentDescription: item ? item.description : "AI会结合门店资料选择更有看点的表达。",
      script: null,
      scriptReady: false,
    });
  },

  selectVisual(event) {
    const id = event.currentTarget.dataset.id;
    const item = this.data.visualStyles.find((option) => option.id === id);
    this.setData({ selectedVisual: id, selectedVisualName: item ? item.name : "帮我推荐" });
  },

  selectCast(event) {
    const castMode = event.currentTarget.dataset.id;
    const item = CAST_MODES.find((option) => option.id === castMode);
    this.setData({ castMode, castModeName: item ? item.name : CAST_MODES[0].name });
  },

  selectVoice(event) {
    const voiceStyle = event.currentTarget.dataset.id;
    const item = VOICE_STYLES.find((option) => option.id === voiceStyle);
    this.setData({ voiceStyle, voiceStyleName: item ? item.name : VOICE_STYLES[0].name });
  },

  nextStep() {
    if (this.data.step === 1 && !this.data.scriptReady) {
      wx.showToast({ title: "请先生成或选择一版文案", icon: "none" });
      return;
    }
    if (this.data.step < 4) {
      const step = this.data.step + 1;
      this.setData({ step, progressPercent: step * 25 });
    }
  },

  previousStep() {
    if (this.data.step <= 1) {
      wx.navigateBack({ delta: 1 });
      return;
    }
    const step = this.data.step - 1;
    this.setData({ step, progressPercent: step * 25 });
  },

  openHistory() {
    if (!this.data.scriptHistory.length) {
      wx.showToast({ title: "还没有本机文案历史", icon: "none" });
      return;
    }
    this.setData({ showHistory: true });
  },

  closeHistory() {
    this.setData({ showHistory: false });
  },

  stopPropagation() {},

  chooseHistory(event) {
    const index = Number(event.currentTarget.dataset.index);
    const record = this.data.scriptHistory[index];
    if (!record) return;
    const style = this.data.contentTemplates.find((item) => item.id === record.styleTemplate);
    this.setData({
      script: record.script,
      selectedContent: record.styleTemplate || "recommend",
      selectedContentName: style ? style.name : (record.styleName || "帮我推荐"),
      selectedContentDescription: style ? style.description : "从本机历史中恢复的已生成文案。",
      goal: record.goal || this.data.goal,
      scriptReady: true,
      showHistory: false,
    });
  },

  copyScript() {
    if (!this.data.script) return;
    const script = this.data.script;
    const lines = (script.scenes || []).map((scene) => `${scene.time || ""} ${scene.line || scene.action || ""}`).join("\n");
    const text = [script.title, script.hook, lines, script.caption].filter(Boolean).join("\n\n");
    wx.setClipboardData({ data: text });
  },

  chooseImage() {
    wx.chooseMedia({
      count: 1,
      mediaType: ["image"],
      sourceType: ["album", "camera"],
      success: async (result) => {
        const file = result.tempFiles && result.tempFiles[0];
        if (!file) return;
        const savedPath = await this.saveAsset(file.tempFilePath);
        this.setData({ referenceImage: savedPath });
      },
    });
  },

  saveAsset(tempFilePath) {
    return new Promise((resolve) => {
      const fs = wx.getFileSystemManager();
      fs.saveFile({
        tempFilePath,
        success: (result) => {
          const savedFilePath = result.savedFilePath || tempFilePath;
          const key = this.assetKey();
          const assets = wx.getStorageSync(key) || [];
          const exists = assets.some((asset) => asset.path === savedFilePath);
          if (!exists) {
            assets.unshift({ id: String(Date.now()), path: savedFilePath, createdAt: new Date().toISOString() });
            wx.setStorageSync(key, assets.slice(0, 30));
          }
          resolve(savedFilePath);
        },
        fail: () => {
          wx.showToast({ title: "图片已选，本机素材库暂未保存", icon: "none" });
          resolve(tempFilePath);
        },
      });
    });
  },

  assetKey() {
    const merchantId = this.data.merchant && this.data.merchant.id;
    return "merchantImageAssets:" + (merchantId || "local");
  },

  removeImage() {
    this.setData({ referenceImage: "" });
  },

  compressAndReadImage(filePath) {
    return new Promise((resolve, reject) => {
      wx.compressImage({
        src: filePath,
        quality: 75,
        success: (compressed) => {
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
        },
        fail: () => reject(new Error("图片压缩失败，请重新选择。")),
      });
    });
  },

  async onGenerate() {
    if (this.data.submitting) return;
    if (!this.data.scriptReady || !this.data.script) {
      wx.showToast({ title: "请先确认文案", icon: "none" });
      this.setData({ step: 1, progressPercent: 25 });
      return;
    }
    this.setData({ submitting: true });
    wx.showLoading({ title: "AI 正在准备成片", mask: true });
    try {
      const payload = {
        merchantId: this.data.merchant.id,
        script: this.data.script,
        goal: this.data.goal.trim() || "吸引附近顾客到店",
        styleTemplate: this.data.selectedContent,
        visualStyle: this.data.selectedVisual,
        castMode: (CAST_MODES.find((item) => item.id === this.data.castMode) || CAST_MODES[0]).name,
        voiceStyle: (VOICE_STYLES.find((item) => item.id === this.data.voiceStyle) || VOICE_STYLES[0]).name,
        duration: "15",
        aspectRatio: "9:16",
        generationMode: "turbo",
      };
      if (this.data.referenceImage) {
        wx.showLoading({ title: "正在处理参考图", mask: true });
        payload.imageBase64 = await this.compressAndReadImage(this.data.referenceImage);
      }
      wx.showLoading({ title: "正在生成创意方案", mask: true });
      const result = await api.generateVideoStream(payload, (stageData) => {
        const stageTitles = {
          planning: "正在生成创意方案",
          plan: "正在生成分镜方案",
          keyframe: "正在生成首帧画面",
          submitting: "正在提交可灵生成",
          processing: "视频生成中，请稍候",
          done: "视频已生成",
        };
        const title = stageTitles[stageData.stage] || "AI 处理中";
        wx.showLoading({ title, mask: true });
      });
      wx.setStorageSync("latestVideoJob", {
        jobId: result.jobId,
        plan: result.plan,
        status: "succeeded",
        video: { videoUrl: result.videoUrl },
      });
      wx.hideLoading();
      wx.navigateTo({ url: "/pages/produce/index?jobId=" + encodeURIComponent(result.jobId) });
    } catch (error) {
      wx.hideLoading();
      wx.showModal({
        title: "暂时没有生成成功",
        content: error.message || "请确认后端服务已启动，再试一次。",
        showCancel: false,
      });
    } finally {
      this.setData({ submitting: false });
    }
  },
});
