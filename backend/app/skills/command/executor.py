import subprocess


def execute(instruction: str, context: dict = None) -> str:
    """
    执行命令行命令
    """
    if not instruction.strip():
        return "[错误] 命令为空"

    try:
        result = subprocess.run(
            instruction,
            shell=True,
            capture_output=True,
            text=True,
            timeout=60
        )

        output = []
        if result.stdout:
            output.append(f"[stdout]\n{result.stdout}")
        if result.stderr:
            output.append(f"[stderr]\n{result.stderr}")
        output.append(f"[返回码: {result.returncode}]")

        return "\n".join(output)
    except subprocess.TimeoutExpired:
        return "[错误] 命令执行超时（60秒）"
    except Exception as e:
        return f"[错误] 执行失败: {str(e)}"
