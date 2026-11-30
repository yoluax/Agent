# AIGCagent 正式部署清单（云服务器 + 域名 + HTTPS）

目标：把 `backend` 跑在云服务器上，通过已备案域名的 HTTPS 对外提供，小程序后台配置合法域名后可上线。

> 本地电脑只用于开发调试；正式版必须部署到可公网访问的服务器。

## 0. 前置条件

- 一台云服务器（建议 Ubuntu 22.04，2C4G 起，短视频轮询够用）。
- 一个**已 ICP 备案**的域名（微信小程序合法域名要求备案）。
- 域名已解析到服务器公网 IP（加一条 A 记录，如 `api.你的域名.com`）。
- DeepSeek 密钥、APIMart 视频密钥、APIMart 文生图密钥。

## 1. 上传代码

把整个项目放到服务器，例如 `/opt/aigcagent`（只需 `backend/` 也够，但保留根目录 `agent.md` 等更完整）：

```bash
# 方式一：git clone 你的仓库到 /opt/aigcagent
# 方式二：用 scp / SFTP 上传
sudo mkdir -p /opt/aigcagent
sudo chown -R $USER:$USER /opt/aigcagent
```

## 2. 安装运行环境（Python 3.10+，无第三方依赖）

```bash
sudo apt update && sudo apt install -y python3 nginx
python3 --version   # 需要 3.10 或更高
```

## 3. 生产环境变量

```bash
cp deploy/env.production.example backend/.env
nano backend/.env        # 填入真实密钥与 AGENT_HOST=127.0.0.1
chmod 600 backend/.env
```

要点：
- 生产把 `AGENT_HOST=127.0.0.1`，只让 Nginx 转发进来，不要直接暴露 8787。
- `backend/data/` 必须可写，里面是 SQLite；请定期备份。

## 4. 用 systemd 常驻运行

```bash
# 创建运行账号并授权
sudo useradd -r -s /usr/sbin/nologin aigcagent || true
sudo chown -R aigcagent:aigcagent /opt/aigcagent

sudo cp deploy/aigcagent.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now aigcagent
sudo systemctl status aigcagent
curl http://127.0.0.1:8787/health    # 应返回 "mode": "live"
```

## 5. Nginx + HTTPS

```bash
sudo cp deploy/nginx.conf /etc/nginx/sites-available/aigcagent.conf
sudo nano /etc/nginx/sites-available/aigcagent.conf   # 替换 api.example.com 为你自己的域名
sudo ln -sf /etc/nginx/sites-available/aigcagent.conf /etc/nginx/sites-enabled/aigcagent.conf
sudo nginx -t && sudo systemctl reload nginx

# 申请免费证书（certbot 会自动改好 443 配置）
sudo apt install -y certbot python3-certbot-nginx
sudo certbot --nginx -d api.你的域名.com
```

验证：

```bash
curl https://api.你的域名.com/health
```

## 6. 防火墙

```bash
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
# 不要对外开放 8787
```

## 7. 小程序合法域名（微信公众平台后台）

进入「开发管理 → 开发设置 → 服务器域名」填写：

| 类型 | 填什么 |
|------|--------|
| request 合法域名 | `https://api.你的域名.com` |
| downloadFile 合法域名 | `https://api.你的域名.com` |
| uploadFile | 不需要（图片以 base64 走 request 提交） |
| socket / 业务域名 | 不需要 |

> 保存到手机相册走的是后端代理 `/api/video/file`，所以 downloadFile 只需你自己的域名，不需要 APIMart 的域名。

## 8. 切换小程序接口地址

编辑 `miniprogram/utils/config.js`：

```js
const API_BASE_URL = "https://api.你的域名.com";
```

然后在微信开发者工具重新编译、上传预览。

## 9. 上线前自检

- [ ] `https://api.你的域名.com/health` 返回 `live`
- [ ] 小程序真机保存门店资料成功（不再是 127.0.0.1 报错）
- [ ] 生成一条视频成功并能保存到相册
- [ ] `backend/.env` 权限 600，未提交到仓库
- [ ] `backend/data/` 有定期备份

## Windows 服务器说明

若服务器是 Windows：
- 用 `python backend\server.py` 直接跑，或用「任务计划程序」设为开机自启；
- HTTPS 可用 IIS/Arbiter 反代，或先装 Nginx for Windows；
- 其余（域名、合法域名、config.js）同上，只是路径和守护方式不同。

## 已知边界（上线后继续补）

- SQLite 单实例，适合早期试点；多商家规模化前需迁到云数据库并加登录鉴权+商家数据隔离。
- APIMart 成片链接有时效，建议后续把成片落到对象存储（COS/OSS）长期保存；保存按钮已通过后端代理下载，不受此影响。
- 目前无登录、无额度/限流，公网开放前务必先加鉴权，避免被刷产生费用。

## 腾讯云 CloudBase（云开发）部署说明

重要区分：

- `tcb hosting deploy`（静态托管）= **只能放静态文件**（演示视频、封面、H5），**不能运行本项目的 Python 后端**。
- 小程序代码本身不用静态托管，在微信开发者工具里“上传”即可。
- 后端（DeepSeek/GPT/可灵 v4/任务轮询）需要**常驻运行的容器或服务器**，推荐用 **CloudBase 云托管（CloudBase Run）** 跑本仓库的 `deploy/Dockerfile`。

### 用静态托管放演示视频（正确用途）

```bash
npm i -g @cloudbase/cli
tcb login
# 把 backend/media 下的演示视频/封面传到静态托管的 media 目录
tcb hosting deploy backend/media media -e yoyo-d4gkv4k8n6197b378
tcb hosting list -e yoyo-d4gkv4k8n6197b378
```

传完后视频地址形如：
`https://<你的默认域名或自定义域名>/media/absurd_comedy.mp4`
把这种完整 https 地址填进 `backend/templates.py` 的 `DEMO_MEDIA` 即可（前端 `mediaUrl` 会识别 absolute https 原样使用）。

### 用云托管跑后端（推荐）

1. 在 CloudBase 控制台开通「云托管」，新建服务，选择“本地代码/Dockerfile 构建”，指向 `deploy/Dockerfile`。
2. 配置环境变量：把 `backend/.env` 里的键值（DeepSeek/APIMart 密钥、`AGENT_HOST=0.0.0.0`、`AGENT_PORT=8787`）配到服务环境变量里。
3. 服务端口填 `8787`。
4. 挂载持久化存储到 `/app/backend/data`（否则 SQLite 重启即丢）。
5. 部署后拿到服务域名，配置到小程序后台 request / downloadFile 合法域名。

> 默认域名 `*.tcloudbaseapp.com` 建议仅测试用；正式商用请绑定**你自己已备案的域名**，否则小程序合法域名可能无法通过，且默认域名有限流。

