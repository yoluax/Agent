const api = require("../../utils/request");

Page({
  data: {
    statusBarHeight: 20,
    points: 0,
    loggedIn: false,
    phoneMasked: "",
    uid: "",
    vipExpire: "2026-11-18",
  },

  onLoad() {
    let statusBarHeight = 20;
    try {
      const info = wx.getWindowInfo ? wx.getWindowInfo() : wx.getSystemInfoSync();
      statusBarHeight = info.statusBarHeight || 20;
    } catch (error) {
      statusBarHeight = 20;
    }
    this.setData({ statusBarHeight });
  },

  onShow() {
    const profile = wx.getStorageSync("userProfile") || null;
    const loggedIn = Boolean(profile && profile.uid);
    const storedPoints = wx.getStorageSync("points");
    this.setData({
      points: loggedIn && typeof storedPoints === "number" ? storedPoints : 0,
      loggedIn,
      phoneMasked: profile && profile.phoneMasked ? profile.phoneMasked : "",
      uid: profile && profile.uid ? profile.uid : "",
      vipExpire: profile && profile.vipExpire ? profile.vipExpire : "2026-11-18",
    });
    this.loadDreamsBalance();
  },

  async loadDreamsBalance() {
    try {
      const result = await api.getDreamsBalance("local");
      if (result && typeof result.balance === "number") {
        this.setData({ points: result.balance });
        wx.setStorageSync("points", result.balance);
      }
    } catch (error) {
      // 拉取失败时保留本地缓存值
    }
  },

  onLogin() {
    if (this.data.loggedIn) {
      this.onAccount();
      return;
    }
    wx.navigateTo({ url: "/pages/login/index" });
  },

  onAccount() {
    if (!this.data.loggedIn) {
      this.onLogin();
      return;
    }
    wx.showActionSheet({
      itemList: ["账号与安全", "退出登录"],
      success: (res) => {
        if (res.tapIndex === 1) this.onLogout();
      },
    });
  },

  onLogout() {
    wx.removeStorageSync("userProfile");
    this.setData({ loggedIn: false, uid: "", phoneMasked: "" });
    wx.showToast({ title: "已退出登录", icon: "none" });
  },

  onRenew() {
    if (!this.data.loggedIn) {
      this.onLogin();
      return;
    }
    wx.showToast({ title: "续费通道即将上线", icon: "none" });
  },

  onDream() {
    wx.showToast({ title: "梦想值充值即将上线", icon: "none" });
  },

  onPurchase() {
    wx.showToast({ title: "暂无购买记录", icon: "none" });
  },

  onConsume() {
    wx.showToast({ title: "暂无消费记录", icon: "none" });
  },

  onService() {
    wx.showToast({ title: "客服接入中，可先在小程序内反馈", icon: "none" });
  },

  onFeedback() {
    wx.showModal({
      title: "问题反馈",
      content: "感谢反馈，我们会尽快处理。",
      showCancel: false,
    });
  },

  onGroup() {
    wx.showModal({
      title: "加入用户交流群",
      content: "群二维码即将上线，敬请期待。",
      showCancel: false,
    });
  },

  onShare() {
    wx.showToast({ title: "请点击右上角“···”分享", icon: "none" });
  },

  onShareAppMessage() {
    return { title: "灵感AI · 门店视频一键生成", path: "/pages/home/index" };
  },
});
