const api = require("../../utils/request");

Page({
  data: {
    statusBarHeight: 20,
    phone: "",
    smsCode: "",
    countdown: 0,
    agree: false,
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
    this.setData({ statusBarHeight });
  },

  onUnload() {
    if (this._timer) {
      clearInterval(this._timer);
      this._timer = null;
    }
  },

  goBack() {
    wx.navigateBack({ delta: 1 });
  },

  tapPassword() {
    wx.showToast({ title: "密码登录暂未开放，请使用验证码登录", icon: "none" });
  },

  toggleAgree() {
    this.setData({ agree: !this.data.agree });
  },

  openService() {
    wx.showModal({ title: "用户协议", content: "使用本服务即表示同意相关服务条款。", showCancel: false });
  },

  openPrivacy() {
    wx.showModal({ title: "隐私协议", content: "我们仅收集用于登录与生成服务所必需的信息。", showCancel: false });
  },

  onPhoneInput(event) {
    this.setData({ phone: event.detail.value });
  },

  onSmsCodeInput(event) {
    this.setData({ smsCode: event.detail.value });
  },

  startCountdown() {
    if (this._timer) clearInterval(this._timer);
    this.setData({ countdown: 60 });
    this._timer = setInterval(() => {
      const next = this.data.countdown - 1;
      if (next <= 0) {
        clearInterval(this._timer);
        this._timer = null;
        this.setData({ countdown: 0 });
      } else {
        this.setData({ countdown: next });
      }
    }, 1000);
  },

  sendCode() {
    if (this.data.countdown > 0) return;
    const phone = this.data.phone.trim();
    if (!/^1\d{10}$/.test(phone)) {
      wx.showToast({ title: "请输入正确的手机号", icon: "none" });
      return;
    }
    wx.showLoading({ title: "发送中", mask: true });
    api.sendSms(phone)
      .then((res) => {
        wx.hideLoading();
        const devCode = res && res.code ? String(res.code) : "";
        if (devCode) this.setData({ smsCode: devCode });
        wx.showToast({ title: devCode ? "演示验证码 " + devCode : "验证码已发送", icon: "none" });
        this.startCountdown();
      })
      .catch((error) => {
        wx.hideLoading();
        wx.showToast({ title: (error && error.message) || "发送失败", icon: "none" });
      });
  },

  doLogin() {
    if (!this.data.agree) {
      wx.showToast({ title: "请先阅读并同意协议", icon: "none" });
      return;
    }
    const phone = this.data.phone.trim();
    const code = this.data.smsCode.trim();
    if (!/^1\d{10}$/.test(phone)) {
      wx.showToast({ title: "请输入正确的手机号", icon: "none" });
      return;
    }
    if (!code) {
      wx.showToast({ title: "请输入验证码", icon: "none" });
      return;
    }
    if (this._loading) return;
    this._loading = true;
    this.setData({ submitting: true });
    wx.showLoading({ title: "登录中", mask: true });
    api.smsLogin(phone, code)
      .then((data) => {
        const user = (data && data.user) || data || null;
        this.finishLogin(user, phone);
      })
      .catch((error) => {
        wx.hideLoading();
        this.setData({ submitting: false });
        this._loading = false;
        wx.showToast({ title: (error && error.message) || "登录失败", icon: "none" });
      });
  },

  finishLogin(user, phone) {
    const safe = user || {};
    const profile = {
      uid: safe.uid || "10" + Math.floor(100000 + Math.random() * 899999),
      phoneMasked: safe.phoneMasked || (phone ? phone.slice(0, 3) + "****" + phone.slice(-4) : "微信用户"),
      nickname: safe.nickname || "微信用户",
      vipExpire: safe.vipExpire || "2026-11-18",
      avatar: safe.avatar || "",
    };
    wx.setStorageSync("userProfile", profile);
    wx.hideLoading();
    this.setData({ submitting: false });
    this._loading = false;
    wx.showToast({ title: "登录成功", icon: "success" });
    setTimeout(() => {
      wx.switchTab({ url: "/pages/mine/index" });
    }, 600);
  },
});
