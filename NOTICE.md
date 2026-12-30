# 源码、角色和素材说明

## 源码许可

本项目的 Python 源码、启动脚本、安装脚本及文字文档采用根目录的 MIT License。第三方依赖仍适用其各自的许可证；Git 源码目录不包含 Python 解释器或第三方包，Windows 免安装发行包会包含这些运行组件。

免安装包中的 Python、Tcl/Tk、PyInstaller 运行组件及依赖许可保留在 `_internal/licenses/` 和对应 `.dist-info` 目录。包括 pystray 在内的第三方库不因本项目源码的 MIT License 而改用 MIT；可从源码和 `build.ps1` 重新构建发行包。

## 罗小黑角色与图片

「罗小黑 / Luo Xiaohei」与《罗小黑战记 / The Legend of Hei》角色及相关名称的权利归原权利人所有。本项目为非官方同人桌宠，与原作权利人不存在官方隶属、合作或授权关系。

`assets/xiaohei/` 内的角色图集由项目制作过程中使用图像生成工具生成；图标、动画缓存与预览由这些图集衍生。纸箱、垫子、毯子、降落伞、礼物和小昆虫由程序绘制。原始素材的生成方式与最终提示词保留在该目录的 `README.md` 中。

代码的 MIT License **不覆盖角色 IP，也不为 `assets/xiaohei/` 中的角色图像及其衍生缓存、GIF、图标授予额外的商业或角色使用许可**。本仓库没有将这些角色素材声明为 MIT 或 CC0。使用和再分发素材时，请自行确认对应权利范围；需要不同授权的衍生项目可以替换角色图集，并重新生成缓存、图标和预览。

## 可选语音模型

Git 源码目录不包含语音模型权重。`setup_voice.py` 在用户主动运行时，从 [Vosk 官方模型列表](https://alphacephei.com/vosk/models) 下载 `vosk-model-small-cn-0.22`。官方页面将该模型列为约 42 MB 下载量、Apache 2.0 许可。

Windows 免安装发行包包含该模型，解压后约 65 MB，位于 `_internal/models/vosk-model-small-cn-0.22/`，并保留原模型说明。Apache 2.0 许可文本位于 `_internal/licenses/components/Apache-2.0.txt`。源码安装时的模型下载到本地 `data/`，不纳入源码提交。

## 实现参考

功能设计参考了以下桌宠项目的公开介绍，没有复制这些项目的角色动画素材：

- [VPet](https://github.com/LorisYounger/VPet)：生活、互动和养成。
- [Shimeji](https://kilkakon.com/shimeji/affordances.php)：桌面动作与环境互动。
- [eSheep](https://adrianotiger.github.io/desktopPet/)：桌面和窗口边缘行为。
- [LuoXiaohei-Desktop-Pet-1.23](https://github.com/liuzhe1234/LuoXiaohei-Desktop-Pet-1.23)：部位互动、挠痒打滚、黑咻陪玩、饭后休息及鼠标小动作的行为参考。参考仓库的 [NOTICE](https://github.com/liuzhe1234/LuoXiaohei-Desktop-Pet-1.23/blob/main/src/xiaohei-mac/NOTICE.md) 对不同来源素材分别说明，不能视为整库角色素材统一获得 MIT 授权。本项目没有导入其中的动画图集或安装、更新代码；新增图集继续以本项目已批准形象为参考生成，互动逻辑独立实现。

第三方项目的代码、素材和商标分别适用其原有权利声明，本项目的许可不替代这些声明。
