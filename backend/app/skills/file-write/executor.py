import os


def execute(instruction: str, context: dict = None) -> str:
    """
    执行文件写入
    格式: file_path|content
    """
    if '|' not in instruction:
        return "[错误] 格式错误，请使用：文件路径|内容"

    parts = instruction.split('|', 1)
    file_path = parts[0].strip()
    content = parts[1].strip() if len(parts) > 1 else ""

    file_path = os.path.expanduser(file_path)

    if not os.path.isabs(file_path):
        return "[错误] 请使用绝对路径"

    try:
        os.makedirs(os.path.dirname(file_path), exist_ok=True)
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(content)
        return f"[成功] 文件已写入: {file_path}"
    except Exception as e:
        return f"[错误] 写入失败: {str(e)}"
