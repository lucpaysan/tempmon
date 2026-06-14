"""
TempMon 的 py2app 打包配置。

使用方法：
  1. 安装 py2app:   pip3 install py2app
  2. 打包:          python3 setup.py py2app
  3. 输出位置:       build/dist/TempMon.app
  4. 首次运行:       右键 TempMon.app → 打开（Gatekeeper 确认）
"""

from setuptools import setup

APP = ['tempmon.py']
DATA_FILES = []

OPTIONS = {
    'argv_emulation': False,
    'packages': ['psutil'],
    'includes': [],
    'excludes': [
        'matplotlib', 'numpy', 'scipy', 'pandas',
        'PyQt5', 'PyQt6', 'wx', 'gtk',
        'IPython', 'jupyter', 'notebook',
        'pytest', 'unittest', 'test',
    ],
    'plist': {
        'CFBundleName': 'TempMon',
        'CFBundleDisplayName': 'TempMon',
        'CFBundleIdentifier': 'local.tools.tempmon',
        'CFBundleShortVersionString': '1.0.0',
        'CFBundleVersion': '1.0.0',
        'LSMinimumSystemVersion': '12.0',
        'LSUIElement': False,           # 显示 Dock 图标
        'NSHighResolutionCapable': True,
        'NSAppleEventsUsageDescription':
            'TempMon 需要管理员权限以读取硬件温度传感器。',
        'NSHumanReadableCopyright': '本地工具，MIT 风格自由使用',
        # 帮助按钮显示的中文
        'CFBundleLocalizations': ['zh_CN', 'en'],
    },
}

setup(
    app=APP,
    name='TempMon',
    data_files=DATA_FILES,
    options={'py2app': OPTIONS},
    setup_requires=['py2app'],
)