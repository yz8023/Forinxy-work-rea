---
name: shell-tui-gum
description: Charmbracelet 的 Gum 是一个用于构建华丽 shell 脚本的工具。它提供了可配置的终端 UI 组件（choose、confirm、input、filter、spin、table、format），可以直接从
  bash 中使用，以创建交互式、视觉精美的 CLI 体验。
metadata:
  category: 06-代码审计与工程质量
  sources:
  - Gum 交互式 Shell 脚本工具包
  merged: false
  assets: 2
---

# shell-tui-gum


<!-- 主来源 | 源: Gum 交互式 Shell 脚本工具包 -->

## Gum 交互式 Shell 脚本工具包

Gum by Charmbracelet is a tool for building glamorous shell scripts. It provides configurable terminal UI components (choose, confirm, input, filter, spin, table, format) that can be used directly from bash to create interactive, visually polished CLI experiences.

### Installation

Use the upstream install or setup path that matches your environment:
- brew install gum
- go install github.com/charmbracelet/gum@latest
- brew list | gum choose --no-limit | xargs brew uninstall

Basic usage or getting-started notes:
- The above example is running from a single shell script ([source](./examples/demo.sh)).
- Check out the [complete example](https://github.com/1991513ccie-png/skills) for combining these commands in a single script.
- Use a package manager:

- Source: https://github.com/1991513ccie-png/skills
- Extracted from upstream docs: https://raw.githubusercontent.com/charmbracelet/gum/HEAD/README.md
