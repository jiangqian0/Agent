# Skills 索引

## 可用技能

当需要使用技能时，先读取对应路径的 SKILL.md 文档，按照说明执行。部分技能包含可执行脚本（见 metadata.yaml 中的 executor 信息）。

| 名称 | 描述 | 路径 | 执行器 |
|------|------|------|--------|
| algorithmic-art | Creating algorithmic art using p5.js with seeded randomness and interactive parameter exploration. | algorithmic-art/SKILL.md | - |
| canvas-design | Create beautiful visual art in .png and .pdf documents using design philosophy. | canvas-design/SKILL.md | - |
| claude-api | Anthropic Claude API patterns for Python and TypeScript. Covers Messages API, streaming, tool use, vision, extended thinking, batches, prompt caching, and Claude Agent SDK. | claude-api/SKILL.md | - |
| command | Execute system command line commands. Supports shell commands, scripts, and system operations. | command/SKILL.md | executor.py |
| deployment-patterns | Deployment workflows, CI/CD pipeline patterns, Docker containerization, health checks, rollback strategies, and production readiness checklists. | deployment-patterns/SKILL.md | - |
| doc-coauthoring | Guide users through a structured workflow for co-authoring documentation. Use when writing documentation, proposals, technical specs, decision docs. | doc-coauthoring/SKILL.md | - |
| documentation-lookup | Use up-to-date library and framework docs via Context7 MCP instead of training data. | documentation-lookup/SKILL.md | - |
| docx | Create, read, edit, or manipulate Word documents (.docx files). Includes scripts for unpacking, packing, validating, and converting. | docx/SKILL.md | scripts/ |
| file-write | Write or create files with specific content. Supports any file type with proper encoding handling. | file-write/SKILL.md | executor.py |
| frontend-design | Create distinctive, production-grade frontend interfaces with high design quality. | frontend-design/SKILL.md | - |
| git-operations | Git version control operations including branch management, commits, merging, and conflict resolution. | git-operations/SKILL.md | - |
| internal-comms | Write all kinds of internal communications (status reports, leadership updates, newsletters, FAQs, incident reports, project updates). | internal-comms/SKILL.md | - |
| mcp-builder | Guide for creating high-quality MCP (Model Context Protocol) servers that enable LLMs to interact with external services. | mcp-builder/SKILL.md | - |
| pdf | Reading, extracting, combining, splitting, rotating, watermarking, creating, filling forms, encrypting/decrypting PDFs, and OCR. | pdf/SKILL.md | - |
| pptx | Create, read, edit, modify, combine, or split .pptx slide decks, pitch decks, presentations. | pptx/SKILL.md | - |
| search | Web search skill. Supports searching via web search engines like Google, Bing, DuckDuckGo. | search/SKILL.md | executor.py |
| security-scanner | Code security scanning and vulnerability detection. Detects SQL injection, XSS, command injection, hardcoded secrets, and other security issues. | security-scanner/SKILL.md | - |
| skill-creator | Create new skills, modify and improve existing skills, and measure skill performance. | skill-creator/SKILL.md | - |
| slack-gif-creator | Create animated GIFs for Slack using canvas design techniques. | slack-gif-creator/SKILL.md | - |
| test-generator | Auto-generate unit tests, integration tests, and E2E tests. Supports Python, JavaScript, TypeScript, Go, Rust, Java and more. | test-generator/SKILL.md | - |
| theme-factory | Design and generate visual themes for applications and websites. | theme-factory/SKILL.md | - |
| web-artifacts-builder | Build interactive web artifacts including HTML, CSS, JavaScript components and applications. | web-artifacts-builder/SKILL.md | - |
| webapp-testing | Testing patterns and workflows for web applications including unit, integration, and E2E testing. | webapp-testing/SKILL.md | - |
| xlsx | Create, read, edit, or manipulate Excel spreadsheets (.xlsx files). | xlsx/SKILL.md | - |

## Skill 执行机制

每个 Skill 目录结构：

```
skill-name/
├── SKILL.md           # 技能文档（教 AI 怎么用）
├── metadata.yaml      # 元数据（可选）：触发关键词、依赖 MCP 服务
├── executor.py        # 可选：Python 执行器模块
└── scripts/           # 可选：CLI 脚本目录
    ├── office/
    │   ├── unpack.py
    │   ├── pack.py
    │   └── validate.py
    └── ...
```

### 执行方式

1. **executor.py**: Python 模块，包含 `execute(instruction, context)` 函数
2. **CLI 脚本**: 通过 `python scripts/xxx.py` 或 `bash scripts/xxx.sh` 调用

### API 端点

```bash
# 查看技能列表
GET /api/skills/list

# 查看技能详情
GET /api/skills/{skill_name}

# 查看技能执行器信息
GET /api/skills/{skill_name}/executor

# 执行技能
POST /api/skills/{skill_name}/execute
{
  "instruction": "python office/unpack.py document.docx output/",
  "context": {}
}
```
