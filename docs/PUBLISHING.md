# 上传 GitHub 与分享

建议仓库名称：**`luoxiaohei-deskpet`**  
展示名称：**罗小黑桌宠 · luoXiaohei deskpet**  
仓库描述：**一只会自己生活、爬窗、钻纸箱和叼礼物的 Windows 罗小黑桌宠。静音陪伴，纯本地运行。**

可选 Topics：`desktop-pet`、`windows`、`python`、`tkinter`、`luo-xiaohei`、`virtual-pet`。

## 使用网页上传

1. 在自己的 GitHub 账号下创建空仓库 `luoxiaohei-deskpet`。
2. 在新仓库里选择 **Add file → Upload files**。
3. 上传这个项目文件夹**里面的内容**，让 `README.md`、`main.py`、`friday/`、`assets/` 位于仓库根目录。
4. 确认 `.gitignore`、`.gitattributes`、`.github/` 也已上传；部分文件选择窗口会隐藏以点开头的文件。
5. 写上提交说明，例如 `Initial release of Xiaohei Wander`，完成提交。

README 中的图片和 GIF 都用相对路径引用，与 `assets/xiaohei/` 一起上传后即可在仓库首页显示。不要只上传一个 ZIP 来代替源码目录；ZIP 可作为可选的 Release 附件。

GitHub 网页上传的单文件上限是 25 MiB，一次最多 100 个文件；当前项目的素材均低于单文件上限。文件较多时可分批上传或使用 GitHub Desktop。参见 [GitHub 官方上传说明](https://docs.github.com/en/repositories/working-with-files/managing-files/adding-a-file-to-a-repository)。

## 使用 GitHub Desktop

在 GitHub Desktop 中添加本地文件夹并创建仓库，确认待提交列表只有源码、素材、脚本和文档，再发布到自己的账号。发布前可以检查仓库名称、描述和公开 / 私有设置。

## 使用 Git 命令

在项目根目录打开 PowerShell，先自行在 GitHub 创建空仓库，再执行：

```powershell
git init -b main
git add .
git commit -m "Initial release of Xiaohei Wander"
git remote add origin https://github.com/YOUR_NAME/luoxiaohei-deskpet.git
git push -u origin main
```

将 `YOUR_NAME` 替换为自己的 GitHub 用户名；如果已经设置过远程仓库，按实际情况使用原有远程地址。此文档中的命令不会由项目启动器自动执行。

## 文件与许可范围

发布目录已包含源码、运行素材、预览图、GIF、安装与启动脚本、基础依赖清单、可选语音依赖、开发工具、单元检查和 Windows CI。

个人存档、麦克风偏好、运行状态、日志、虚拟环境、语音模型、密钥与旧版聊天功能未放入源码发布目录。运行后产生的个人数据由 `.gitignore` 忽略。

源码使用 MIT License，角色图像与相关 IP 的范围单独说明在 [NOTICE.md](../NOTICE.md)，不随代码许可授予额外商业授权。不要把生成的 GIF 或图集另行标注为 MIT / CC0。

## 分享给其他人

普通使用者可下载 Windows x64 免安装 ZIP，完整解压后双击 `罗小黑桌宠.exe`，无需安装 Python。开发者仍可下载源码、运行安装器再修改和构建。两种方式都不会自动创建开机启动项。

免安装 ZIP 放在 GitHub **Releases** 附件中：进入仓库右侧 Releases，选择 Draft a new release，填写标签 `v0.1.0` 和标题，再把 `luoxiaohei-deskpet-v0.1.0-Windows-x64.zip` 拖到附件区并发布。不要把 `_internal/` 下的大量运行库当成源码逐个上传。操作参考 [GitHub Releases 官方说明](https://docs.github.com/en/repositories/releasing-projects-on-github/managing-releases-in-a-repository)。

首次创建仓库时，可以选择 Public，关闭自动生成 README，`.gitignore` 与 License 都选择不自动添加，保留默认 SHA-1；源码目录中已经准备好这些文件。这里的 No license 只是关闭网页自动生成，本项目自带的 `LICENSE` 仍应上传。

Windows CI 只运行单元检查，不会进行需要真实桌面、鼠标和麦克风的交互验收。界面测试可在本机按 [验证说明](VALIDATION.md) 执行。
