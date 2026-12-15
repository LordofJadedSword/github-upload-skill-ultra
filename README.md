# github-upload skill ultra

面向 Codex 的 GitHub 发布助手。它可以只读查询远端分支、Tag 和 Release，也可以在发布前审查本地文件、暂存树和待推历史，再按授权推送指定提交和发布版本。

## 安装

在支持插件的 Codex CLI 中，从仓库根目录运行以下命令。

```sh
codex plugin marketplace add .
codex plugin add github-upload-skill-ultra@local-upload-tools
```

如只使用独立 Skill，将 [技能目录](plugins/github-upload-skill-ultra/skills/github-upload-skill-ultra) 整个复制到个人 Codex 的 skills 目录下，保留目录名。独立 Skill 使用当前会话已有的工具。

## 使用

在 Codex 中输入以下请求，将 OWNER/REPO 换成目标仓库。

> 使用 $github-upload-skill-ultra 查询 OWNER/REPO 的分支、Tag 和 Release，核对最新版本是否指向 main。

查询优先使用已授权的 GitHub 连接器。Tag 列表依次尝试 GitHub 的 matching-refs 和 refs 接口。连接器不可用时可用 Git 和 GitHub CLI 补查，权限不足的结果标为未知。

> 使用 $github-upload-skill-ultra 审查当前项目，列出拟推送的改动和需处理的风险，先停在本地审查。

本地流程使用 Git 和 Python 3.9+，创建 Release 需要已登录的 GitHub CLI。可在仓库根目录单独运行审查脚本。

```sh
python plugins/github-upload-skill-ultra/skills/github-upload-skill-ultra/scripts/audit.py .
```

退出码 0 表示规则无命中，1 表示需要人工复核，2 表示扫描未完成。工作目录扫描包含隐藏和忽略文件。公开前请复核二进制文件和历史提交，避免分享含私人文件名的原始报告。

GitHub 图标来自 [Primer Octicons](https://github.com/primer/octicons/blob/main/icons/mark-github-24.svg)，见[图标许可](plugins/github-upload-skill-ultra/skills/github-upload-skill-ultra/assets/OCTICONS-LICENSE.txt)。
