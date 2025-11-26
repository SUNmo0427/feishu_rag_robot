from pathlib import Path
from typing import Dict, List, Optional

class FeishuBlockToMarkdown:
    """将飞书文档块转换为Markdown格式"""
    
    def __init__(self, image_dir: Path = None, md_file_path: Path = None, md_dir: Path = None):
        """
        初始化转换器
        
        Args:
            image_dir: 图片目录路径
            md_file_path: markdown文件路径，用于计算相对路径
            md_dir: markdown文件所在目录
        """
        self.image_dir = image_dir
        self.md_file_path = md_file_path
        self.md_dir = md_dir
        
        # 计算从MD目录到图片目录的相对路径
        if image_dir and md_dir:
            try:
                # 计算相对路径：从MD文件所在目录到图片目录
                from pathlib import Path
                image_path_obj = Path(image_dir)
                md_path_obj = Path(md_dir)
                
                # 如果 image_dir 的父目录就是 md_dir，说明 image 是 md_dir 的子目录
                if image_path_obj.parent == md_path_obj:
                    # MD文件和image文件夹在同一级，直接使用文件夹名
                    self.relative_image_path = image_path_obj.name
                # 如果 md_dir 和 image_dir 是兄弟目录（父目录相同）
                elif md_path_obj.parent == image_path_obj.parent:
                    # 需要返回上级再进入image目录
                    self.relative_image_path = f"../{image_path_obj.name}"
                else:
                    # 尝试其他计算方式
                    rel_path = image_path_obj.relative_to(md_path_obj.parent)
                    self.relative_image_path = str(rel_path).replace('\\', '/')
            except (ValueError, Exception):
                # 如果无法计算相对路径，使用默认值
                self.relative_image_path = "image"
        else:
            self.relative_image_path = "image"
        
        # 定义块类型到转换方法的映射
        self.block_type_mapping = {
            1: self._convert_page,        # 页面
            2: self._convert_text,        # 文本
            3: self._convert_heading1,    # 一级标题
            4: self._convert_heading2,    # 二级标题
            5: self._convert_heading3,    # 三级标题
            6: self._convert_heading4,    # 四级标题
            7: self._convert_heading5,    # 五级标题
            8: self._convert_heading6,    # 六级标题
            9: self._convert_heading7,    # 七级标题
            10: self._convert_heading8,   # 八级标题
            11: self._convert_heading9,   # 九级标题
            12: self._convert_bullet,     # 无序列表
            13: self._convert_ordered,    # 有序列表
            14: self._convert_code,       # 代码块
            15: self._convert_quote,      # 引用
            17: self._convert_todo,       # 待办事项
            18: self._convert_table,      # 表格
            19: self._convert_image,      # 图片
            20: self._convert_file,       # 文件
            21: self._convert_link,      # 链接
            27: self._convert_image      # 图片（新版本）
        }
    
    def convert_blocks_to_markdown(self, blocks_data: Dict) -> str:
        """
        将飞书文档块转换为Markdown格式
        """
        if not blocks_data or "items" not in blocks_data:
            return ""
        
        blocks = blocks_data["items"]
        markdown_lines = []
        
        # 构建块ID到块的映射
        block_map = {block["block_id"]: block for block in blocks}
        
        # 找到根块（没有父块的块）
        root_blocks = [block for block in blocks if not block.get("parent_id")]
        
        # 按层级顺序处理块
        for root_block in root_blocks:
            self._process_block(root_block, block_map, markdown_lines, 0)
        
        return '\n'.join(markdown_lines)
    
    def _process_block(self, block: Dict, block_map: Dict, 
                      markdown_lines: List[str], indent_level: int):
        """处理单个块"""
        content = self._convert_block_content(block, indent_level)
        if content and content.strip():
            markdown_lines.append(content)
        
        # 递归处理子块
        for child_id in block.get("children", []):
            if child_id in block_map:
                child_block = block_map[child_id]
                self._process_block(child_block, block_map, markdown_lines, indent_level + 1)
    
    def _convert_block_content(self, block: Dict, indent_level: int) -> Optional[str]:
        """转换单个块的内容为Markdown"""
        block_type = block.get("block_type")
        converter = self.block_type_mapping.get(block_type)
        
        if converter:
            return converter(block, indent_level)
        return None
    
    def _convert_page(self, block: Dict, indent_level: int) -> str:
        """转换页面块"""
        if not block.get("page"):
            return ""
        
        elements = block["page"].get("elements", [])
        text_content = self._extract_text_from_elements(elements)
        return text_content
    
    def _convert_text(self, block: Dict, indent_level: int) -> str:
        """转换文本块"""
        if not block.get("text"):
            return ""
        
        elements = block["text"].get("elements", [])
        text_content = self._extract_text_from_elements(elements)
        indent = '  ' * indent_level
        return f"{indent}{text_content}"
    
    def _convert_heading1(self, block: Dict, indent_level: int) -> str:
        return self._convert_heading(block, "heading1", 1, indent_level)
    
    def _convert_heading2(self, block: Dict, indent_level: int) -> str:
        return self._convert_heading(block, "heading2", 2, indent_level)
    
    def _convert_heading3(self, block: Dict, indent_level: int) -> str:
        return self._convert_heading(block, "heading3", 3, indent_level)
    
    def _convert_heading4(self, block: Dict, indent_level: int) -> str:
        return self._convert_heading(block, "heading4", 4, indent_level)
    
    def _convert_heading5(self, block: Dict, indent_level: int) -> str:
        return self._convert_heading(block, "heading5", 5, indent_level)
    
    def _convert_heading6(self, block: Dict, indent_level: int) -> str:
        return self._convert_heading(block, "heading6", 6, indent_level)
    
    def _convert_heading7(self, block: Dict, indent_level: int) -> str:
        return self._convert_heading(block, "heading7", 7, indent_level)
    
    def _convert_heading8(self, block: Dict, indent_level: int) -> str:
        return self._convert_heading(block, "heading8", 8, indent_level)
    
    def _convert_heading9(self, block: Dict, indent_level: int) -> str:
        return self._convert_heading(block, "heading9", 9, indent_level)
    
    def _convert_heading(self, block: Dict, heading_field: str, level: int, indent_level: int) -> str:
        """通用标题转换方法"""
        if not block.get(heading_field):
            return ""
        
        heading_data = block[heading_field]
        elements = heading_data.get("elements", [])
        text_content = self._extract_text_from_elements(elements)
        indent = '  ' * indent_level
        return f"{indent}{'#' * level} {text_content}"
    
    def _convert_bullet(self, block: Dict, indent_level: int) -> str:
        """转换无序列表"""
        if not block.get("bullet"):
            return ""
        
        elements = block["bullet"].get("elements", [])
        text_content = self._extract_text_from_elements(elements)
        indent = '  ' * indent_level
        return f"{indent}- {text_content}"
    
    def _convert_ordered(self, block: Dict, indent_level: int) -> str:
        """转换有序列表"""
        if not block.get("ordered"):
            return ""
        
        elements = block["ordered"].get("elements", [])
        text_content = self._extract_text_from_elements(elements)
        indent = '  ' * indent_level
        return f"{indent}1. {text_content}"
    
    def _convert_code(self, block: Dict, indent_level: int) -> str:
        """转换代码块"""
        if not block.get("code"):
            return ""
        
        code_data = block["code"]
        elements = code_data.get("elements", [])
        text_content = self._extract_text_from_elements(elements)
        
        # 获取语言类型
        language = code_data.get("style", {}).get("language", "")
        
        indent = '  ' * indent_level
        code_block = f"{indent}```{language}\n{indent}{text_content}\n{indent}```"
        return code_block
    
    def _convert_quote(self, block: Dict, indent_level: int) -> str:
        """转换引用块"""
        if not block.get("quote"):
            return ""
        
        elements = block["quote"].get("elements", [])
        text_content = self._extract_text_from_elements(elements)
        lines = text_content.split('\n')
        indent = '  ' * indent_level
        quoted_lines = [f"{indent}> {line}" for line in lines if line.strip()]
        return '\n'.join(quoted_lines)
    
    def _convert_todo(self, block: Dict, indent_level: int) -> str:
        """转换待办事项"""
        if not block.get("todo"):
            return ""
        
        todo_data = block["todo"]
        checked = todo_data.get("checked", False)
        elements = todo_data.get("elements", [])
        text_content = self._extract_text_from_elements(elements)
        checkbox = "[x]" if checked else "[ ]"
        indent = '  ' * indent_level
        return f"{indent}{checkbox} {text_content}"
    
    def _convert_table(self, block: Dict, indent_level: int) -> str:
        """转换表格"""
        if not block.get("table"):
            return ""
        
        # 简化表格转换
        indent = '  ' * indent_level
        return f"{indent}[表格内容]"
    
    def _convert_image(self, block: Dict, indent_level: int) -> str:
        """转换图片块为标准Markdown格式 - 使用相对路径"""
        if not block.get("image"):
            return ""
        
        image_data = block["image"]
        
        # 获取图片描述文本
        alt_text = ""
        if "elements" in image_data:
            alt_text = self._extract_text_from_elements(image_data["elements"])
        
        if not alt_text:
            alt_text = "图片"
        
        indent = '  ' * indent_level
        
        # 优先使用本地相对路径
        local_path = image_data.get("local_path", "")
        filename = Path(local_path).name
        # 使用动态计算的相对路径
        image_path = f"{self.relative_image_path}/{filename}"
        # print(f"✅ 构建相对路径: {image_path}")
        
        # 标准的Markdown图片语法
        if image_path:
            return f"{indent}![{alt_text}]({image_path})"
        else:
            # 如果没有有效的图片路径，只显示替代文字
            return f"{indent}[图片: {alt_text}]"
    
    def _convert_file(self, block: Dict, indent_level: int) -> str:
        """转换文件"""
        if not block.get("file"):
            return ""
        
        file_data = block["file"]
        name = file_data.get("name", "")
        
        indent = '  ' * indent_level
        return f"{indent}[文件: {name}]"
    
    def _convert_link(self, block: Dict, indent_level: int) -> str:
        """转换链接"""
        if not block.get("link"):
            return ""
        
        link_data = block["link"]
        url = link_data.get("url", "")
        text = self._extract_text_from_elements(link_data.get("elements", []))
        
        if not text:
            text = url
        
        indent = '  ' * indent_level
        return f"{indent}[{text}]({url})"
    
    def _extract_text_from_elements(self, elements: List[Dict]) -> str:
        """从文本元素中提取文本内容"""
        text_parts = []
        
        for element in elements:
            if "text_run" in element:
                text_run = element["text_run"]
                content = text_run.get("content", "")
                
                # 处理文本样式
                style = text_run.get("text_element_style", {})
                content = self._apply_text_styles(content, style)
                
                text_parts.append(content)
            
            elif "mention_user" in element:
                # 处理@用户
                user_info = element["mention_user"]
                user_name = user_info.get("name", "用户")
                text_parts.append(f"@{user_name}")
            
            elif "mention_doc" in element:
                # 处理@文档
                doc_info = element["mention_doc"]
                doc_title = doc_info.get("title", "文档")
                text_parts.append(f"@{doc_title}")
            
            elif "equation" in element:
                # 处理公式
                equation = element["equation"]
                content = equation.get("content", "")
                text_parts.append(f"${content}$")
        
        return ''.join(text_parts)
    
    def _apply_text_styles(self, content: str, style: Dict) -> str:
        """应用文本样式到Markdown"""
        if not content:
            return content
        
        # 粗体
        if style.get("bold"):
            content = f"**{content}**"
        
        # 斜体
        if style.get("italic"):
            content = f"*{content}*"
        
        # 删除线
        if style.get("strikethrough"):
            content = f"~~{content}~~"
        
        # 下划线
        if style.get("underline"):
            content = f"<u>{content}</u>"
        
        # 行内代码
        if style.get("inline_code"):
            content = f"`{content}`"
        
        # 链接
        link = style.get("link")
        if link:
            url = link.get("url", "")
            if url:
                content = f"[{content}]({url})"
        
        return content


__all__ = ['FeishuBlockToMarkdown']