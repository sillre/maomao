<div align="center">

# 🎬 Maomao WebDAV 

*基于 WebDAV 协议的极轻量级“无状态”影视聚合网关*

[![Python](https://img.shields.io/badge/Python-3.8+-blue.svg)](https://www.python.org/)
[![Docker](https://img.shields.io/badge/Docker-Supported-blue.svg)](https://www.docker.com/)
[![Release](https://img.shields.io/badge/Release-V1.0.5_稳定版-orange.svg)]()
[![License](https://img.shields.io/badge/License-MIT-green.svg)](https://opensource.org/licenses/MIT)

专为 **Apple TV / VidHub / Infuse / 网易爆米花** 打造的终极万部级私人影院解决方案。

</div>

---

> **告别庞大的 NAS 硬盘阵列，抛弃年付的阿里云盘与夸克网盘！**
> Maomao 是一个纯 Python 编写的动态流媒体桥接中间件。只需 **30MB** 内存，即可让您的播放器瞬间拥有全网近万部最新、最高清的精选影视资源。永不失效，即点即播！

*注：由于源站限制，目前主打 1080P 高清秒播，暂非全量 4K 片源。*

## ✨ V1.0.5 核心特性（完整变更见 [CHANGELOG.md](./CHANGELOG.md)）

* 🖥️ **内置 Web 实时监控控制台 (`/console`)**
    浏览器访问 `http://您的设备IP:8787/console` 即可实时查看搜片、测速与播放透传日志（最近 800 条）。
    > ⚠️ **安全提醒**：控制台默认免密，**仅限局域网内网使用，切勿将 8787 端口暴露至公网**。

* 🚀 **剧集动态集数 + 历史源持久化 (`play_history.json`)**
    进入剧集目录按真实源动态生成 `S01E01` 规范集数列表，并持久化记忆历史可用源；同时修复电影 `[0001-0500]` 分页误触发搜索与上游接口 `NoneType` 崩溃问题。

* ⚡️ **动态能效比测速探针**
    **彻底击碎晚高峰卡顿魔咒！** 首创秒表测速机制。当您点击播放时，系统并发向全网发射 HEAD 探针，不仅测量真实切片体积（防假高清），更计算网络延迟。以 `(体积/延迟)` 的能效比作为最终排名，物理剔除“假死/超慢”的 CDN 节点。

* 🛡️ **SSL 降维防弹衣**
    专为极其严苛的 Apple tvOS 安全机制打造。拦截所有 HTTPS 盗版源的过期/野鸡证书，强制降级直连源为 HTTP，彻底解决 Apple TV 播放时频发的“网络异常”问题。

* 🔪 **纯净双轨切源系统 (无状态)**
    抛弃容易引发死循环的臃肿“续播记忆”。
    * **电影**：利用伪装后缀完美触发高级播放器的版本折叠菜单，手动秒切画质（4K / 1080P / 720P）。
    * **剧集**：恢复单集单文件，利用 `3秒~60秒` 黄金窗口期，只需在电视上退出重进即可瞬间完成源站切换；超过 60 秒则自动重置回最优源。

* 🛑 **绝对净网过滤器**
    内置强悍的本地日期校验与正则表达式，彻底抹杀 TMDB 接口返回的“未来未公映影片”及国内无法搜索的“纯英文冷门剧”，确保海报墙 **100% 可播放**。

* 📦 **离线片库支持 (开箱即用)**
    自带万部经过严格清洗的离线纯净数据库 (v7)。**小白用户完全不需要配置 TMDB API Key** 即可完美运行，彻底抹平使用门槛！

---

## 🚀 部署指南 (一键安装)

本程序完美支持 OpenWrt、群晖、威联通或任何带有 Docker 环境的 Linux 服务器。

### 1. 登录终端
使用 SSH 工具连接到您的软路由或 Linux 物理机。

### 2. 执行一键安装脚本
直接复制以下整行命令并回车，脚本将自动拉取代码、构建镜像并在后台启动：

```bash
curl -s https://raw.githubusercontent.com/sillre/maomao/main/install_maomao.sh | bash
```
(💡 运行后，您可以选择填入自己的 TMDB Key 开启每日自动抓取，或直接回车使用内置离线片库；若填写了 TMDB Key 且无法直连官方接口，还可按提示填写可选的 TMDB 反代地址)

#### 片库更新机制（TMDB 主 + 免翻墙自动兜底）
为了解决国内网络无法直连 TMDB 官方接口的问题，程序内置了三级片库更新策略：

1. **主渠道 — TMDB**：若配置了 `TMDB_KEY` 且能访问官方接口（或你自备的反代），优先使用 TMDB 扫库；首页连不上时立即中止并切换兜底。
2. **辅渠道 A — 镜像同步片库**：未配置 `TMDB_KEY` 或 TMDB 获取失败时，自动依次通过 `cdn.jsdelivr.net`、`gh-proxy.com`、`raw.githubusercontent.com` 同步最新预置片库（失败保留本地数据）。
3. **辅渠道 B — 豆瓣热榜（入库前可播校验） / 采集站**：自动抓取豆瓣热门/最新电影与热门剧集，**写入片库前并发校验是否能精准搜到真实 `.m3u8` 播放地址**（搜不到则不进海报墙）；豆瓣不可用时再自动回退至活跃采集站近 7 天严格过滤后的新片/新剧。

#### 环境变量说明（可选）
在 `docker-compose.yml` 的 `environment` 中支持以下变量：

| 变量名 | 是否必填 | 说明 |
|---|---|---|
| `TZ` | 推荐 | 时区，默认 `Asia/Shanghai` |
| `TMDB_KEY` | 可选 | TMDB API Key；留空则使用内置离线片库 (`tmdb_massive_lib_v7.json`) |
| `TMDB_BASE_URL` | 可选 | **已内置 TMDB 反代变量入口**（也兼容别名 `TMDB_PROXY`），例如 `https://your-tmdb-proxy.example.com` 或 `https://your-tmdb-proxy.example.com/3`（自动去末尾 `/` 并补全 `/3`）。**需要你自备反代服务器地址**；留空则默认使用官方接口，若无法获取 TMDB 内容会自动切换豆瓣热榜等兜底更新 |

示例：
```yaml
    environment:
      - TZ=Asia/Shanghai
      - TMDB_KEY=你的TMDB_API_Key
      - TMDB_BASE_URL=https://your-tmdb-proxy.example.com
```
> 提示：项目本身**不内置公共反代域名**，如需反代请自行部署（如 Cloudflare Workers / Nginx 反向代理 `api.themoviedb.org`）。修改 `docker-compose.yml` 后执行 `docker compose up -d`（旧版环境用 `docker-compose up -d`）生效。
### 3. 配置播放器

安装完成后，打开您的手机或电视播放器（网易爆米花、VidHub、Infuse、SenPlayer 等一切支持 WebDAV 的播放器）：

导航至 添加文件源 -> 添加 WebDAV (或 HTTP)

地址 / URL：http://您的设备IP:8787 (例如 http://192.168.1.1:8787)

用户名：留空（如果报错请尝试填写 admin）
密码：留空

---
### 🛠️ 更新指南

老用户请重新执行一次一键安装命令以获取最新版本的 Maomao：

无需漫长的 build 重构，1秒钟瞬间生效，立刻享受您的终极万部级私人影院！🍿

---
## 📜 声明与协议

- **开源协议**：本项目基于 [MIT License](./LICENSE) 协议开源，软件按“原样”提供，作者不对任何直接或间接损失承担责任。
- **技术研究**：本项目仅用于个人技术学习与 HTTP/WebDAV 协议研究，**请仅在家庭局域网内使用，勿用于商业运营或公开公网部署**（内置控制台默认免密）。
- **免责与版权声明**：
  - 本项目不存储、不制作、不分发、不转码任何音视频实体文件，仓库内仅包含公开片名元数据，播放链接均来自第三方公开接口。
  - 本项目与 TMDB、豆瓣及任何第三方数据源站点均无隶属、合作或背书关系（This product uses the TMDB API but is not endorsed or certified by TMDB.）。
  - 第三方内容及播放链接的合法性、可用性与版权归原站点所有；用户在使用过程中请自行遵守所在地法律法规。
  - 如权利人认为仓库中的任何元数据、接口示例或内容涉及侵权，请通过 GitHub Issues 联系，核实后将及时移除。

---

## Star History

[![Star History Chart](https://api.star-history.com/svg?repos=sillre/maomao&type=date&legend=top-left)](https://www.star-history.com/#sillre/maomao&type=date&legend=top-left)
