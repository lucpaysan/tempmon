# TempMon — 轻量级 macOS 硬件温度检测工具

> 单文件、点击即用、零常驻的 macOS 硬件温度 GUI。
> 觉得机器热？点一下「刷新」就知道。

![MacBook Pro 适用](https://img.shields.io/badge/macOS-12%2B-blue) ![Python](https://img.shields.io/badge/Python-3.9%2B-green) ![License](https://img.shields.io/badge/license-MIT-lightgrey)

---

## ✨ 功能

| 类别 | 信息 |
|------|------|
| 🌡 温度 | CPU 各核心 / GPU / 电池 |
| 🌀 风扇 | 各风扇实时转速 (RPM) |
| 📊 系统 | CPU 占用 / 内存占用 / 电池电量 |
| 🎨 可视化 | 每个数值配颜色温度条 + 状态文字 |

**颜色含义**：
- 🟢 **绿** (< 60°C)：正常
- 🟡 **黄** (60–75°C)：偏高
- 🟠 **橙** (75–85°C)：很热，建议检查后台进程或清理风扇
- 🔴 **红** (≥ 85°C)：危险，建议立即排查

---

## 📦 文件结构

```
~/Desktop/programme test/温度/
├── tempmon.py              # 核心程序（单文件）
├── tempmon.command         # 双击启动脚本（开发模式）
├── setup.py                # py2app 打包配置
├── requirements.txt        # Python 依赖
├── README.md               # 本文件
├── build/                  # py2app 中间产物
└── dist/
    └── TempMon.app         # ✅ 打包好的应用程序（双击这个）
```

---

## 🚀 快速开始（推荐）

### 方式一：直接用打包好的 .app（最简单）

1. 打开 Finder，进入 `dist/` 文件夹
2. **右键** `TempMon.app` → **打开**（首次运行需确认 Gatekeeper）
3. 弹出授权框时输入管理员密码（5 分钟内再次打开免输）
4. 点击右上角 **🔄 刷新** 按钮即可看到温度

> 💡 把 `TempMon.app` 拖到「应用程序」文件夹或 Dock，下次一键启动。

### 方式二：用启动脚本（开发模式）

适合修改代码后立即看到效果：

```bash
cd ~/Desktop/programme\ test/温度
./tempmon.command
```

或终端里：

```bash
python3 tempmon.py
```

---

## 🔧 依赖安装（如需重新打包）

```bash
pip3 install -r requirements.txt
```

依赖说明：
- `psutil` ≥ 5.9.0 — 读取 CPU/内存/电池（**运行必备**）
- `py2app` ≥ 0.28 — 仅打包时需要

> macOS Monterey 自带 Python 3，无需额外安装 Python。

---

## 🏗 重新打包 .app

```bash
cd ~/Desktop/programme\ test/温度
python3 setup.py py2app
# 输出在 dist/TempMon.app
```

---

## 🎯 使用场景

### 日常排查
1. 打开应用
2. 点 **刷新**
3. 看温度条颜色：
   - 全绿？→ 机器健康
   - 有黄/橙？→ 检查 Activity Monitor 里的高 CPU 进程
   - 有红？→ 立即排查，考虑关机冷却

### 压力测试
1. 打开应用，先点一次刷新记录基线
2. 启动视频转码 / 虚拟机 / 大型编译
3. 再点刷新，对比温度变化
4. 观察风扇转速是否随之提升

### 拒绝授权的场景
- 如果不想输密码：点刷新 → 拒绝授权
- 应用仍会显示 CPU/内存/电池占用（这些不需要 sudo）
- 仅温度和风扇区域显示"无数据"

---

## ⚙️ 技术细节

### 数据来源
- **温度 / 风扇**：Apple 自带 `powermetrics` 命令（需 sudo）
- **CPU/内存/电池**：`psutil`（无需 sudo）

### 为什么需要 sudo？
macOS 的 SMC（系统管理控制器）传感器数据只对 root 用户开放。这是 Apple 的安全限制，无法绕过。密码会缓存在 `/var/db/auth.db`，**5 分钟内多次采集免输**。

### 通用二进制
打包的 .app 同时支持：
- Intel Mac（x86_64）— 您的 MacBookPro11,4
- Apple Silicon（arm64）— 未来机型也兼容

---

## 🛠 故障排除

### 问题 1：双击 .app 没反应 / 闪退
**原因**：Gatekeeper 拦截
**解决**：右键 → 打开 → 在弹窗中点「打开」

### 问题 2：刷新后所有温度都显示"—"
**原因**：未授权或 `powermetrics` 输出格式不兼容
**解决**：
1. 终端运行 `sudo powermetrics -s smc -i 1000 -n 1 | head -40`
2. 如果能看到 `CPU X temperature:` 字样，授权应能解决问题
3. 如果没有这些字段，说明本机 powermetrics 输出格式有差异，把终端输出贴给我可以适配

### 问题 3：`ModuleNotFoundError: No module named 'psutil'`
**解决**：`pip3 install psutil`

### 问题 4：温度数字异常（负数或 > 120°C）
**原因**：解析正则与本机输出不匹配
**解决**：把 `sudo powermetrics -s smc -i 1000 -n 1` 的实际输出贴给我，我适配正则

---

## 🔍 阈值参考（仅供参考）

| 状态 | CPU 温度 | 建议 |
|------|----------|------|
| 正常 | < 70°C | 无需处理 |
| 偏高 | 70–85°C | 检查后台进程、确保通风 |
| 危险 | 85–95°C | 立即停止高负载任务 |
| 过热 | > 95°C | **立即关机**，避免硬件损伤 |

> MacBook Pro 2015 款常见高温原因：导热硅脂干化、风扇积灰。建议每 2–3 年清理一次。

---

## 📜 许可

本工具基于 MIT 风格自由使用。核心数据来自 Apple 原生命令和开源 `psutil` 库。

---

## 🆚 与其他工具对比

| 工具 | 实时 | 体积 | 价格 | 是否推荐 |
|------|------|------|------|----------|
| **TempMon（本工具）** | 按需 | 48 MB | 免费 | ✅ 轻量、临时排查首选 |
| iStat Menus | 是 | ~20 MB | $11.99 | 长期监控 |
| Fanny Widget | 是 | 小 | 免费 | 通知中心 Widget |
| TG Pro | 是 | 中 | $9.99 | 高级用户 |
| `sudo powermetrics` | 命令行 | 0 | 免费 | 极客 |

---

## 🧪 开发计划

如果将来需要，可以扩展：
- [ ] 历史折线图（matplotlib）
- [ ] 菜单栏常驻模式（rumps）
- [ ] 高温自动告警
- [ ] CSV 日志导出
- [ ] SwiftUI 重写以减小体积

需要哪个功能可以告诉我。