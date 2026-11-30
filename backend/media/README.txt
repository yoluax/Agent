把每个风格的“同款演示”短视频和封面放到这个目录，然后在 backend/templates.py 的 DEMO_MEDIA 里登记文件名即可。

示例（backend/templates.py）：

    DEMO_MEDIA = {
        "absurd_comedy": {"video": "absurd_comedy.mp4", "cover": "absurd_comedy.jpg", "caption": "荒诞喜剧同款示例"},
        "twist_drama":   {"video": "twist_drama.mp4",   "cover": "twist_drama.jpg"},
    }

- 建议视频为竖屏 9:16、H.264 编码的 mp4，单条尽量控制在 5 MB 以内，加载更快。
- 文件名用小写英文，避免中文和空格。
- 后端会把 /media/<文件名> 暴露给小程序；未登记或文件缺失时，首页对应卡片会自动降级为纯文字。
- 修改 DEMO_MEDIA 后需要重启后端（backend/start_local.bat）。
