import os
import time
from pathlib import Path
from typing import List, Dict, Any, Optional
from datetime import datetime


class MarkdownMemoryService:
    def __init__(self, memory_dir: str = None):
        if memory_dir is None:
            memory_dir = os.path.join(os.path.dirname(__file__), "..", "..", "memory_files")
        self.memory_dir = Path(memory_dir)
        self.memory_dir.mkdir(parents=True, exist_ok=True)
        self.session_notes_file = self.memory_dir / "session_notes.md"
        self.project_context_file = self.memory_dir / "project_context.md"
        self._ensure_default_files()

    def _ensure_default_files(self):
        if not self.session_notes_file.exists():
            self.session_notes_file.write_text("# 会话笔记\n\n", encoding="utf-8")
        if not self.project_context_file.exists():
            self.project_context_file.write_text("# 项目上下文\n\n## 技术栈\n\n## 项目规范\n\n## 用户偏好\n\n", encoding="utf-8")

    def add_session_note(self, title: str, content: str, tags: List[str] = None) -> bool:
        try:
            timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")
            tag_str = " ".join([f"#{tag}" for tag in (tags or [])])

            with open(self.session_notes_file, "a", encoding="utf-8") as f:
                f.write(f"\n## {timestamp} - {title} {tag_str}\n\n")
                f.write(f"{content}\n\n")
            return True
        except Exception as e:
            print(f"[MarkdownMemory] Failed to add session note: {e}")
            return False

    def update_project_context(self, section: str, content: str) -> bool:
        try:
            full_content = self.project_context_file.read_text(encoding="utf-8")
            lines = full_content.split("\n")
            new_lines = []
            in_section = False
            section_found = False

            for line in lines:
                if line.startswith(f"## {section}"):
                    in_section = True
                    section_found = True
                    new_lines.append(line)
                    new_lines.append(f"\n{content}\n")
                elif in_section and line.startswith("## "):
                    in_section = False
                    new_lines.append(line)
                elif not in_section:
                    new_lines.append(line)

            if not section_found:
                new_lines.append(f"\n## {section}\n\n{content}\n")

            self.project_context_file.write_text("\n".join(new_lines), encoding="utf-8")
            return True
        except Exception as e:
            print(f"[MarkdownMemory] Failed to update project context: {e}")
            return False

    def get_project_context(self) -> str:
        try:
            return self.project_context_file.read_text(encoding="utf-8")
        except Exception as e:
            print(f"[MarkdownMemory] Failed to read project context: {e}")
            return ""

    def get_recent_notes(self, limit: int = 5) -> str:
        try:
            content = self.session_notes_file.read_text(encoding="utf-8")
            sections = content.split("## ")
            recent = sections[-limit:] if len(sections) > limit else sections
            return "\n## ".join(recent) if recent else ""
        except Exception as e:
            print(f"[MarkdownMemory] Failed to read recent notes: {e}")
            return ""

    def search_notes(self, query: str) -> List[Dict[str, Any]]:
        try:
            content = self.session_notes_file.read_text(encoding="utf-8")
            lines = content.split("\n")
            results = []
            current_section = ""
            current_content = []

            for line in lines:
                if line.startswith("## "):
                    if current_section and current_content:
                        full_content = " ".join(current_content)
                        if query.lower() in full_content.lower() or query.lower() in current_section.lower():
                            results.append({
                                "title": current_section,
                                "content": full_content[:200],
                                "type": "session_note"
                            })
                    current_section = line.replace("## ", "").strip()
                    current_content = []
                else:
                    current_content.append(line)

            if current_section and current_content:
                full_content = " ".join(current_content)
                if query.lower() in full_content.lower() or query.lower() in current_section.lower():
                    results.append({
                        "title": current_section,
                        "content": full_content[:200],
                        "type": "session_note"
                    })

            return results
        except Exception as e:
            print(f"[MarkdownMemory] Failed to search notes: {e}")
            return []

    def generate_session_summary(self, task: str, completed_actions: List[str],
                                 tool_results: List[str], reflection: str) -> str:
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")
        summary = f"## {timestamp} - {task[:50]}\n\n"
        summary += f"**任务**: {task}\n\n"
        summary += f"**完成操作** ({len(completed_actions)}步):\n"
        for i, action in enumerate(completed_actions[-5:], 1):
            summary += f"{i}. {action}\n"
        summary += f"\n**反思**: {reflection[:200]}\n"
        return summary

    def save_session_summary(self, task: str, completed_actions: List[str],
                             tool_results: List[str], reflection: str) -> bool:
        summary = self.generate_session_summary(task, completed_actions, tool_results, reflection)
        return self.add_session_note(f"任务完成: {task[:30]}", summary, tags=["session-summary"])


_markdown_memory_service: Optional[MarkdownMemoryService] = None


def get_markdown_memory_service() -> MarkdownMemoryService:
    global _markdown_memory_service
    if _markdown_memory_service is None:
        _markdown_memory_service = MarkdownMemoryService()
    return _markdown_memory_service