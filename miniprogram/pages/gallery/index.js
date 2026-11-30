const api = require("../../utils/request");

Page({
  data: {
    assets: [],
    loading: true,
    merchantId: "local",
  },

  onShow() {
    this.loadAssets();
  },

  onPullDownRefresh() {
    this.loadAssets().then(() => wx.stopPullDownRefresh());
  },

  async loadAssets() {
    this.setData({ loading: true });
    try {
      const result = await api.getAssets(this.data.merchantId);
      this.setData({ assets: Array.isArray(result && result.assets) ? result.assets : [] });
    } catch (error) {
      this.setData({ assets: [] });
    } finally {
      this.setData({ loading: false });
    }
  },

  previewAsset(event) {
    const index = Number(event.currentTarget.dataset.index);
    const asset = this.data.assets[index];
    if (!asset) return;
    if (asset.type === "video") {
      wx.previewMedia({ sources: [{ url: asset.url, type: "video" }], current: 0 });
    } else {
      const urls = this.data.assets.filter((item) => item.type === "image").map((item) => item.url);
      wx.previewImage({ current: asset.url, urls });
    }
  },

  saveAsset(event) {
    const index = Number(event.currentTarget.dataset.index);
    const asset = this.data.assets[index];
    if (!asset || asset._saving) return;
    asset._saving = true;
    wx.showLoading({ title: "正在下载", mask: true });
    wx.downloadFile({
      url: asset.url,
      success: (res) => {
        if (res.statusCode !== 200 || !res.tempFilePath) {
          wx.hideLoading();
          asset._saving = false;
          wx.showToast({ title: "下载失败", icon: "none" });
          return;
        }
        const save = asset.type === "video" ? wx.saveVideoToPhotosAlbum : wx.saveImageToPhotosAlbum;
        save({
          filePath: res.tempFilePath,
          success: () => {
            wx.hideLoading();
            asset._saving = false;
            wx.showToast({ title: "已保存到相册", icon: "success" });
          },
          fail: (err) => {
            wx.hideLoading();
            asset._saving = false;
            const detail = String((err && err.errMsg) || "");
            if (/auth|authorize|permission/i.test(detail)) {
              wx.showModal({
                title: "需要相册权限",
                content: "保存需要相册权限，请去设置开启。",
                confirmText: "去设置",
                success: (r) => { if (r.confirm) wx.openSetting(); },
              });
            } else {
              wx.showToast({ title: "保存失败，请重试", icon: "none" });
            }
          },
        });
      },
      fail: () => {
        wx.hideLoading();
        asset._saving = false;
        wx.showToast({ title: "下载失败，请检查网络", icon: "none" });
      },
    });
  },
});
