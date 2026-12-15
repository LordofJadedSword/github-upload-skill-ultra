# 版本发布流程

修改版本号、更新 CHANGELOG 或创建标签前，先按 [发布前比对](compare-remote.md) 检查候选内容是否已发过。

1. **确定版本和目标**。检查项目的版本文件、CHANGELOG、版本标签和 GitHub Releases。优先使用用户指定的版本号，沿用已有版本和标签格式。需要建议时依据实际改动和项目兼容性约定给一个候选版本。确认版本对应的目标分支或提交，以及任务包含 Tag、Release 还是两者。可用 `git tag --list <tag>`、`git ls-remote --tags <remote> refs/tags/<tag> 'refs/tags/<tag>^{}'` 和 `gh release view <tag> --repo <owner>/<repo>` 核对现状。连接或鉴权失败时先解决连接或权限，再判断是否已有版本。
2. **确认版本后提交记录**。用户未指定版本号时，提出一个具体版本和简短理由，随其他待定发布设置一起请用户确认或改填。确认前可整理未发布条目。版本确定且无冲突后，将本次条目归入该版本，按项目约定填写日期及版本字段。每项补丁写清改动和目的，有迁移影响时注明。用同一版本段准备发布说明。按技能的暂存与历史审查流程核验并提交，确认准备打标签的提交包含版本记录和本次改动。
3. **使用准确的 Tag**。沿用项目的轻量、附注或签名标签约定。新标签显式指向已审查的提交，例如 `git tag <tag> <commit>`。已有标签指向同一提交时复用；指向其他提交时报告冲突，等用户决定。已发布标签的改动需要单独授权。
4. **推送并核验引用**。需要同时更新分支和 Tag，且远端支持原子推送时，可用 `git push --atomic --no-follow-tags <remote> <commit>:refs/heads/<branch> refs/tags/<tag>:refs/tags/<tag>`。如果目标分支已包含该提交或只授权推送 Tag，按实际范围选择引用。用 `git ls-remote` 核验被推送的分支及 Tag；附注或签名标签核验解引用后的提交。若结果不明确，先检查远端再决定是否重试。
5. **创建并验证 GitHub Release**。先确认远端已有正确的 Tag，用 `gh release create <tag> --repo <owner>/<repo> --verify-tag --title "<标题>" --notes-file <文件>` 创建正式 Release。按用户要求使用 `--draft` 或 `--prerelease`，仅上传已审核且在授权范围内的附件。已有 Release 时先核对内容，只按用户明确要求更新。创建后用 `gh release view <tag> --repo <owner>/<repo> --json url,tagName,body,isDraft,isPrerelease,assets` 核对状态、发布说明和附件，报告链接及对应提交。
