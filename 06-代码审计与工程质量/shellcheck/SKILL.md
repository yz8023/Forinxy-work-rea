---
name: shellcheck
description: 使用ShellCheck对bash和shell脚本进行静态分析，以检测语法错误、语义陷阱和可移植性问题。生成带有修复建议的机器可读诊断信息。
metadata:
  category: 06-代码审计与工程质量
  sources:
  - shell静态分析
  merged: false
  assets: 2
---

# shellcheck


<!-- 主来源 | 源: shell静态分析 -->

## ShellCheck Shell脚本静态分析器

Run static analysis on bash and shell scripts using ShellCheck to detect syntax errors, semantic pitfalls, and portability issues. Produces machine-readable diagnostics with fix suggestions.

### Installation

Use the upstream install or setup path that matches your environment:
- brew install shellcheck
- conda install -c conda-forge shellcheck
- docker run --rm -v "$PWD:/mnt" koalaman/shellcheck:stable myscript
- $ brew install cabal-install

Requirements and caveats from upstream:
- From Docker Hub:
- This section describes how to build ShellCheck from a source directory. ShellCheck is written in Haskell and requires 2GB of RAM to compile.

Basic usage or getting-started notes:
- Run shellcheck yourscript in your terminal for instant output, as seen above.
- For example, in a Makefile:
- To run ShellCheck via [pre-commit](https://pre-commit.com/), add the hook to your .pre-commit-config.yaml:

- Source: https://github.com/1991513ccie-png/skills
- Extracted from upstream docs: https://raw.githubusercontent.com/koalaman/shellcheck/HEAD/README.md
