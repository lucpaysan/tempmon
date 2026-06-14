#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TempMon — 轻量级 macOS 硬件温度检测工具
基于 powermetrics + psutil，单文件、Tkinter GUI、点击刷新即采样。

数据来源：
  - powermetrics (Apple 原生，需 sudo) : CPU/GPU/电池温度、风扇转速
  - psutil (无需 sudo) : CPU/内存/电池占用
"""

import re
import sys
import subprocess
import threading
import time
import tkinter as tk
from tkinter import ttk
from tkinter.font import Font
from datetime import datetime

try:
    import psutil
except ImportError:
    print("缺少依赖 psutil，请先运行: pip3 install psutil", file=sys.stderr)
    sys.exit(1)


# ============== 配置 ==============
APP_TITLE = "TempMon — 硬件温度检测"
WINDOW_W, WINDOW_H = 540, 680

# 温度颜色阈值（摄氏度）
TEMP_COOL = 60     # < 60 绿
TEMP_WARN = 75     # 60-75 黄（偏高）
TEMP_HOT  = 85     # 75-85 橙（很热）
# >= 85 红（危险）

# 进度条满量程
TEMP_BAR_MAX = 100  # 0-100°C 映射到 0-100% 进度
PERCENT_BAR_MAX = 100

# 圆角半径（macOS 26 Liquid Glass 规范：面板 12-14 px）
RADIUS_PANEL = 14
RADIUS_BTN   = 8
RADIUS_BAR   = 4

# 字体（macOS 系统字体）
FONT_FAMILY = "Helvetica Neue"
FONT_MONO   = "SF Mono"


def detect_dark_mode() -> bool:
    """
    检测系统是否处于深色模式。macOS 用 `defaults read` 读取 AppleInterfaceStyle。
    返回 True = 深色模式，False = 浅色模式。
    """
    try:
        r = subprocess.run(
            ['defaults', 'read', '-g', 'AppleInterfaceStyle'],
            capture_output=True, text=True, timeout=2
        )
        return r.stdout.strip().lower() == 'dark'
    except Exception:
        return False


# ============== 主题（macOS 26 Liquid Glass 风格）==============
#
# 设计参考：
#   - 浅色模式：奶白玻璃面板 + 柔和阴影 + SF Pro 字体
#   - 深色模式：石墨玻璃面板 + 蓝紫强调色
#   - 圆角：面板 14px、按钮 8px、进度条 4px
#   - 强调色：System Blue (#007AFF 浅色 / #0A84FF 深色)
#   - 文字层级：主色 / 次级 (#6E6E73) / 三级 (#AEAEB2)

LIGHT_THEME = {
    'name': 'light',
    # 窗口与背景
    'bg':           '#ECECEC',   # 桌面上看到的浅灰背景（系统墙纸透出来的感觉）
    'bg_solid':     '#F5F5F7',   # 面板深一层底色（用于圆角填充）
    # 玻璃面板
    'panel':        '#FFFFFF',   # 玻璃主色
    'panel_border': '#D1D1D6',   # 1px 描边（细但可见）
    'panel_shadow': '#C8C8CC',   # 投影底色（浅灰，模拟 alpha 12%）
    # 文字
    'fg':           '#1D1D1F',   # 主文字（Apple 深灰，不用纯黑）
    'fg_dim':       '#6E6E73',   # 次级文字
    'fg_tertiary':  '#AEAEB2',   # 三级文字
    # 强调色
    'accent':       '#007AFF',   # System Blue（浅色）
    'accent_hover': '#0A84FF',
    # 按钮
    'btn_bg':       '#007AFF',
    'btn_fg':       '#FFFFFF',
    'btn_secondary_bg': '#F5F5F7',
    'btn_secondary_fg': '#1D1D1F',
    # 进度条
    'bar_track':    '#EDEDEF',   # 进度条底色
    # 温度色（Liquid Glass 上稍亮一点，对比度更好）
    'temp_ok':      '#34C759',   # SF Green
    'temp_warn':    '#FFD60A',   # SF Yellow
    'temp_hot':     '#FF9F0A',   # SF Orange
    'temp_crit':    '#FF3B30',   # SF Red
    # 标题栏装饰
    'title_color':  '#1D1D1F',
}

DARK_THEME = {
    'name': 'dark',
    # 窗口与背景
    'bg':           '#1E1E1E',   # 深色玻璃下看到的底
    'bg_solid':     '#1C1C1E',
    # 玻璃面板
    'panel':        '#2C2C2E',   # 深色二级背景（vibrancy 上看到的颜色）
    'panel_border': '#3A3A3C',   # 半透明白边
    'panel_shadow': '#000000',   # 深色模式下阴影偏弱
    # 文字
    'fg':           '#F5F5F7',
    'fg_dim':       '#98989D',
    'fg_tertiary':  '#636366',
    # 强调色
    'accent':       '#0A84FF',
    'accent_hover': '#409CFF',
    # 按钮
    'btn_bg':       '#0A84FF',
    'btn_fg':       '#FFFFFF',
    'btn_secondary_bg': '#2C2C2E',
    'btn_secondary_fg': '#F5F5F7',
    # 进度条
    'bar_track':    '#3A3A3C',
    # 温度色（深色下保持饱和）
    'temp_ok':      '#30D158',
    'temp_warn':    '#FFD60A',
    'temp_hot':     '#FF9F0A',
    'temp_crit':    '#FF453A',
    # 标题栏装饰
    'title_color':  '#F5F5F7',
}


class Theme:
    """当前激活的主题；在 dark/light 之间切换时所有 widget 重新着色。"""
    def __init__(self):
        self.dark = detect_dark_mode()
        self.t = DARK_THEME if self.dark else LIGHT_THEME

    def toggle(self):
        self.dark = not self.dark
        self.t = DARK_THEME if self.dark else LIGHT_THEME

    # 便捷属性
    @property
    def bg(self): return self.t['bg']
    @property
    def panel(self): return self.t['panel']
    @property
    def panel_border(self): return self.t['panel_border']
    @property
    def panel_shadow(self): return self.t['panel_shadow']
    @property
    def fg(self): return self.t['fg']
    @property
    def fg_dim(self): return self.t['fg_dim']
    @property
    def fg_tertiary(self): return self.t['fg_tertiary']
    @property
    def accent(self): return self.t['accent']
    @property
    def accent_hover(self): return self.t['accent_hover']
    @property
    def btn_bg(self): return self.t['btn_bg']
    @property
    def btn_fg(self): return self.t['btn_fg']
    @property
    def bar_track(self): return self.t['bar_track']
    @property
    def title_color(self): return self.t['title_color']
    @property
    def btn_secondary_bg(self): return self.t['btn_secondary_bg']
    @property
    def btn_secondary_fg(self): return self.t['btn_secondary_fg']
    @property
    def temp_ok(self): return self.t['temp_ok']
    @property
    def temp_warn(self): return self.t['temp_warn']
    @property
    def temp_hot(self): return self.t['temp_hot']
    @property
    def temp_crit(self): return self.t['temp_crit']


# ============== 数据采集层 ==============

def request_sudo_and_collect(timeout: int = 30) -> dict:
    """
    通过 osascript 弹出系统原生授权框，并在授权上下文中直接执行 powermetrics。

    为什么不在外面用 sudo？
    macOS 的 sudo 密码缓存绑定到会话 TTY/进程树。osascript 弹出的授权框
    在一个独立进程中完成认证，该进程退出后缓存不会自动留给调用方。
    但如果我们让 osascript **直接**执行 powermetrics，就能在认证上下文中
    把数据带回来——这是唯一稳定可用的方案。

    返回值同 _parse_powermetrics 的字典结构；用户拒绝时返回 {'error': ..., 'denied': True}。
    """
    script = (
        'do shell script "/usr/bin/powermetrics -s smc -i 1000 -n 1" '
        'with administrator privileges '
        'with prompt "TempMon 需要管理员权限以读取硬件温度传感器"'
    )
    try:
        r = subprocess.run(
            ['osascript', '-e', script],
            capture_output=True, text=True, timeout=timeout
        )
        if r.returncode != 0:
            stderr = (r.stderr or '').strip()
            # 用户拒绝时: "User canceled" (osascript -128)
            denied = (r.returncode == -128 or
                      'canceled' in stderr.lower() or
                      'cancel' in stderr.lower())
            return {
                'error': f'用户{"拒绝授权" if denied else "授权失败"}',
                'denied': denied,
            }
        return _parse_powermetrics(r.stdout)
    except subprocess.TimeoutExpired:
        return {'error': '等待授权超时', 'denied': True}
    except Exception as e:
        return {'error': f'授权异常: {e}', 'denied': True}


def _parse_powermetrics(text: str) -> dict:
    """
    解析 powermetrics 输出。兼容不同 Mac 型号的 SMC 传感器报告格式。

    已知格式样本:
      [Intel Mac 2015 款 MBP11,4 — 实际测得]
          CPU die temperature: 51.66 C
          Fan: 2153 rpm
      [Apple Silicon 或带独立 GPU 的 Intel Mac]
          CPU 0 temperature: 65.0 C
          CPU 1 temperature: 64.0 C
          GPU die temperature: 70.0 C
          Battery: 35.0 C
          Fan 1 Speed: 2500 RPM
    """
    result = {
        'cpu_cores': [],       # 逐核: [(core_id_str, temp_float), ...]
        'cpu_die_temp': None,  # 整颗 CPU 封装温度（Intel Mac 常见）
        'gpu': None,           # GPU die 温度（很多 Intel Mac 不报告）
        'battery_temp': None,  # 电池温度（很多 Intel Mac 不报告）
        'fans': [],            # [(fan_id_str, rpm_int), ...]
        'has_smc_data': False, # 是否解析到任何 SMC 传感器数据
        'error': None,
    }

    # 1. CPU 逐核温度: "CPU 0 temperature: 65.0 C"
    for m in re.finditer(
        r'CPU\s+(\d+)\s+[A-Za-z]*\s*temperature[:\s]+([\d.]+)\s*C',
        text, re.IGNORECASE
    ):
        try:
            result['cpu_cores'].append((m.group(1), float(m.group(2))))
            result['has_smc_data'] = True
        except ValueError:
            pass

    # 2. CPU die 温度: "CPU die temperature: 51.66 C"（Intel Mac 常见）
    if not result['cpu_cores']:
        m = re.search(
            r'CPU\s+die\s+temperature[:\s]+([\d.]+)\s*C',
            text, re.IGNORECASE
        )
        if m:
            try:
                result['cpu_die_temp'] = float(m.group(1))
                result['has_smc_data'] = True
            except ValueError:
                pass

    # 3. GPU die 温度：兼容多种写法
    for pattern in [
        r'GPU\s+die\s+temperature[:\s]+([\d.]+)\s*C',
        r'GPU\s+temperature[:\s]+([\d.]+)\s*C',
    ]:
        m = re.search(pattern, text, re.IGNORECASE)
        if m:
            try:
                result['gpu'] = float(m.group(1))
                result['has_smc_data'] = True
                break
            except ValueError:
                pass

    # 4. 电池温度：很多 Intel Mac 不报告
    for pattern in [
        r'[Bb]attery\s+temperature[:\s]+([\d.]+)\s*C',
        r'(?:^|\n)\s*[Bb]attery[:\s]+([\d.]+)\s*C',
    ]:
        m = re.search(pattern, text)
        if m:
            try:
                result['battery_temp'] = float(m.group(1))
                result['has_smc_data'] = True
                break
            except ValueError:
                pass

    # 5. 风扇：兼容多种格式
    #   格式 A: "Fan 1 Speed: 2500 RPM"（Apple Silicon / 多个风扇）
    #   格式 B: "Fan: 2153 rpm"（Intel Mac 单风扇，无编号，小写 rpm）
    found_named = re.findall(
        r'Fan\s+(\d+)\s+Speed[:\s]+(\d+)\s*[Rr][Pp][Mm]',
        text
    )
    if found_named:
        for fan_id, rpm in found_named:
            try:
                result['fans'].append((fan_id, int(rpm)))
                result['has_smc_data'] = True
            except ValueError:
                pass
    else:
        # 单风扇格式（独占一行的 "Fan: N rpm"）
        for m in re.finditer(
            r'^Fan[:\s]+(\d+)\s*[Rr][Pp][Mm]',
            text, re.MULTILINE
        ):
            try:
                idx = len(result['fans']) + 1
                result['fans'].append((str(idx), int(m.group(1))))
                result['has_smc_data'] = True
            except ValueError:
                pass

    return result


def collect_psutil() -> dict:
    """采集 CPU/内存/电池占用，无需 sudo。"""
    try:
        cpu_pct = psutil.cpu_percent(interval=0.4)
    except Exception:
        cpu_pct = None

    try:
        mem = psutil.virtual_memory()
        mem_pct = mem.percent
        mem_used_gb = mem.used / (1024 ** 3)
        mem_total_gb = mem.total / (1024 ** 3)
    except Exception:
        mem_pct = mem_used_gb = mem_total_gb = None

    try:
        bat = psutil.sensors_battery()
        bat_pct = bat.percent if bat else None
        bat_plugged = bat.power_plugged if bat else None
    except Exception:
        bat_pct = bat_plugged = None

    return {
        'cpu_percent': cpu_pct,
        'mem_percent': mem_pct,
        'mem_used_gb': mem_used_gb,
        'mem_total_gb': mem_total_gb,
        'battery_percent': bat_pct,
        'battery_plugged': bat_plugged,
    }


# ============== 颜色判定（基于主题）==============

def temp_color(theme: Theme, c):
    """根据温度返回主题色。"""
    if c is None:
        return theme.fg_dim
    if c >= 85:
        return theme.t['temp_crit']
    if c >= 75:
        return theme.t['temp_hot']
    if c >= 60:
        return theme.t['temp_warn']
    return theme.t['temp_ok']


def temp_status_label(c):
    """根据温度返回状态文字。"""
    if c is None:
        return "—"
    if c >= 85:
        return "危险"
    if c >= 75:
        return "很热"
    if c >= 60:
        return "偏高"
    return "正常"


# ============== Canvas 圆角辅助 ==============

def _draw_rounded_rect(canvas, x1, y1, x2, y2, radius, **kw):
    """在 canvas 上画一个圆角矩形，返回所有 id 列表（用于删除）。"""
    r = radius
    pts = [
        x1+r, y1, x2-r, y1,
        x2, y1, x2, y1+r,
        x2, y2-r, x2, y2,
        x2-r, y2, x1+r, y2,
        x1, y2, x1, y2-r,
        x1, y1+r, x1, y1,
    ]
    return canvas.create_polygon(pts, smooth=True, **kw)


# ============== GUI ==============

class GlassPanel(tk.Frame):
    """
    模拟 macOS 26 Liquid Glass 面板（稳健版）：
    - 用 2 层 Frame 实现"圆角感"（外层底色 + 内层卡片）
    - 内层 1px 高亮描边 + 大内边距
    - 顶部贴一个细 Canvas 画"高光"分隔线
    - 故意不做真圆角（Tk 不支持），但通过配色层次 + 圆角进度条达到视觉接近
    """

    def __init__(self, parent, theme: Theme, **kw):
        # 外层带 padding 留给"阴影"（用底色微差模拟）
        super().__init__(parent, bg=theme.bg, **kw)
        self.theme = theme
        # 内层：实际的"玻璃"卡片
        # highlightthickness=1 + highlightbackground 实现细描边
        self.inner = tk.Frame(
            self,
            bg=theme.panel,
            highlightthickness=1,
            highlightbackground=theme.panel_border,
            bd=0
        )
        self.inner.pack(fill="both", expand=True, padx=1, pady=1)

    def repaint_theme(self, t):
        """主题切换时更新颜色。"""
        self.theme = t
        self.configure(bg=t.bg)
        self.inner.configure(
            bg=t.panel,
            highlightbackground=t.panel_border
        )


class TempBar(tk.Frame):
    """一行：标签 + 圆角进度条 + 数值 + 状态文字。"""

    def __init__(self, parent, theme: Theme, label, max_value=100, **kw):
        super().__init__(parent, bg=theme.panel, **kw)
        self.theme = theme
        self.max_value = max_value

        # 左侧标签
        self.lbl_name = tk.Label(
            self, text=label, bg=theme.panel, fg=theme.fg,
            font=(FONT_FAMILY, 13), width=10, anchor="w"
        )
        self.lbl_name.grid(row=0, column=0, sticky="w", padx=(16, 8), pady=8)

        # 中间进度条（Canvas 绘制圆角进度条）
        self.canvas = tk.Canvas(
            self, height=10, bg=theme.panel,
            highlightthickness=0, bd=0
        )
        self.canvas.grid(row=0, column=1, sticky="ew", padx=4, pady=8)

        # 右侧数值
        self.lbl_value = tk.Label(
            self, text="—", bg=theme.panel, fg=theme.fg,
            font=(FONT_MONO, 13, "bold"), width=10, anchor="e"
        )
        self.lbl_value.grid(row=0, column=2, padx=(4, 8), pady=8)

        # 最右侧状态
        self.lbl_status = tk.Label(
            self, text="等待", bg=theme.panel, fg=theme.fg_dim,
            font=(FONT_FAMILY, 11), width=8, anchor="w"
        )
        self.lbl_status.grid(row=0, column=3, padx=(0, 16), pady=8)

        self.grid_columnconfigure(1, weight=1)

        self._last_value = None
        self._last_color = None
        self._last_unit = ""
        self._last_fmt = "{:.1f}"
        self._last_status = None

        # 绑定 Canvas 重绘（窗口 resize 时进度条要重画）
        self.canvas.bind("<Configure>", lambda e: self._repaint())

    def update_value(self, value, color=None, status_text=None, unit="", fmt="{:.1f}"):
        """更新数值；value=None 表示无数据。同步渲染。"""
        self._last_value = value
        self._last_color = color
        self._last_unit = unit
        self._last_fmt = fmt
        self._last_status = status_text
        self._repaint()

    def _repaint(self):
        """根据当前保存的状态重绘。"""
        v = self._last_value
        c = self._last_color
        t = self.theme

        # 数值（先更新 Label，不依赖 Canvas 尺寸）
        if v is None:
            self.lbl_value.config(text="—", fg=t.fg_tertiary)
        else:
            self.lbl_value.config(
                text=self._last_fmt.format(v) + self._last_unit,
                fg=c or t.fg
            )

        # 状态文字
        if self._last_status is not None:
            self.lbl_status.config(
                text=self._last_status,
                fg=c if c else t.fg_dim
            )

        # 进度条（依赖 Canvas 布局，未完成时跳过）
        self.canvas.delete("bar")
        w = self.canvas.winfo_width()
        h = self.canvas.winfo_height()
        if w < 2:
            return
        # 底（始终绘制，提供视觉锚点）
        _draw_rounded_rect(
            self.canvas, 0, 0, w, h, RADIUS_BAR,
            fill=t.bar_track, outline="", tags="bar"
        )
        # 填充
        if v is not None:
            ratio = max(0.0, min(1.0, v / self.max_value))
            fill_w = max(RADIUS_BAR * 2, int(w * ratio))
            _draw_rounded_rect(
                self.canvas, 0, 0, fill_w, h, RADIUS_BAR,
                fill=c or t.fg_dim, outline="", tags="bar"
            )

    def repaint_theme(self, new_theme):
        """主题切换时调用，更新所有颜色。"""
        self.theme = new_theme
        self.configure(bg=new_theme.panel)
        self.lbl_name.config(bg=new_theme.panel, fg=new_theme.fg)
        self.lbl_value.config(bg=new_theme.panel)
        self.lbl_status.config(bg=new_theme.panel)
        self.canvas.config(bg=new_theme.panel)
        self._repaint()


class SectionTitle(tk.Label):
    def __init__(self, parent, theme: Theme, text, **kw):
        super().__init__(
            parent, text=text, bg=theme.bg, fg=theme.fg_dim,
            font=(FONT_FAMILY, 11, "bold"), anchor="w", **kw
        )


class FlatButton(tk.Canvas):
    """
    自绘扁平按钮（macOS 26 风格）：
      - 默认：透明背景 + 主题色文字
      - 悬停：实心填充（浅色蓝/深色蓝）+ 白字
      - 按下：颜色更深 + 微微缩小（挤压感）
      - 禁用：50% 透明
    状态完全可控，不受 ttk/Aqua 干扰。
    """

    def __init__(self, parent, theme: Theme, text, command=None,
                 primary=True, **kw):
        # 计算文字宽度（中文按 2 个字符宽度估算），加内边距
        font_size = 14 if primary else 13
        font_weight = 'bold'
        font = (FONT_FAMILY, font_size, font_weight)
        # 用临时 Font 测量文字宽度
        tmp_font = Font(family=font[0], size=font[1], weight=font[2])
        text_w = tmp_font.measure(text)
        # 内边距左右各 18px
        canvas_w = text_w + 36
        canvas_h = 36

        super().__init__(
            parent, height=canvas_h, width=canvas_w,
            bg=theme.bg, highlightthickness=0, bd=0, **kw
        )
        self.theme = theme
        self.primary = primary
        self._command = command
        self._enabled = True
        self._state = 'normal'  # 'normal' | 'hover' | 'pressed' | 'disabled'
        self._font = font
        self._text = text
        self._draw()

        # 事件
        self.bind('<Enter>', lambda e: self._set_state('hover'))
        self.bind('<Leave>', lambda e: self._set_state('normal'))
        self.bind('<ButtonPress-1>', lambda e: self._set_state('pressed'))
        self.bind('<ButtonRelease-1>', self._on_release)
        self.bind('<Configure>', lambda e: self._draw())
        # 鼠标 cursor
        self.bind('<Enter>', self._on_enter, add='+')
        self.bind('<Leave>', self._on_leave, add='+')

    def _on_enter(self, e):
        self.config(cursor='hand2')

    def _on_leave(self, e):
        self.config(cursor='')

    def _on_release(self, e):
        # 鼠标释放时若仍在按钮上，触发命令
        x, y = e.x, e.y
        w = self.winfo_width()
        h = self.winfo_height()
        if 0 <= x <= w and 0 <= y <= h and self._enabled and self._command:
            self._command()
            self._set_state('hover')
        else:
            self._set_state('normal')

    def _set_state(self, new_state):
        if not self._enabled and new_state != 'disabled':
            return
        self._state = new_state
        self._draw()

    def config_state(self, enabled=True):
        """设置按钮的可用性。"""
        self._enabled = enabled
        self._state = 'disabled' if not enabled else 'normal'
        self._draw()

    def _draw(self):
        t = self.theme
        w = self.winfo_width()
        h = self.winfo_height()
        if w < 2 or h < 2:
            return
        self.delete('all')

        # 配色：浅色 vs 深色；默认 vs 悬停 vs 按下
        if self.primary:
            # 主按钮：实心蓝（与次按钮完全统一风格）
            if self._state == 'normal':
                fill = t.btn_bg         # 蓝色实心
                outline = t.btn_bg
                text_color = t.btn_fg   # 白字
            elif self._state == 'hover':
                fill = t.accent_hover   # 悬停稍亮
                outline = t.accent_hover
                text_color = t.btn_fg
            else:  # pressed
                fill = t.accent_hover   # 按下也是亮蓝
                outline = t.accent_hover
                text_color = t.btn_fg
        else:
            # 次按钮：与主按钮完全一致（蓝实心），保证视觉统一
            if self._state == 'normal':
                fill = t.btn_bg             # 蓝色实心
                outline = t.btn_bg
                text_color = t.btn_fg       # 白字
            elif self._state == 'hover':
                fill = t.accent_hover       # 悬停稍亮
                outline = t.accent_hover
                text_color = t.btn_fg
            else:  # pressed
                fill = t.accent_hover       # 按下也是亮蓝
                outline = t.accent_hover
                text_color = t.btn_fg

        # 圆角矩形背景（半径 8）
        # 在按压状态时微微缩小 1px 模拟挤压
        pad = 1 if self._state == 'pressed' else 0
        x1, y1 = pad, pad
        x2, y2 = w - pad, h - pad
        r = 8

        # 画圆角矩形
        if fill:
            self._rounded_rect(x1, y1, x2, y2, r, fill=fill, outline=outline)
        elif outline:
            self._rounded_rect(x1, y1, x2, y2, r, outline=outline, width=1)

        # 文字（垂直水平居中）
        font = self._font

        # 禁用状态：半透明效果（用 fg_dim）
        if self._state == 'disabled':
            text_color = t.fg_dim

        self.create_text(
            w / 2, h / 2,
            text=self._text,
            fill=text_color,
            font=font,
            anchor='center'
        )

    def _rounded_rect(self, x1, y1, x2, y2, r, **kw):
        """用 polygon 画圆角矩形。"""
        pts = [
            x1+r, y1, x2-r, y1,
            x2, y1, x2, y1+r,
            x2, y2-r, x2, y2,
            x2-r, y2, x1+r, y2,
            x1, y2, x1, y2-r,
            x1, y1+r, x1, y1,
        ]
        return self.create_polygon(pts, smooth=True, **kw)

    def repaint_theme(self, t):
        """主题切换时调用。"""
        self.theme = t
        self.config(bg=t.bg)
        self._draw()


class TempMonApp:
    def __init__(self, root):
        self.root = root
        self.theme = Theme()

        # ttk Style 用于精确控制按钮外观（避开 macOS Aqua）
        self.style = ttk.Style()

        self.root.title(APP_TITLE)
        self.root.configure(bg=self.theme.bg)
        self.root.geometry(f"{WINDOW_W}x{WINDOW_H}")
        self.root.minsize(500, 600)

        self.sudo_ok = False
        self.collecting = False

        # 保存所有 widget 引用，主题切换时统一更新
        self._temp_bars = []  # 所有 TempBar
        self._sys_bars = []   # 系统占用的 TempBar
        self._glass_panels = []  # GlassPanel

        self._build_ui()
        self._update_status("就绪 — 点击「刷新」开始采集")

    def _set_button_style(self, btn, is_primary=True):
        """
        应用 macOS 风格按钮样式（扁平、无 Aqua 干扰）。
        关键：使用 ttk.Style 精确控制，避免 macOS 默认 Aqua 主题污染。
        """
        t = self.theme
        style_name = 'Primary.TButton' if is_primary else 'Secondary.TButton'
        # 更新全局 ttk style
        if is_primary:
            self.style.configure(
                style_name,
                background=t.btn_bg,
                foreground=t.btn_fg,
                borderwidth=0,
                focuscolor='none',
                bordercolor=t.btn_bg,
                lightcolor=t.btn_bg,
                darkcolor=t.btn_bg,
                font=(FONT_FAMILY, 13, 'bold'),
                padding=(18, 8),
            )
            self.style.map(
                style_name,
                background=[('active', t.accent_hover), ('pressed', t.accent_hover),
                            ('disabled', t.btn_bg)],
                foreground=[('disabled', t.btn_fg)],
            )
        else:
            self.style.configure(
                style_name,
                background=t.panel,
                foreground=t.fg,
                borderwidth=1,
                focuscolor='none',
                bordercolor=t.panel_border,
                lightcolor=t.panel,
                darkcolor=t.panel,
                font=(FONT_FAMILY, 12),
                padding=(14, 6),
            )
            self.style.map(
                style_name,
                background=[('active', t.bar_track), ('pressed', t.bar_track)],
                foreground=[('disabled', t.fg_dim)],
            )
        # 应用 style 到按钮
        btn.config(style=style_name, cursor='hand2')

    # ---------- UI 构建 ----------
    def _build_ui(self):
        t = self.theme

        # 顶部标题栏
        top = tk.Frame(self.root, bg=t.bg)
        top.pack(fill="x", padx=20, pady=(18, 8))

        title_frame = tk.Frame(top, bg=t.bg)
        title_frame.pack(side="left")

        tk.Label(
            title_frame, text="🌡  TempMon", bg=t.bg, fg=t.title_color,
            font=(FONT_FAMILY, 20, "bold")
        ).pack(side="left")

        tk.Label(
            title_frame, text="   硬件温度",
            bg=t.bg, fg=t.fg_dim,
            font=(FONT_FAMILY, 12)
        ).pack(side="left")

        self.btn_refresh = FlatButton(
            top, self.theme, text="刷新", command=self.on_refresh,
            primary=True
        )
        self.btn_refresh.pack(side="right")

        # 顶部工具栏（主题切换按钮）
        toolbar = tk.Frame(self.root, bg=t.bg)
        toolbar.pack(fill="x", padx=20, pady=(0, 4))
        self.btn_theme = FlatButton(
            toolbar, self.theme, text="切换主题", command=self.on_toggle_theme,
            primary=False
        )
        self.btn_theme.pack(side="right")

        # === 温度区（玻璃面板） ===
        temp_panel_wrap = GlassPanel(self.root, self.theme)
        temp_panel_wrap.pack(fill="x", padx=20, pady=6)
        self._glass_panels.append(temp_panel_wrap)
        temp_panel = temp_panel_wrap.inner

        SectionTitle(temp_panel, self.theme, "温度传感器").pack(
            fill="x", padx=8, pady=(14, 4)
        )

        # CPU die 温度（Intel Mac 单值；Apple Silicon 多核模式时不显示）
        self.cpu_die_bar = TempBar(
            temp_panel, self.theme, "CPU 温度", max_value=TEMP_BAR_MAX
        )
        self.cpu_die_bar.pack(fill="x")
        self._temp_bars.append(self.cpu_die_bar)

        # CPU 逐核（仅 Apple Silicon 多核场景动态创建）
        self.cpu_bars_frame = tk.Frame(temp_panel, bg=self.theme.panel)
        self.cpu_bars = []  # list of TempBar

        self.gpu_bar = TempBar(
            temp_panel, self.theme, "GPU", max_value=TEMP_BAR_MAX
        )
        self.gpu_bar.pack(fill="x")
        self._temp_bars.append(self.gpu_bar)

        self.battery_bar = TempBar(
            temp_panel, self.theme, "电池", max_value=TEMP_BAR_MAX
        )
        self.battery_bar.pack(fill="x")
        self._temp_bars.append(self.battery_bar)

        # 风扇（动态创建；Intel Mac 通常 1 个，新 Mac 通常 2 个）
        SectionTitle(temp_panel, self.theme, "风扇转速").pack(
            fill="x", padx=8, pady=(14, 4)
        )
        self.fan_bars_frame = tk.Frame(temp_panel, bg=self.theme.panel)
        self.fan_bars_frame.pack(fill="x", padx=4, pady=(0, 14))
        self.fan_bars = []

        # === 系统占用区（玻璃面板） ===
        sys_panel_wrap = GlassPanel(self.root, self.theme)
        sys_panel_wrap.pack(fill="x", padx=20, pady=6)
        self._glass_panels.append(sys_panel_wrap)
        sys_panel = sys_panel_wrap.inner

        SectionTitle(sys_panel, self.theme, "系统占用").pack(
            fill="x", padx=8, pady=(14, 4)
        )

        self.cpu_use_bar = TempBar(
            sys_panel, self.theme, "CPU 占用", max_value=PERCENT_BAR_MAX
        )
        self.cpu_use_bar.pack(fill="x")
        self.cpu_use_bar.lbl_value.config(width=12)
        self._sys_bars.append(self.cpu_use_bar)

        self.mem_bar = TempBar(
            sys_panel, self.theme, "内存占用", max_value=PERCENT_BAR_MAX
        )
        self.mem_bar.pack(fill="x")
        self._sys_bars.append(self.mem_bar)

        self.bat_bar = TempBar(
            sys_panel, self.theme, "电池电量", max_value=PERCENT_BAR_MAX
        )
        self.bat_bar.pack(fill="x", pady=(0, 14))
        self._sys_bars.append(self.bat_bar)

        # === 状态栏 ===
        status_frame = tk.Frame(self.root, bg=self.theme.bg)
        status_frame.pack(fill="x", padx=20, pady=(8, 16), side="bottom")

        self.lbl_auth = tk.Label(
            status_frame, text="● 未授权", bg=self.theme.bg, fg=self.theme.t['temp_hot'],
            font=(FONT_FAMILY, 11, "bold")
        )
        self.lbl_auth.pack(side="left")

        self.lbl_status = tk.Label(
            status_frame, text="", bg=self.theme.bg, fg=self.theme.fg_dim,
            font=(FONT_FAMILY, 11)
        )
        self.lbl_status.pack(side="right")

    def _ensure_cpu_bars(self, n):
        """确保有 n 条 CPU 温度条。"""
        while len(self.cpu_bars) < n:
            bar = TempBar(
                self.cpu_bars_frame, self.theme,
                f"CPU {len(self.cpu_bars)}", max_value=TEMP_BAR_MAX
            )
            bar.pack(fill="x")
            self.cpu_bars.append(bar)
            self._temp_bars.append(bar)

    # ---------- 主题切换 ----------
    def on_toggle_theme(self):
        """切换浅色/深色主题，重新着色所有 widget。"""
        self.theme.toggle()
        self._apply_theme()

    def _apply_theme(self):
        """把所有 widget 重新着色以匹配当前主题。"""
        t = self.theme
        self.root.configure(bg=t.bg)
        # 重新触发所有 GlassPanel 重绘
        for gp in self._glass_panels:
            gp.repaint_theme(t)
        # 所有 TempBar
        for bar in self._temp_bars + self._sys_bars:
            bar.theme = t
            bar.repaint_theme(t)
        # 按钮（FlatButton 自绘）
        self.btn_refresh.repaint_theme(t)
        self.btn_theme.repaint_theme(t)
        # 状态栏
        self.lbl_auth.config(bg=t.bg)
        self.lbl_status.config(bg=t.bg)

    # ---------- 事件 ----------
    def on_refresh(self):
        if self.collecting:
            return
        self.collecting = True
        self.btn_refresh.config_state(enabled=False)
        self._update_status("正在采集传感器数据…")

        # 采集可能耗时 1-2 秒，放后台线程避免 UI 卡顿
        threading.Thread(target=self._do_collect, daemon=True).start()

    def _do_collect(self):
        # 第一步：弹授权框并直接采集 powermetrics（在授权上下文中执行）
        self._update_status("等待管理员授权…")
        pm_data = request_sudo_and_collect()

        # 如果用户拒绝授权，回退到只显示系统占用
        if pm_data.get('denied') or pm_data.get('error'):
            self.sudo_ok = False
            self.lbl_auth.config(text="● 未授权", fg=self.theme.t['temp_hot'])
            sys_data = collect_psutil()
            reason = pm_data.get('error', '未授权')
            self.root.after(0, self._update_sys_only, sys_data,
                            f"{reason} — 仅显示系统占用，温度不可用")
            self._finish_collect()
            return

        # 授权成功
        self.sudo_ok = True
        self.lbl_auth.config(text="● 已授权", fg=self.theme.t['temp_ok'])

        # 第二步：采集 psutil（无需 sudo）
        sys_data = collect_psutil()

        # 第三步：切回主线程更新 UI
        self.root.after(0, self._update_all, pm_data, sys_data)
        self._finish_collect()

    def _finish_collect(self):
        self.collecting = False
        self.root.after(0, lambda: self.btn_refresh.config_state(enabled=True))

    # ---------- UI 更新 ----------
    def _update_all(self, pm, sys_data):
        ts = datetime.now().strftime("%H:%M:%S")
        t = self.theme

        # powermetrics 整体错误
        if pm.get('error'):
            self._update_status(f"⚠ {pm['error']}  ({ts})")
            self._update_sys(sys_data)
            return

        # 没有解析到任何 SMC 数据（可能是输出格式仍未兼容）
        if not pm.get('has_smc_data'):
            self._update_status(f"⚠ 未解析到传感器数据，请把 sudo powermetrics 输出贴给开发者  ({ts})")
            self._update_sys(sys_data)
            return

        # CPU 温度：优先逐核（Apple Silicon），其次 die（Intel Mac）
        cpu_cores = pm.get('cpu_cores') or []
        cpu_die = pm.get('cpu_die_temp')

        if cpu_cores:
            # 多核模式：显示 die 条 + 各核心条
            die_text = f"({len(cpu_cores)} 核均值)"
            self.cpu_die_bar.lbl_name.config(text="CPU 均温")
            avg_temp = sum(ct for _, ct in cpu_cores) / len(cpu_cores)
            self.cpu_die_bar.update_value(
                avg_temp, color=temp_color(self.theme, avg_temp),
                status_text=die_text, unit="°C"
            )
            self._ensure_cpu_bars(len(cpu_cores))
            for i, (core_id, ct) in enumerate(cpu_cores):
                if i < len(self.cpu_bars):
                    self.cpu_bars[i].lbl_name.config(text=f"CPU {core_id}")
                    self.cpu_bars[i].pack(fill="x")
                    self.cpu_bars[i].update_value(
                        ct, color=temp_color(self.theme, ct),
                        status_text=temp_status_label(ct),
                        unit="°C"
                    )
        elif cpu_die is not None:
            # Intel Mac 单 die 温度模式
            self.cpu_die_bar.lbl_name.config(text="CPU 温度")
            self.cpu_die_bar.update_value(
                cpu_die, color=temp_color(self.theme, cpu_die),
                status_text=temp_status_label(cpu_die),
                unit="°C"
            )
            # 隐藏任何已存在的逐核条
            for bar in self.cpu_bars:
                bar.pack_forget()
        else:
            self.cpu_die_bar.update_value(
                None, color=None, status_text="无数据", unit="°C"
            )

        # GPU 温度（Intel Mac 通常没有）
        gpu = pm.get('gpu')
        if gpu is not None:
            self.gpu_bar.update_value(
                gpu, color=temp_color(self.theme, gpu),
                status_text=temp_status_label(gpu), unit="°C"
            )
        else:
            self.gpu_bar.update_value(
                None, color=None, status_text="本机无独立 GPU", unit="°C"
            )

        # 电池温度（Intel Mac 通常没有）
        bt = pm.get('battery_temp')
        if bt is not None:
            self.battery_bar.update_value(
                bt, color=temp_color(self.theme, bt),
                status_text=temp_status_label(bt), unit="°C"
            )
        else:
            self.battery_bar.update_value(
                None, color=None, status_text="本机不报告", unit="°C"
            )

        # 风扇
        fans = pm.get('fans') or []
        # 调整风扇条数量（Intel Mac 可能只有 1 个）
        while len(self.fan_bars) < len(fans):
            bar = TempBar(self.fan_bars_frame, self.theme, "Fan", max_value=7000)
            bar.lbl_value.config(width=12)
            bar.pack(fill="x")
            self.fan_bars.append(bar)
            self._temp_bars.append(bar)
        # 多余的隐藏
        for i, bar in enumerate(self.fan_bars):
            if i < len(fans):
                fan_id, rpm = fans[i]
                bar.lbl_name.config(text=f"Fan {fan_id}")
                # 风扇按 RPM 上色: < 2000 绿, 2000-4000 黄, > 4000 橙
                if rpm < 2000:
                    rpm_color = t.t['temp_ok']
                elif rpm < 4000:
                    rpm_color = t.t['temp_warn']
                else:
                    rpm_color = t.t['temp_hot']
                bar.update_value(
                    rpm, color=rpm_color,
                    status_text="正常" if rpm > 0 else "停转",
                    unit=" RPM", fmt="{:.0f}"
                )
            else:
                bar.pack_forget()

        # 状态文字
        self._update_status(f"采样完成  ({ts})")

        # 系统占用
        self._update_sys(sys_data)

    def _update_sys(self, sys_data):
        t = self.theme
        cpu = sys_data.get('cpu_percent')
        if cpu is not None:
            if cpu < 60:
                color = t.t['temp_ok']
            elif cpu < 85:
                color = t.t['temp_warn']
            else:
                color = t.t['temp_hot']
            self.cpu_use_bar.update_value(cpu, color=color, status_text="", unit="%", fmt="{:.0f}")

        mem_pct = sys_data.get('mem_percent')
        mem_used = sys_data.get('mem_used_gb')
        mem_total = sys_data.get('mem_total_gb')
        if mem_pct is not None:
            if mem_pct < 70:
                color = t.t['temp_ok']
            elif mem_pct < 90:
                color = t.t['temp_warn']
            else:
                color = t.t['temp_hot']
            extra = ""
            if mem_used is not None and mem_total is not None:
                extra = f"  ({mem_used:.1f}/{mem_total:.1f} GB)"
            self.mem_bar.update_value(
                mem_pct, color=color, status_text=extra.strip(),
                unit="%", fmt="{:.0f}"
            )

        bat = sys_data.get('battery_percent')
        plugged = sys_data.get('battery_plugged')
        if bat is not None:
            if bat < 20:
                color = t.t['temp_crit']
            elif bat < 40:
                color = t.t['temp_warn']
            else:
                color = t.t['temp_ok']
            status = "已接电源" if plugged else "使用电池"
            self.bat_bar.update_value(
                bat, color=color, status_text=status,
                unit="%", fmt="{:.0f}"
            )

    def _update_sys_only(self, sys_data, status_text):
        self._update_sys(sys_data)
        self._update_status(status_text)

    def _update_status(self, msg):
        self.lbl_status.config(text=msg)


# ============== 入口 ==============

def main():
    root = tk.Tk()
    # macOS 上让窗口更原生
    try:
        root.tk.call('tk', 'scaling', 2.0)
    except Exception:
        pass

    app = TempMonApp(root)

    # 窗口关闭时清理
    def on_close():
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", on_close)
    root.mainloop()


if __name__ == '__main__':
    main()