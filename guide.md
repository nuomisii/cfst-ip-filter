# Cloudflare IP Optimizer for V2RayN — 使用指南

一个图形化工具，自动测速筛选 Cloudflare 最快的 CDN IP，一键导入 V2RayN。

**适合人群：不懂编程，会用 V2RayN 即可。**

---

## 一、准备环境（3 样东西）

### 1. Python 3.8+
- 下载：https://www.python.org/downloads/
- 安装时务必勾选 **"Add Python to PATH"**
- 验证：打开 CMD，输入 `python --version`，显示版本号即成功

### 2. CloudflareSpeedTest
- 下载：https://github.com/XIU2/CloudflareSpeedTest/releases
- 下载 `cfst_windows_amd64.zip`，解压到任意位置
- 记住 `cfst.exe` 所在文件夹路径（例如 `E:\cfst_windows_amd64`）

### 3. V2RayN 客户端
- 已安装并配置好至少一个可用的 Cloudflare 节点
- 记住 `guiConfigs\guiNDB.db` 的路径（通常在 `V2RayN\guiConfigs\guiNDB.db`）

---

## 二、首次运行

1. 解压本工具到任意文件夹
2. 双击 `gui.py`（如果弹出记事本，右键 → 打开方式 → Python）
3. 程序自动弹出两个文件选择窗口：
   - 选择 `cfst.exe`
   - 选择 `guiNDB.db`
4. 路径自动保存，下次无需再选

---

## 三、使用流程

### 第零步：确认关键词（重要！）

工具用"关键词"在 V2RayN 中查找模板节点，默认搜 `edgetunnel`。

如果你的节点不叫这个：
1. 打开 V2RayN，看左侧服务器列表
2. 找到想当模板的节点，记下它的名称中的关键字
3. 把这个关键字填到工具界面的"关键字"输入框

> 模板节点的作用是：用它的配置（端口、SNI、协议等）作为模板，只替换 IP 地址生成新节点。

### 第一步：开始测速

点击 **"开始测速 / 优选"**，等待约 2-5 分钟。状态日志会显示实时进度和结果数量。

### 第二步：查看结果

测速完成后，表格显示延迟最低的 10 个 IP，包含 IP 地址、地区、延迟和速度。

### 第三步：导入 V2RayN

点击 **"导入 V2RayN"** → 确认。打开 V2RayN 即可在左侧看到 **Codex_optimize** 分组，里面有新导入的节点。

> 新节点追加到分组中，不会影响你原有节点。

### 第四步：在 V2RayN 中测真实连接

- 在 V2RayN 中选中 **Codex_optimize** 分组
- 点击⚡闪电图标 → "测试服务器真连接"
- 等待测速完成

### 第五步（可选）：清理慢节点

回到本工具，点 **"查看待删除列表"** → 确认删除速度 < 1 MB/s 的节点。

> 工具不会自动删除任何节点，所有删除操作都需要你手动确认。

---

## 四、按地区筛选 IP

在"地区码"输入框中填写两个字母的国家/地区码，英文逗号分隔：

| 需求 | 地区码 |
|------|--------|
| 只看亚洲 | `HK,SG,JP,TW,KR` |
| 只看欧美 | `US,GB,DE,FR,NL` |
| 特定几个 | `HK,JP,SG` |
| 全都要（不过滤） | 留空 |

### 常用地区码速查

| 码 | 地区 | 码 | 地区 |
|----|------|----|------|
| HK | 香港 | SG | 新加坡 |
| JP | 日本 | TW | 台湾 |
| KR | 韩国 | US | 美国 |
| GB | 英国 | DE | 德国 |
| FR | 法国 | NL | 荷兰 |
| CA | 加拿大 | AU | 澳大利亚 |
| IN | 印度 | BR | 巴西 |
| AE | 阿联酋 | TR | 土耳其 |

---

## 五、更换 IP（重新测速）

重复以上流程即可。新 IP 追加到 Codex_optimize 分组，旧节点保留。

如果想清空旧节点再导入：打开 V2RayN → 右键 Codex_optimize → 删除 → 回到工具重新测速。

---

## 六、回滚配置

每次导入前工具会自动备份数据库。如果导入后出现问题：

1. 点 **"回滚备份"** → 选择一个备份时间点 → "恢复此备份"
2. 重启 V2RayN

备份文件保存在 `backup/` 目录，每个约 100KB。

---

## 七、常见问题排查

### Q1: 双击 gui.py 没反应 / 弹出记事本

- 右键 `gui.py` → 打开方式 → 选择 Python
- 检查是否安装了 Python（CMD 输入 `python --version`）
- 安装 Python 时务必勾选 "Add Python to PATH"

### Q2: 报"cfst.exe 路径无效"

cfst.exe 被移动或删除了。点"浏览"按钮重新选择路径。

### Q3: 点开始测速后一直"运行中.."，很久不动，最后超时

**最常见原因：防火墙/杀毒软件拦截了 cfst.exe 的网络访问。**

解决方法：
1. 将 cfst.exe 所在文件夹加入杀毒软件白名单
2. Windows Defender：设置 → 病毒和威胁防护 → 排除项 → 添加 cfst.exe 文件夹
3. 尝试右键 cfst.exe → "以管理员身份运行"一次
4. 确认网络通畅，能正常访问外网

**如果是旧版 cfst.exe**，可能不支持 `-httping`。下载 v2.3.5+：https://github.com/XIU2/CloudflareSpeedTest/releases

### Q4: 测速完成但结果为空

- 检查"地区码"是否填了不存在的地区 → 清空再测
- 查看状态日志是否有红色错误提示

### Q5: 导入后 V2RayN 看不到新节点

- 重启 V2RayN
- 展开左侧列表，找到 **Codex_optimize** 分组
- 右键空白处 → "刷新"

### Q6: 提示"未找到 'xxx' 的模板"

关键字不匹配。打开 V2RayN 看你的节点叫什么，把关键字改成它名字里的一个词。

关键字是模糊匹配（不区分大小写）。例如节点叫"我的香港CF节点"：
- 填 `香港` → 匹配 ✅
- 填 `cf` → 匹配 ✅
- 填 `美国` → 不匹配 ❌

### Q7: 备份文件太多

删掉 `backup/` 文件夹中的旧文件，保留最近 1-2 个。

---

## 八、高级

### 调整测速数量

用记事本打开 `gui.py`，找到：
```python
cmd = [exe, "-n", "800", "-httping"]
```

- `800` → 测 800 个 IP，约 2-5 分钟
- `400` → 更快但可能不够准
- `1500` → 更准但更慢

### 打包成单个 EXE（发给不用 Python 的人）

```bash
pip install pyinstaller
pyinstaller --onefile --noconsole --add-data "core;core" gui.py
```

`dist/gui.exe` 可单独运行，不需要装 Python。

---

## 九、文件说明

| 文件 | 说明 |
|------|------|
| `gui.py` | 主程序 |
| `core/` | 核心代码，不要修改 |
| `guide.md` | 本文件 |
| `config.json` | 路径配置（首次运行后生成） |
| `backup/` | 数据库备份（运行时生成） |

---

## 十、相关链接

- CloudflareSpeedTest: https://github.com/XIU2/CloudflareSpeedTest
- V2RayN: https://github.com/2dust/v2rayN