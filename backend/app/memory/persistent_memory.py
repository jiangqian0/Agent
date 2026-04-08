import os
import time
import uuid
import json
import shutil
from typing import List, Dict, Any, Optional, Callable
from dataclasses import dataclass, asdict


MEMORY_TYPES = {
    'user': '用户身份、角色、偏好',
    'feedback': '用户的纠正和反馈',
    'project': '非代码的项目知识',
    'reference': '工具/API 使用笔记'
}


MEMORY_TEMPLATE = """---
name: {name}
description: {description}
type: {memory_type}
created_at: {created_at}
updated_at: {updated_at}
tags: {tags}
confidence: {confidence}
---

{content}
"""


MEMORY_INDEX_TEMPLATE = """# Memory Index

This file tracks all persistent memories organized by type.

## User Preferences
{muser_entries}

## Feedback & Corrections
{mfeedback_entries}

## Project Knowledge
{mproject_entries}

## Reference Information
{mreference_entries}

---
Last updated: {last_updated}
"""


@dataclass
class MemoryEntry:
    """记忆条目"""
    id: str
    name: str
    description: str
    memory_type: str
    content: str
    tags: List[str]
    confidence: float
    created_at: str
    updated_at: str
    file_path: Optional[str] = None


@dataclass
class PersistentMemoryConfig:
    """持久记忆配置"""
    base_dir: str = None
    auto_save: bool = True
    max_file_size: int = 50000
    index_file: str = "MEMORY.md"


class PersistentMemory:
    """持久记忆存储 - Claude Code 风格的 memdir

    特性：
    - Markdown 文件存储，是人类可读、可版本控制的
    - 严格的分类体系：user | feedback | project | reference
    - 自动维护索引文件
    - 支持 YAML frontmatter 元数据
    """

    def __init__(self, project_id: str = "default", config: PersistentMemoryConfig = None):
        self.project_id = project_id
        self.config = config or PersistentMemoryConfig()

        if self.config.base_dir is None:
            self.config.base_dir = os.path.join(
                os.path.dirname(os.path.dirname(__file__)),
                "memory_files",
                "projects",
                project_id
            )

        self.memory_dir = self.config.base_dir
        os.makedirs(self.memory_dir, exist_ok=True)

        self._ensure_structure()

    def _ensure_structure(self):
        """确保目录结构存在"""
        subdirs = ['user', 'feedback', 'project', 'reference']
        for subdir in subdirs:
            path = os.path.join(self.memory_dir, subdir)
            os.makedirs(path, exist_ok=True)

        index_path = os.path.join(self.memory_dir, self.config.index_file)
        if not os.path.exists(index_path):
            self._update_index([])

    def add(self, content: str, memory_type: str, name: str = None,
            description: str = "", tags: List[str] = None,
            confidence: float = 0.7) -> MemoryEntry:
        """添加新记忆"""
        if memory_type not in MEMORY_TYPES:
            raise ValueError(f"Invalid memory type: {memory_type}. Must be one of {list(MEMORY_TYPES.keys())}")

        now = time.strftime('%Y-%m-%d %H:%M:%S')
        entry_id = str(uuid.uuid4())

        if name is None:
            name = f"{memory_type}_{entry_id[:8]}"

        entry = MemoryEntry(
            id=entry_id,
            name=name,
            description=description,
            memory_type=memory_type,
            content=content,
            tags=tags or [],
            confidence=confidence,
            created_at=now,
            updated_at=now
        )

        file_path = self._get_file_path(memory_type, entry_id)
        entry.file_path = file_path

        self._write_memory_file(entry)
        self._update_index_in_memory(entry, add=True)

        return entry

    def update(self, entry_id: str, content: str = None,
               tags: List[str] = None, confidence: float = None) -> bool:
        """更新记忆"""
        entry = self._find_entry(entry_id)
        if not entry:
            return False

        if content is not None:
            entry.content = content
        if tags is not None:
            entry.tags = tags
        if confidence is not None:
            entry.confidence = confidence

        entry.updated_at = time.strftime('%Y-%m-%d %H:%M:%S')

        self._write_memory_file(entry)
        return True

    def delete(self, entry_id: str) -> bool:
        """删除记忆（软删除）"""
        entry = self._find_entry(entry_id)
        if not entry:
            return False

        entry.file_path = None
        self._update_index_in_memory(entry, add=False)
        return True

    def get(self, entry_id: str) -> Optional[MemoryEntry]:
        """获取记忆"""
        return self._find_entry(entry_id)

    def get_by_type(self, memory_type: str) -> List[MemoryEntry]:
        """按类型获取所有记忆"""
        type_dir = os.path.join(self.memory_dir, memory_type)
        if not os.path.exists(type_dir):
            return []

        entries = []
        for filename in os.listdir(type_dir):
            if filename.endswith('.md'):
                file_path = os.path.join(type_dir, filename)
                entry = self._read_memory_file(file_path)
                if entry:
                    entries.append(entry)
        return entries

    def search(self, query: str, memory_types: List[str] = None) -> List[MemoryEntry]:
        """搜索记忆"""
        if memory_types is None:
            memory_types = list(MEMORY_TYPES.keys())

        results = []
        for mem_type in memory_types:
            entries = self.get_by_type(mem_type)
            for entry in entries:
                if self._match_query(entry, query):
                    results.append(entry)

        return sorted(results, key=lambda e: e.confidence, reverse=True)

    def get_all(self) -> List[MemoryEntry]:
        """获取所有记忆"""
        all_entries = []
        for mem_type in MEMORY_TYPES.keys():
            all_entries.extend(self.get_by_type(mem_type))
        return sorted(all_entries, key=lambda e: e.confidence, reverse=True)

    def get_index_content(self) -> str:
        """获取索引文件内容"""
        index_path = os.path.join(self.memory_dir, self.config.index_file)
        if os.path.exists(index_path):
            with open(index_path, 'r', encoding='utf-8') as f:
                return f.read()
        return ""

    def _get_file_path(self, memory_type: str, entry_id: str) -> str:
        """获取记忆文件路径"""
        return os.path.join(self.memory_dir, memory_type, f"{entry_id}.md")

    def _write_memory_file(self, entry: MemoryEntry):
        """写入记忆文件"""
        content = MEMORY_TEMPLATE.format(
            name=entry.name,
            description=entry.description,
            memory_type=entry.memory_type,
            created_at=entry.created_at,
            updated_at=entry.updated_at,
            tags=json.dumps(entry.tags, ensure_ascii=False),
            confidence=entry.confidence,
            content=entry.content
        )

        with open(entry.file_path, 'w', encoding='utf-8') as f:
            f.write(content)

    def _read_memory_file(self, file_path: str) -> Optional[MemoryEntry]:
        """读取记忆文件"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()

            parts = content.split('---', 2)
            if len(parts) < 3:
                return None

            frontmatter = parts[1].strip()
            body = parts[2].strip()

            meta = {}
            for line in frontmatter.split('\n'):
                if ':' in line:
                    key, value = line.split(':', 1)
                    meta[key.strip()] = value.strip()

            entry_id = os.path.splitext(os.path.basename(file_path))[0]

            return MemoryEntry(
                id=entry_id,
                name=meta.get('name', ''),
                description=meta.get('description', ''),
                memory_type=meta.get('type', ''),
                content=body,
                tags=json.loads(meta.get('tags', '[]')),
                confidence=float(meta.get('confidence', 0.5)),
                created_at=meta.get('created_at', ''),
                updated_at=meta.get('updated_at', ''),
                file_path=file_path
            )
        except Exception as e:
            print(f"[PersistentMemory] Failed to read {file_path}: {e}")
            return None

    def _find_entry(self, entry_id: str) -> Optional[MemoryEntry]:
        """查找记忆"""
        for mem_type in MEMORY_TYPES.keys():
            file_path = self._get_file_path(mem_type, entry_id)
            if os.path.exists(file_path):
                return self._read_memory_file(file_path)
        return None

    def _match_query(self, entry: MemoryEntry, query: str) -> bool:
        """检查记忆是否匹配查询"""
        query_lower = query.lower()
        return (
            query_lower in entry.content.lower() or
            query_lower in entry.name.lower() or
            query_lower in entry.description.lower() or
            any(query_lower in tag.lower() for tag in entry.tags)
        )

    def _update_index_in_memory(self, entry: MemoryEntry, add: bool = True):
        """更新内存中的索引"""
        index_path = os.path.join(self.memory_dir, self.config.index_file)
        if not os.path.exists(index_path):
            self._update_index([])
            return

        try:
            with open(index_path, 'r', encoding='utf-8') as f:
                content = f.read()

            entry_link = f"- [{entry.name}]({entry.memory_type}/{entry.id}.md) — {entry.description}"

            if add:
                section_marker = self._get_section_marker(entry.memory_type)
                if section_marker in content:
                    content = content.replace(section_marker, section_marker + "\n" + entry_link)
            else:
                for line in content.split('\n'):
                    if entry.id in line:
                        content = content.replace(line + "\n", "")

            with open(index_path, 'w', encoding='utf-8') as f:
                f.write(content)
        except Exception as e:
            print(f"[PersistentMemory] Failed to update index: {e}")

    def _update_index(self, entries: List[MemoryEntry]):
        """更新索引文件"""
        sections = {mem_type: [] for mem_type in MEMORY_TYPES.keys()}

        for entry in entries:
            link = f"- [{entry.name}]({entry.memory_type}/{entry.id}.md) — {entry.description}"
            sections[entry.memory_type].append(link)

        index_content = MEMORY_INDEX_TEMPLATE.format(
            muser_entries="\n".join(sections['user']) or "- (empty)",
            mfeedback_entries="\n".join(sections['feedback']) or "- (empty)",
            mproject_entries="\n".join(sections['project']) or "- (empty)",
            mreference_entries="\n".join(sections['reference']) or "- (empty)",
            last_updated=time.strftime('%Y-%m-%d %H:%M:%S')
        )

        index_path = os.path.join(self.memory_dir, self.config.index_file)
        with open(index_path, 'w', encoding='utf-8') as f:
            f.write(index_content)

    def _get_section_marker(self, memory_type: str) -> str:
        """获取类型对应的索引段落标记"""
        markers = {
            'user': '## User Preferences',
            'feedback': '## Feedback & Corrections',
            'project': '## Project Knowledge',
            'reference': '## Reference Information'
        }
        return markers.get(memory_type, '')


class PersistentMemoryManager:
    """持久记忆管理器"""

    def __init__(self):
        self._memories: Dict[str, PersistentMemory] = {}

    def get_or_create(self, project_id: str = "default") -> PersistentMemory:
        """获取或创建持久记忆"""
        if project_id not in self._memories:
            self._memories[project_id] = PersistentMemory(project_id)
        return self._memories[project_id]

    def add_memory(self, project_id: str, content: str, memory_type: str,
                   name: str = None, description: str = "", tags: List[str] = None,
                   confidence: float = 0.7) -> MemoryEntry:
        """添加记忆"""
        pm = self.get_or_create(project_id)
        return pm.add(content, memory_type, name, description, tags, confidence)

    def get_user_preferences(self, project_id: str = "default") -> List[MemoryEntry]:
        """获取用户偏好"""
        pm = self.get_or_create(project_id)
        return pm.get_by_type('user')

    def get_feedback(self, project_id: str = "default") -> List[MemoryEntry]:
        """获取反馈记忆"""
        pm = self.get_or_create(project_id)
        return pm.get_by_type('feedback')

    def search_memories(self, project_id: str, query: str) -> List[MemoryEntry]:
        """搜索记忆"""
        pm = self.get_or_create(project_id)
        return pm.search(query)