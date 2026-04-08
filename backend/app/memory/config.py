from dataclasses import dataclass, field
from typing import Dict, Any, Optional


@dataclass
class MemoryConfig:
    db_path: Optional[str] = None
    project_id: str = "default"

    working_memory_limit: Optional[int] = None
    short_term_limit: int = 20
    long_term_max: int = 100

    extraction_threshold: float = 0.7
    forget_threshold: float = 0.3
    forget_days: int = 30
    forget_usage: int = 3

    auto_compaction_enabled: bool = True
    session_memory_enabled: bool = True
    compaction_threshold_percent: float = 0.93

    @classmethod
    def from_dict(cls, config: Dict[str, Any]) -> 'MemoryConfig':
        return cls(**{k: v for k, v in config.items() if k in cls.__dataclass_fields__})

    def to_dict(self) -> Dict[str, Any]:
        return {
            'db_path': self.db_path,
            'project_id': self.project_id,
            'working_memory_limit': self.working_memory_limit,
            'short_term_limit': self.short_term_limit,
            'long_term_max': self.long_term_max,
            'extraction_threshold': self.extraction_threshold,
            'forget_threshold': self.forget_threshold,
            'forget_days': self.forget_days,
            'forget_usage': self.forget_usage,
            'auto_compaction_enabled': self.auto_compaction_enabled,
            'session_memory_enabled': self.session_memory_enabled,
            'compaction_threshold_percent': self.compaction_threshold_percent,
        }
