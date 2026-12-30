# 构建 Windows 免安装包

需要 Windows x64、Python 3.12 x64。先在项目目录创建独立环境并安装构建依赖：

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\build.ps1
```

第一次构建时，脚本会在需要时运行 `setup_voice.py` 下载官方中文语音模型。可以通过 `-ModelPath` 指向自己已有的 `vosk-model-small-cn-0.22` 目录，避免重复下载：

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\build.ps1 -ModelPath "C:\path\to\vosk-model-small-cn-0.22"
```

示例路径需要替换。可用 `-Python` 指定另一个已安装构建依赖的解释器，用 `-OutputDirectory` 选择输出目录。脚本要求输出子目录不存在，避免覆盖已经构建的发行包。

输出默认在 `dist/luoxiaohei-deskpet/`。将整个目录压缩为 `luoxiaohei-deskpet-v0.1.0-Windows-x64.zip` 后，可作为 GitHub Releases 附件分享。

## 构建方式

- PyInstaller 6.22.3，目录形式的发行包，包含主程序和一个控制台类型的语音工作程序。
- 主程序为无控制台窗口；工作程序由主程序以隐藏方式启动，使用管道传输识别状态，不依赖外部 Python。
- 两个程序共享 `_internal/` 内的运行库、资源与模型。
- 角色只包含运行所需的图集、缓存、图标和指纹；README 里的大型 GIF 无需放进运行包。
- 存档写在 EXE 旁边的 `data/`，资源从 `_internal/` 读取，两者分开。
- 发行包保留 Python、Tcl/Tk、PyInstaller 以及 Python 依赖的许可文本或发行元数据。

## 发布前检查

运行现有单元检查，再将发行 ZIP 解压到另一个含空格或中文的目录启动，检查托盘、设置、动画以及存档位置。语音工作程序支持仅加载模型、不打开麦克风的检查：

```powershell
.\dist\luoxiaohei-deskpet\luoXiaohei-voice.exe --check-model
```

成功时输出 `voice_model_ready`。这能验证 DLL 和模型加载，不代表已测试所有声卡、麦克风与口音。

实际发布的 ZIP 不应带入 `data/pet.json`、麦克风设置或运行日志。`build/`、`dist/` 和虚拟环境均不属于源码提交内容；打包配置 `packaging/desktop-pet.spec` 已在 `.gitignore` 中单独放行。
