# DevTerm Toolkit

面向 ClockworkPi DevTerm A06 的个人工具箱。已知设备可通过 CUPS 队列 devterm_printer 打印纯文字；部分打印功能已在真机验证，具体限制见下文。

## 快速安装（推荐）

```sh
git clone https://github.com/wjianbo/devterm-toolkit.git
cd devterm-toolkit
sh setup.sh
```

已克隆则运行 `git pull` 后执行 `sh setup.sh`。每项操作单独确认，默认 N；Vim 配置追加前备份，TTY 通过系统交互配置。不要使用 sudo 运行整个脚本。打印前确认电量充足。已有 Leader+p 映射时请跳过 Vim 配置。脚本尚未在真机测试。

## 1. 下载及检查环境

```sh
git clone https://github.com/wjianbo/devterm-toolkit.git
cd devterm-toolkit
lpstat -p
lpoptions -p devterm_printer -l
ls /usr/local/bin | grep -i print
```

如果仓库仍为私有状态，需要 GitHub 身份验证。

## 2. TTY 字体

Ctrl+Alt+F1–F6 进入控制台。运行 `sudo dpkg-reconfigure console-setup`，选择 UTF-8、TerminusBold、10x20 或 12x24，再运行 `sudo setupcon`。也可备份 /etc/default/console-setup 后手动合并 config/console-setup.example 的两项。原生 TTY 不完整支持中日文；桌面终端不受此设置影响。

## 3. 打印测试

```sh
sh scripts/test-size.sh
echo 'Hello DevTerm' | sh scripts/print-text.sh
echo 'Hello DevTerm' | CPI=8 LPI=4 sh scripts/print-text.sh
echo '翻译喜欢的文字。日本語。' | sh scripts/print-text.sh
```

第一条使用驱动 FIFO 的八进制控制码测试五档字号；仅在接口存在且驱动运行时执行，否则可能阻塞。低电量时先充电。CPI/LPI 是否有效取决于过滤器。脚本也接受文件路径，PRINTER 环境变量可覆盖队列名。

## 4. Vim

在 ~/.vimrc 添加：

```vim
source ~/devterm-toolkit/vim/print.vim
```

如果克隆到其他目录，修改路径。重启 Vim 或重新 source 配置。Visual 模式选中文字，使用以下快捷键（默认 Leader 为反斜杠）：

- Leader+p：普通打印
- Leader+r：Special Elite 24px
- Leader+rs：Special Elite 20px
- Leader+rl：Special Elite 32px
- Leader+m：Markdown 排版打印

短映射 Leader+r 与长映射共享前缀，Vim 会等待 timeoutlen 后执行短映射。请检查已有快捷键冲突。复古打印使用 Pillow，主要适用于拉丁文字。快捷键尚未在真机测试。已通过 setup.sh 配置的用户只需 git pull 并重启 Vim。

## 5. Typewriter 打印主题

```sh
sudo apt install curl fontconfig fonts-noto-cjk weasyprint poppler-utils python3
sh scripts/install-font.sh
fc-match 'Special Elite'
weasyprint templates/todo.html todo.pdf
sh scripts/print-rendered.sh todo.pdf
```

或直接运行 `sh scripts/print-todo.sh`。编辑 templates/todo.html 修改任务和日期。Special Elite 仅覆盖拉丁字符，中日文回退至思源宋体。字体下载地址若失效，请从 https://fonts.google.com/specimen/Special+Elite 下载并放入 ~/.local/share/fonts，执行 fc-cache -f。

PDF 页面宽度 58mm、长度 100mm 是试验值；根据 lpoptions 输出调整纸型及模板 @page，长列表可能分页。先验证 PDF 打印和缩放，再自动化。纯文本 CUPS 打印不自动采用该字体。

### PNG 位图打印（实验）

普通文字打印已确认可用，但 PDF 提交后设备无反应。默认改为 PDF 转 PNG 再通过 CUPS 提交，不指定纸型。用户已在 DevTerm A06 上确认 Todo 和复古短句 PNG 可正常打印。

```sh
sudo apt install poppler-utils python3
sh scripts/print-todo.sh
echo 'One day at a time.' | sh scripts/print-retro.sh
sh scripts/print-retro.sh notes.txt
PRINT_FORMAT=pdf sh scripts/print-todo.sh
```

默认宽度 384 像素，可用 PRINT_WIDTH 环境变量调整。多页 PDF 逐页提交 PNG。复古文字脚本支持标准输入或一个 UTF-8 文件，长文本按 100mm 页面分页。若 PNG 仍无反应，检查 lpstat -t 和 /var/log/cups/error_log；CUPS 接收任务不代表设备已打印。

## 6. 后续

动态 Markdown/JSON 转换、Life Note 同步、TUI 尚未实现。热敏纸会褪色，原始数据应数字保存。

## 7. 直接字体与 Pillow 打印实验

```sh
sudo apt install python3-pil
sh scripts/test-font.sh
echo 'One day at a time.' | python3 scripts/print-pillow.py
FONT_SIZE=32 python3 scripts/print-pillow.py note.txt
OUTPUT_PNG=/tmp/retro.png python3 scripts/print-pillow.py note.txt
```

第一项提交三张文字测试，CUPS 可能忽略 font 参数。Pillow 直接加载 Special Elite TTF 并生成黑白 PNG，不经过 HTML/PDF。默认宽度 384px、字号 24px，可通过 PRINT_WIDTH、FONT_SIZE、RETRO_FONT 调整。OUTPUT_PNG 只保存图片，不打印。中文日文建议使用原 print-retro.sh 的字体回退方案。用户已确认 Pillow PNG 在加入 orientation-requested=3 后方向及字形正常；若无反应请检查 lpstat -t 和 CUPS 日志。

### Pillow 行距

默认额外行间距为 14px（原为 6px）。可使用 LINE_SPACING 调整：

```sh
LINE_SPACING=20 python3 scripts/print-pillow.py note.txt
```

Vim 快捷键也继承 LINE_SPACING；可在 ~/.vimrc 中设置 `let $LINE_SPACING = '20'`。实际纸面行距仍受 CUPS 缩放影响。

## 8. Markdown 打印

```sh
sudo apt install python3-markdown
sh scripts/print-markdown.sh note.md
printf '# Today\n\n- [ ] Read\n- [x] Tennis\n' | sh scripts/print-markdown.sh
```

Vim Visual 模式使用 Leader+m。支持标题（含下划线式标题）、强调、列表、任务框、引用、分割线、代码和基本表格。图片不打印，原始 HTML 不执行。使用 Special Elite 与 CJK 回退，粗体和斜体由渲染器模拟；默认按 58×100mm 分页后转 PNG。Markdown 行距独立于 Pillow LINE_SPACING。新增模式尚未真机验证。

## 月历打印

```sh
python3 scripts/print-calendar.py
python3 scripts/print-calendar.py 2026 12
python3 scripts/print-calendar.py 2027 1 --notes 0
python3 scripts/print-calendar.py 2026 12 --output /tmp/calendar.png
```

默认当月、周日开始、无备注区、Special Elite 复古字体。使用 `--theme terminal` 切换 Cascadia Code（未安装则回退系统等宽字体），`--notes 2` 添加备注。CALENDAR_FONT 可指定字体文件，PRINT_WIDTH 默认 384，PRINTER 可指定队列。使用 Pillow 和已验证的纵向 CUPS 参数；48mm 官方纸型已在真机打印出完整日期；新版复古排版尚未真机验证。不包含节假日。

### Habit Tracker

`python3 scripts/print-calendar.py --habit "Read 10 pages"` 打印当月习惯追踪卡；也可指定年月。每天完成后手写圈出日期。省略 `--habit` 保持普通月历。习惯名称自动缩小以适应纸宽，建议使用简短英文；新增模式尚未真机验证。

## Blog 模式（Jant）

把 DevTerm 当作可以发表博客的打字机。Blog 是独立模式，不改变原有
Typewriter 和 BuJo 的使用方式。

在 Jant 后台 Settings → API Tokens 创建专用 Token，然后执行：

```sh
python3 scripts/typewriter.py --blog-setup
python3 scripts/typewriter.py --blog --ime pinyin --sound soft
# 边写边打印（可选）
python3 scripts/typewriter.py --blog --print --ime pinyin
# 恢复退出时显示的 Markdown 文件
python3 scripts/typewriter.py --blog --save ~/typewriter/blog/NAME.md
```

初始化时输入博客 HTTPS 地址和 Token，Token 不回显，保存在
`~/.config/devterm-typewriter/jant.json`（或 XDG_CONFIG_HOME 下），
文件权限为 0600。不要分享或提交该文件。

每次回车立即保存正文，断网也能写；尚未回车的内容不会保存。Markdown
段落之间空一行。草稿默认存于 `~/typewriter/blog/`，备份或移动时请
同时保留对应的 `.md.json` 元数据。

- `/title 标题`：设置标题，单独输入 `/title` 清空标题。
- F3 / `/collection`：选择一个栏目或不分类。
- F4 / `/publish`：保存为远程草稿，或正式发表（需输入 PUBLISH 确认）。
- `/help`：帮助；Ctrl+D：退出但不发表。
- F3/F4 在 GNU Readline 空白输入行插入对应命令，按回车执行。
  使用中文输入法时，请先结束组字，并切换到 EN 再输入菜单选项。
- 如需输入字面上的 /publish，请写成 `//publish`。

上传后重新打开同一草稿会使用原文章 ID，而不是创建新文章。正式发表成功
后会结束本次写作，显示链接；暂不支持已发布文章的编辑或下载历史文章。
若创建超时，程序尝试通过唯一 slug 找回原文章；找不到时不会自动再次
创建。只有在后台确认文章没有创建后，才可使用 `/retry` 并输入 RETRY
重新尝试（只创建远程草稿）。发布结果不确定时，再执行 /publish 检查
原文章，不要新建文件重发。请避免同时在浏览器和 DevTerm 编辑同一草稿。

API 文档：https://jant.me/docs/api
