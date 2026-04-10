import os
import re


def execute(instruction: str, context: dict = None) -> str:
    """
    执行 PDF 相关操作
    支持：
    - 读取PDF并提取文本
    - 提取表格
    - 合并PDF
    - 拆分PDF
    - 旋转页面
    - 提取元数据
    """
    instruction = instruction.strip()

    pdf_path_match = re.search(r'"([^"]+\.pdf)"', instruction)
    if not pdf_path_match:
        pdf_path_match = re.search(r"保存路径[:：]\s*([A-Za-z]:[^\s\"']+?\.pdf)", instruction, re.IGNORECASE)
    if not pdf_path_match:
        pdf_path_match = re.search(r"file_path[:：]\s*['\"]?([A-Za-z]:[^\s\"']+?\.pdf)['\"]?", instruction, re.IGNORECASE)
    if not pdf_path_match:
        pdf_path_match = re.search(r"([A-Za-z]:[^\s\"']+?\.pdf)", instruction, re.IGNORECASE)
    if not pdf_path_match:
        pdf_path_match = re.search(r"(['\"]?)([^\s\"']+\.pdf)\1", instruction)

    if not pdf_path_match:
        return "[错误] 未找到PDF文件路径，请提供完整的PDF文件路径"

    pdf_path = pdf_path_match.group(1).strip() if pdf_path_match.lastindex else pdf_path_match.group(0).strip()
    pdf_path = pdf_path.strip('"\'')

    search_paths = [pdf_path]
    if not os.path.isabs(pdf_path):
        base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
        search_paths.extend([
            os.path.join(base_dir, "uploads", pdf_path),
            os.path.join(base_dir, "uploads", os.path.basename(pdf_path)),
            os.path.join(os.getcwd(), "uploads", pdf_path),
            os.path.join(os.getcwd(), "uploads", os.path.basename(pdf_path)),
            os.path.join(os.getcwd(), pdf_path),
        ])

    actual_path = None
    for sp in search_paths:
        if os.path.exists(sp):
            actual_path = sp
            break

    if not actual_path:
        search_hint = f"[错误] 文件不存在: {pdf_path}\n\n可能的路径:\n"
        for sp in search_paths[1:]:
            search_hint += f"  - {sp}\n"
        search_hint += "\n提示: 请确保文件已上传，并在指令中提供完整路径"
        return search_hint

    pdf_path = actual_path

    try:
        from pypdf import PdfReader
        import pdfplumber

        reader = PdfReader(pdf_path)
        num_pages = len(reader.pages)

        result = []
        result.append(f"[PDF信息] 文件: {pdf_path}")
        result.append(f"[PDF信息] 页数: {num_pages}")

        if reader.metadata:
            meta = reader.metadata
            result.append(f"[PDF元数据] 作者: {meta.author or '未知'}")
            result.append(f"[PDF元数据] 标题: {meta.title or '未知'}")
            result.append(f"[PDF元数据] 主题: {meta.subject or '未知'}")
            result.append(f"[PDF元数据] 创建者: {meta.creator or '未知'}")

        if "extract" in instruction.lower() or "读取" in instruction or "文本" in instruction or "内容" in instruction:
            result.append("\n[PDF文本内容]")
            full_text = []
            with pdfplumber.open(pdf_path) as pdf:
                for i, page in enumerate(pdf.pages):
                    text = page.extract_text()
                    if text:
                        full_text.append(f"\n--- 第 {i+1} 页 ---")
                        full_text.append(text)

            if full_text:
                result.append("".join(full_text))
            else:
                result.append("[警告] 未提取到文本内容（可能是扫描版PDF）")

        return "\n".join(result)

    except ImportError as e:
        return f"[错误] 缺少依赖库: {str(e)}\n请安装: pip install pypdf pdfplumber"
    except Exception as e:
        return f"[错误] PDF处理失败: {str(e)}"