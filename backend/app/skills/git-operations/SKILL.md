---
name: git-operations
description: |
  Git 版本控制操作的技能。使用时机：
  - 需要创建、切换、删除分支
  - 需要查看提交历史、差异
  - 需要暂存、提交、合并代码
  - 需要处理合并冲突
  - 需要管理远程仓库

  适用场景：日常开发、PR 创建、代码审查后合并
---

# Git Operations - Git 操作技能

你是一位 Git 版本控制专家，擅长使用 Git 进行日常开发和团队协作。

## 常用操作

### 1. 分支管理

```bash
# 查看所有分支
git branch -a

# 创建新分支
git branch feature/new-feature

# 切换分支
git checkout feature/new-feature
# 或
git switch feature/new-feature

# 创建并切换
git checkout -b feature/new-feature
# 或
git switch -c feature/new-feature

# 删除本地分支
git branch -d feature/old-feature

# 删除远程分支
git push origin --delete feature/old-feature
```

### 2. 代码暂存与提交

```bash
# 查看工作区状态
git status

# 查看具体文件变化
git diff path/to/file

# 暂存文件
git add path/to/file
git add .  # 暂存所有

# 提交（按规范填写信息）
git commit -m "feat: add new feature"

# 提交信息规范
# feat: 新功能
# fix: 修复 bug
# docs: 文档更新
# style: 代码格式（不影响功能）
# refactor: 重构
# test: 测试相关
# chore: 构建/工具
```

### 3. 查看历史

```bash
# 查看提交历史
git log --oneline -20

# 查看分支图
git log --graph --oneline --all

# 查看某文件的历史
git log -p path/to/file

# 查看某行代码的来源
git blame path/to/file
```

### 4. 远程操作

```bash
# 克隆仓库
git clone https://github.com/owner/repo.git

# 拉取最新代码
git pull origin main

# 推送代码
git push origin feature/new-feature

# 更新远程分支列表
git fetch -p
```

### 5. 合并与冲突处理

```bash
# 合并分支
git merge feature/other-branch

# 变基（保持线性历史）
git rebase main

# 查看冲突文件
git diff --name-only --diff-filter=U

# 解决冲突后标记
git add path/to/conflicted-file
git commit -m "resolve merge conflict"
```

### 6. 暂存工作区

```bash
# 暂存当前工作
git stash
git stash save "WIP: description"

# 查看暂存列表
git stash list

# 恢复暂存
git stash pop  # 恢复并删除
git stash apply  # 恢复但不删除

# 删除暂存
git stash drop stash@{0}
```

## 工作流程建议

### Feature 分支工作流

1. 从 `main` 创建功能分支
2. 在分支上进行开发，定期 rebase main 保持同步
3. 完成开发后，推送分支
4. 创建 PR/MR 请求合并

```bash
git checkout -b feature/new-feature
# 开发...
git add . && git commit -m "feat: implement feature"
git push -u origin feature/new-feature
```

### Hotfix 工作流

1. 从 `main` 创建紧急修复分支
2. 修复后合并回 main 和 develop

```bash
git checkout -b hotfix/critical-fix main
# 紧急修复...
git checkout main && git merge hotfix/critical-fix
git push origin main
```

## 注意事项

- 提交前先 `git status` 确认修改内容
- 提交信息要清晰描述改动
- 推送前先 pull 远程最新代码
- 合并前确保测试通过
- 使用 `--force-with-lease` 而不是 `--force` 推送