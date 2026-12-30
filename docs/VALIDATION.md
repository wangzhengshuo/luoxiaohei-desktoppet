# 验证范围

本项目在 Windows 与 Python 3.12 环境中开发和验证。发布目录需要通过基础依赖安装、依赖一致性检查、单元检查、素材指纹和文档链接检查。

初次发布整理已在独立临时副本中重新创建 `.venv`、通过 Windows PowerShell 安装器安装基础依赖，并完成当时 90 项单元检查、桌宠界面检查和真实启动脚本检查。此次追鱼与固定猫窝修复后，单元套件增至 96 项，并重新通过相关界面检查。

| 组件 | 本次干净安装版本 |
| --- | --- |
| Python | 3.12.3 x64 |
| Pillow | 12.3.0 |
| NumPy | 2.6.0 |
| pystray | 0.19.5 |
| Windows Media / Foundation 投影包 | 3.2.1 |
| 可选 Vosk | 0.3.45 |
| 可选 sounddevice | 0.5.6 |

实际启动确认了新存档、本地语音默认关闭、键盘/媒体活动检测和托盘可用。基础动态场景实测约 61.7 FPS，95% 帧间隔约 16.8 ms。依赖清单对 Pillow 与 NumPy 设置了兼容范围，后续安装可能解析到范围内其他版本。

可选语音依赖也在该临时环境中完成安装、导入和 `pip check`。本次发布整理没有重新下载语音模型或打开麦克风做实录验收；模型仍由使用者按需下载。

## 免安装 EXE v0.1.0

Windows x64 免安装包使用 PyInstaller 6.22.3 构建，包含 Python 运行库、本地语音工作程序和中文模型。已将最终 ZIP 解压到另一个含中文和空格的目录，并从其他工作目录启动，在移除 `PYTHONHOME`、`PYTHONPATH`、`VIRTUAL_ENV` 且 `PATH` 不含 Python 的环境下完成以下检查：

- 主 EXE 正常启动，运行状态确认是冻结后的可执行文件。
- 托盘、键盘活动、媒体播放状态及扬声器音量指示可用，麦克风默认关闭。
- 实际拖动外观滑块至 50% 大小、65% 显示强度，数据保存到 EXE 旁的 `data/`，没有误写入 `_internal/`。
- 退出并重新打开 EXE 后，大小和透明度正确恢复。
- 独立语音 EXE 从中文解压目录成功加载自带模型，没有打开麦克风。

测试同时修复了 Vosk 的 Windows 路径兼容问题：语音工作进程使用自己的模型目录作为工作目录，以 ASCII 相对路径读取模型，父程序的存档和资源路径保持绝对路径。

这次验证在安装有 Python 的开发机上通过隔离运行环境完成，不是另一台完全没有 Python 的实体电脑验收；模型加载检查也不等于所有麦克风环境的实录识别测试。

## 单元检查

在项目根目录运行：

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -q
```

当前套件共 96 项，覆盖行为状态、自动生活、表情、窗口落点、输入避让、悬停解锁、降落伞、小故事轮换、礼物往返、细腻抚摸、窗角记忆、追鱼拾取与唯一固定猫窝等。

`test_animation.py` 会检查 `appearance-lock.json` 中四张原始图集的 SHA256，并检查动画关键帧的来源。它验证素材未被意外修改，不代表每台机器上的主观动画体验一致。

## Windows 界面检查

下列脚本会创建临时窗口。带真实输入的脚本会移动鼠标、点击自身测试程序窗口或向自身输入框发送测试内容，运行时会短暂占用鼠标；请在空闲时单独执行。

```powershell
.\.venv\Scripts\python.exe tests\pet_smoke.py
.\.venv\Scripts\python.exe tests\pet_interaction_smoke.py
.\.venv\Scripts\python.exe tests\habitat_smoke.py
.\.venv\Scripts\python.exe tests\autonomous_smoke.py
.\.venv\Scripts\python.exe tests\window_edges_smoke.py
.\.venv\Scripts\python.exe tests\hover_parachute_smoke.py
.\.venv\Scripts\python.exe tests\stories_smoke.py
```

检查脚本将结果写入本机 `data/*-check.json`，这些结果文件不随源码发布。

已在开发环境检查的界面行为包括：

- 真实右键菜单保持可用、无声摸头、拖动与释放、找回和穿透恢复。
- 松手后寻找可见窗口边缘，最后失去支撑时开伞并减速落地。
- 窗边趴下、跨窗跳跃、睡着时跟随窗口移动、醒来伸展。
- 小黑、礼物覆盖的位置仍能让下面的测试按钮和输入框收到真实输入。
- 纸箱、鱼骨、影子、收伞、蹭蹭、趴下、追尾巴和扑昆虫的实际渲染。
- 叼礼物的出发、取物、携带返回与放下；小窝与道具不抢键盘焦点。
- 大小、透明度滑块的真实拖动，1% 极小尺寸、道具缩放与透明度、自动保存和重启恢复。
- 小鱼显示时持有有效追逐目标，实际走过去拾取并进入吃鱼动作；开始打字时同时清理鱼和目标。
- 猫窝固定在右下角，移动小黑、跨窗口、缩放到 1% 再恢复、隐藏后重新显示，都只有一个原生猫窝窗口。

开发机曾测得基础动态场景约 60 FPS；静态场景会降低绘制频率，带道具场景和不同机器的实际帧率会变化。该数字不是性能保证。

## 未覆盖的范围

- macOS、Linux、Windows on ARM 和所有 Windows 版本组合。
- 各种多显示器、混合缩放和不同 DPI 的实机组合。
- 所有播放器、浏览器、自绘输入框和特殊窗口。
- 每种麦克风、声卡、口音和噪声环境的语音识别质量。

## 重新导出预览

```powershell
.\.venv\Scripts\python.exe tools\render_pet_preview.py
.\.venv\Scripts\python.exe tools\render_story_preview.py
.\.venv\Scripts\python.exe tools\render_parachute_preview.py
```

预览只从项目图集和动画引擎导出，不需要桌面截图。原始素材已包含在仓库中，普通运行无需重新导出。

如需重新构建过渡帧缓存，先安装 `requirements-dev.txt`，再执行 `tools/build_motion_tweens.py`。这是开发步骤，会更新 `motion-tweens.npz` 与素材指纹清单；不应使用它来掩盖未审核的原始图集变化。
