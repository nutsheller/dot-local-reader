# Dot 本地朗读

一个非官方的 Windows / Edge 扩展。在指定的 ChatGPT Dot 网页出现新回复时，把文字交给 Windows 上的本机程序，再用 WSL 里的 Qwen3-TTS 合成并播放。不要求把回复另发给语音服务。

这是开发预览，不是官方插件。原型在 Windows + Edge 上跑通过。当前整理版做了消息通道测试，尚未在干净系统上跑通全套 Edge → 模型 → 播放流程。页面结构变动、浏览器重启或本机程序未及时确认入队，都可能导致漏读。不支持桌面客户端、手机扩展或普通 ChatGPT 对话。

## 安装

1. 准备 Windows Python 及其 py 启动器、Edge、WSL2 和可在 WSL 中使用的 NVIDIA GPU。原型使用 RTX 4060 Laptop；程序启动时会检查第一块卡是否至少有 3200 MiB 空闲显存。
2. 在 WSL 的虚拟环境中安装与 GPU 匹配的 CUDA 版 PyTorch，再运行 pip install -r host/requirements-wsl.txt（从项目目录运行）。单独下载 [Qwen3-TTS 0.6B Base](https://huggingface.co/Qwen/Qwen3-TTS-12Hz-0.6B-Base) 的完整模型到 WSL，确认对应 Python 能导入 faster_qwen3_tts。准备一段自己有权使用的 Windows WAV。这个项目不包含模型、音色样本或头像。
3. 在 Edge 的扩展管理页（edge://extensions）开启开发人员模式，加载解压缩的 extension 文件夹，复制该扩展的 ID。
4. 在项目根目录用 PowerShell 运行下面的命令。换成自己的 ID、WSL 发行版名、WSL Python 路径、模型路径和 Windows WAV 路径。先把仓库放在 WSL 可读写的 Windows 驱动器上，不要注册后再挪目录。

~~~powershell
.\install-edge.ps1 -ExtensionId "<扩展ID>" -WslDistro "Ubuntu" -WslPython "/home/me/.venvs/dot-reader/bin/python" -ModelPath "/home/me/models/Qwen3-TTS-12Hz-0.6B-Base" -ReferenceWav "C:\Audio\my-voice.wav"
~~~

5. 打开要朗读的 Dot 网页（chatgpt.com/dots/...），点扩展图标并允许访问该站点，再发一条新消息测试。ON 表示本机模型就绪；ERR 时悬停可查看简短错误。再次点击可关闭。

## 隐私

扩展会向 Edge 请求 chatgpt.com 的访问权限，但代码按所选的 Dot 对话路径过滤。跳过启用时已经显示的历史消息。启用状态会记录该页面地址。回复以本地临时文件传给 WSL，音频也暂存本地；正常退出时清理，强制退出可能留下 host/run-*。请勿为不适合公放的对话开启朗读。

卸载时先关闭并移除扩展，再移除当前用户注册表键 HKCU:\Software\Microsoft\Edge\NativeMessagingHosts\local.dotreader.preview。原有其他朗读扩展使用的注册项不受影响。

依赖：[faster-qwen3-tts](https://github.com/andimarafioti/faster-qwen3-tts)；模型、参考音频和依赖遵守各自的授权。
