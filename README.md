# Cloudflare IP Optimizer for V2RayN

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Platform](https://img.shields.io/badge/Platform-Windows-blue.svg)](https://www.microsoft.com/windows)
[![Python](https://img.shields.io/badge/Python-3.8%2B-green.svg)](https://www.python.org/)

> 一个图形化工具：自动测速筛选 Cloudflare 最快的 CDN IP，一键导入 V2RayN。
> A GUI tool that finds the fastest Cloudflare CDN IPs and imports them into V2RayN with one click.

**适合不懂编程的人——双击就能用。**

---

## ✨ 功能特性

- 🖱️ 图形界面（Tkinter），无需命令行
- ⚡ 自动调用 [CloudflareSpeedTest](https://github.com/XIU2/CloudflareSpeedTest) 测速
- 🌍 支持按国家/地区筛选（HK、SG、JP、US 等 17+ 地区）
- 📊 自动展示延迟最低的 Top 10 IP（含地区、延迟、下载速度）
- 🔄 一键导入 V2RayN，自动创建 `Codex_optimize` 分组
- 💾 导入前自动备份数据库，可一键回滚
- 🧹 智能识别慢节点（< 1 MB/s），确认后一键删除
- 🧵 多线程设计，测速时不卡界面

---

## 📦 依赖工具

本项目依赖以下工具，请在使用前安装好。三者均免费开源。

### 1. Python（运行环境）

本工具是用 Python 写的，需要 Python 来运行。

- **用途**：运行 `gui.py` 图形界面
- **版本要求**：3.8 及以上
- **下载地址**：https://www.python.org/downloads/
- **注意**：安装时务必勾选 **"Add Python to PATH"**

### 2. CloudflareSpeedTest（测速引擎）

本工具的测速核心，负责实际测试各 IP 的延迟和下载速度。

- **用途**：提供 `cfst.exe`，执行 IP 测速并输出结果
- **下载地址**：https://github.com/XIU2/CloudflareSpeedTest
- **下载文件**：`cfst_windows_amd64.zip`，解压后得到 `cfst.exe`
- **作者**：XIU2（开源项目）

### 3. V2RayN（代理客户端）

测速出的 IP 最终要导入到这里使用。

- **用途**：承载 Cloudflare 节点，实际用于代理连接
- **下载地址**：https://github.com/2dust/v2rayN
- **要求**：已配置好至少一个可用的 Cloudflare 节点
- **作者**：2dust（开源项目）

---

## 📋 环境要求（速查表）

| 依赖 | 说明 | 下载 |
|------|------|------|
| Windows | 操作系统 | - |
| Python 3.8+ | 安装时勾选 **Add Python to PATH** | [python.org](https://www.python.org/downloads/) |
| CloudflareSpeedTest | 测速引擎 | [XIU2/CloudflareSpeedTest](https://github.com/XIU2/CloudflareSpeedTest/releases) |
| V2RayN | 已配置至少一个可用节点 | [2dust/v2rayN](https://github.com/2dust/v2rayN) |

> 本项目仅使用 Python 标准库，**无需 pip 安装任何第三方包**。

---

## 🚀 快速开始

### 1. 获取代码

```bash
git clone https://github.com/<你的用户名>/<仓库名>.git
```

或直接下载 ZIP 解压。

### 2. 运行

双击 `gui.py`，或在终端执行：

```bash
python gui.py
```

> 若双击弹出记事本：右键 `gui.py` → 打开方式 → 选择 Python。

### 3. 首次配置

程序会自动弹出两个文件选择窗口：
1. 选择 `cfst.exe`（CloudflareSpeedTest 解压目录下）
2. 选择 `guiNDB.db`（V2RayN 的 `guiConfigs\guiNDB.db`）

路径自动保存，下次无需重复选择。

---

## 📖 使用流程

| 步骤 | 操作 |
|------|------|
| 0️⃣ | 确认「关键字」——工具用它匹配 V2RayN 中的模板节点（默认 `edgetunnel`） |
| 1️⃣ | 点「开始测速/优选」，等待 2-5 分钟 |
| 2️⃣ | 查看延迟最低的 Top 10 IP |
| 3️⃣ | 点「导入 V2RayN」，自动创建 `Codex_optimize` 分组 |
| 4️⃣ | 在 V2RayN 中选中分组 → 点⚡闪电图标 → 测试真实连接 |
| 5️⃣ | （可选）点「查看待删除列表」清理慢节点 |

> 工具**不会自动删除任何节点**，所有删除操作都需要手动确认。

### 按地区筛选 IP

在「地区码」输入框填写国家码（逗号分隔）：

| 需求 | 地区码 |
|------|--------|
| 只看亚洲 | `HK,SG,JP,TW,KR` |
| 只看欧美 | `US,GB,DE,FR,NL` |
| 全都要 | 留空 |

完整地区码速查见 [guide.md](guide.md)。

---

## 📁 项目结构

```
Better IP/
├── gui.py          # 图形界面主程序
├── core/           # 核心代码
│   ├── cfscanner.py    # 调用 cfst.exe + 解析结果
│   ├── filter.py       # 国家/地区筛选 + IATA 映射
│   ├── v2rayn.py       # V2RayN 数据库读写
│   └── models.py       # 数据结构
├── guide.md        # 详细使用指南
└── README.md       # 本文件
```

---

## ❓ 常见问题

<details>
<summary>测速一直卡住/超时？</summary>

多为杀毒软件拦截了 `cfst.exe` 的网络访问。将 cfst.exe 所在目录加入白名单，或右键以管理员身份运行一次。
</details>

<details>
<summary>导入后 V2RayN 看不到新节点？</summary>

重启 V2RayN，或在服务器列表右键刷新。
</details>

<details>
<summary>提示"未找到模板"？</summary>

把「关键字」改成你节点名称中的实际关键词（模糊匹配，不区分大小写）。
</details>

<details>
<summary>测速成功但结果为空？</summary>

检查「地区码」是否填了不存在的地区，或查看日志中的错误提示。
</details>

更多问题见 [guide.md](guide.md) 第七章。

---

## ⚠️ 免责声明

本工具仅用于**学习交流与网络技术研究**。请遵守当地法律法规，勿用于任何非法用途。使用本工具产生的任何后果由使用者自行承担。

---

## 📜 开源协议

[MIT License](LICENSE)

## 🙏 致谢

- [XIU2/CloudflareSpeedTest](https://github.com/XIU2/CloudflareSpeedTest) — 核心测速引擎
- [2dust/v2rayN](https://github.com/2dust/v2rayN) — V2Ray 客户端
