# dotomata

[English](https://github.com/zeikar/dotomata/blob/main/README.md) | **简体中文**

**面向 2D 游戏的 AI 像素角色生成工具。** 输入角色描述或概念图，得到带动画的精灵表（sprite sheet）。dotomata（*dot + automata*）会检查每一帧，并导出透明 PNG，以及记录帧坐标和每帧时长的 motion JSON。

**[在线演示](https://zeikar.dev/dotomata/)** · [示例文件](https://github.com/zeikar/dotomata/tree/main/examples) · [晒晒你的角色](https://github.com/zeikar/dotomata/discussions/3) · [功能建议](https://github.com/zeikar/dotomata/discussions/4)

![用 dotomata 制作的像素角色：持盾的 Penny、持弓的 Lumi 和史莱姆 Dewdrop](https://raw.githubusercontent.com/zeikar/dotomata/main/docs/images/demo.gif)

![从概念图到像素角色：每组左边是卡面插画，右边是据此绘制的像素角色](https://raw.githubusercontent.com/zeikar/dotomata/main/docs/images/art-to-sprite.png)

> 本页是精简版，完整且最新的说明请看[英文 README](https://github.com/zeikar/dotomata/blob/main/README.md) 和[英文文档](https://github.com/zeikar/dotomata/tree/main/docs)。

## 有什么不同

- **动画帧不由图像模型生成。** 图像模型只画一个站立姿势。之后，角色会被拆成头、躯干、手脚、武器等部件，由动作模板按整像素移动；走路时的腿等需要变形的部分，则在同一套像素网格上另行绘制。所有帧共用同一套网格和调色板，不会出现每帧重新生成造成的走样。
- **每次构建都会检查。** 角色高度、站立帧的脚底位置、颜色数量、帧数，以及有无半透明像素、是否碰到单元格边缘，全部通过才会输出精灵表。
- **可以复现。** 生成的原图和修改记录都保存在项目里，`dotomata verify` 会重新构建并与现有文件逐一比对，适合用 Git 管理。
- **由你决定。** 基础姿势由你挑选，最终动画由你确认。

可用动作：待机、攻击、受击、倒下，以及可选的眨眼。人形角色还可以添加走路、跑步、坐姿和欢呼，持盾角色还可以添加防御。目前只有侧视角动作，角色默认朝右。

## 准备

- [uv](https://docs.astral.sh/uv/)：首次运行时会自动安装 Python 3.12 和所需依赖。
- Codex 的图像生成功能：仅在生成新图时需要。在 Claude Code 或命令行中使用时，还要安装并登录 [Codex CLI](https://github.com/openai/codex)，图像由它生成。

## 安装

**Codex 插件**（需要较新版本的 Codex CLI；在终端运行以下命令，然后在游戏项目中新建一个 Codex 会话）

```sh
codex plugin marketplace add zeikar/dotomata
codex plugin add dotomata@dotomata
```

**Claude Code 插件**（在 Claude Code 中运行）

```
/plugin marketplace add zeikar/dotomata
/plugin install dotomata@dotomata
```

也可以不装插件，直接使用命令行：`uvx dotomata --help`。步骤见 [Your first unit](https://github.com/zeikar/dotomata/blob/main/docs/sprites.md#your-first-unit)（英文）。

## 做第一个角色

在 Codex 中输入：

```text
$dotomata:sprite 做一只提着灯笼的史莱姆，生成带动画的精灵表。
$dotomata:sprite 做一个拿盾牌的邮差，要有走路和跑步动画。
```

在 Claude Code 中，把开头的 `$dotomata:sprite` 换成 `/dotomata:sprite`。

首次使用时，插件会询问是否初始化项目。之后它会生成候选图供你挑选，完成动画后再请你确认最终的 GIF。

以 ID 为 `knight` 的角色为例，结果默认保存在 `build/sprites/knight/`，游戏里主要用到这两个文件：

| 文件 | 内容 |
|---|---|
| `knight_sheet.png` | 透明背景的精灵表，每行一个动作，每格一帧 |
| `knight_motion.json` | 单元格大小、脚底锚点、帧坐标、每帧时长和播放方式 |

## 在游戏引擎中使用

- **Unity 6**：在 Package Manager 中用 Git URL 安装 `https://github.com/zeikar/dotomata.git?path=/unity`，用法见 [Unity 说明](https://github.com/zeikar/dotomata/tree/main/unity)（英文）。
- **网页**：使用 [JavaScript 播放器](https://github.com/zeikar/dotomata/tree/main/examples/web)（英文）。也可以把 PNG 和 JSON 一起拖进[在线演示](https://zeikar.dev/dotomata/)预览，文件只在浏览器本地读取，不会上传。
- **Godot 4**：目前还没有专用插件，需要手动切帧。
  1. 在 `AnimatedSprite2D` 的 SpriteFrames 面板中，为每个动作新建一个动画。
  2. 点击“从精灵表中添加帧”并选择 PNG，把“大小”设为 motion JSON 里 `cell` 的宽和高。每行是一个动作，只选有画面的格子，不要选行尾的空格子（帧数以该动作的 `frames` 为准）。
  3. 动画速度（FPS）填 `1000 / frame_ms`，例如 110 毫秒填 9.09。新建的动画默认循环，`playback` 不是 `loop` 的动作要关闭循环；`once` 的动作播完后，还需要用代码切回 `idle`。
  4. 在节点的 Texture → Filter 中选择 Nearest，避免画面模糊。

## 反馈

欢迎用中文留言：[晒晒你的角色](https://github.com/zeikar/dotomata/discussions/3)、[提功能建议](https://github.com/zeikar/dotomata/discussions/4)，或[报告问题](https://github.com/zeikar/dotomata/issues)。

## 许可

代码、文档以及 Dewdrop、Penny、Lumi 三个示例角色（包括上面的演示 GIF）采用 [MIT 许可](https://github.com/zeikar/dotomata/blob/main/LICENSE)。`docs/images/` 中的其他图片展示的是作者正在开发的游戏中的角色，不在 MIT 许可范围内。
