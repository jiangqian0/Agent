import subprocess
import json


def execute(instruction: str, context: dict = None) -> str:
    """
    执行 Web 搜索
    格式: search_query|engine (可选 engine: google, bing, duckduckgo)
    """
    if not instruction.strip():
        return "[错误] 搜索内容为空"

    parts = instruction.split('|')
    query = parts[0].strip()
    engine = parts[1].strip() if len(parts) > 1 else "duckduckgo"

    try:
        if engine == "google":
            url = f"https://www.google.com/search?q={subprocess.list2cmdline([query])}"
        elif engine == "bing":
            url = f"https://www.bing.com/search?q={subprocess.list2cmdline([query])}"
        else:
            url = f"https://duckduckgo.com/?q={subprocess.list2cmdline([query])}"

        return f"[搜索结果]\n请在浏览器打开: {url}\n\n或者使用 MCP 工具进行更深入的搜索"
    except Exception as e:
        return f"[错误] 搜索失败: {str(e)}"
