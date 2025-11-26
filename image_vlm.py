"""
图片处理功能
"""

import re
import base64
from pathlib import Path
from datetime import datetime
from typing import Tuple, List, Dict, Optional
from dotenv import load_dotenv
load_dotenv(override=True)
from langchain_openai import AzureChatOpenAI
from langchain_core.messages import HumanMessage
from langchain_core.output_parsers import JsonOutputParser
from pydantic import BaseModel, Field


class ImageCaption(BaseModel):
    """图片分析结果"""
    title: str = Field(description="标题")
    description: str = Field(description="详细描述")


class MarkdownImageProcessor:
    """Markdown图片处理器"""
    
    def __init__(self, enable_vlm: bool = False, model_name: str = "gpt-4.1", result_dir: str = "result"):
        """
        初始化图片处理器
        
        Args:
            enable_vlm: 是否启用视觉语言模型
            model_name: 模型名称
            result_dir: 结果保存目录（已弃用，处理后的文件将保存在原始文件同级目录）
        """
        # 不再创建result目录，因为处理后的文件将保存在原始文件同级目录
        self.result_dir = Path(result_dir)  # 保留此变量以保持兼容性
        
        # 图片路径正则表达式
        self.image_pattern = re.compile(r'!\[(.*?)\]\((.*?)\)')
        
        # 初始化视觉语言模型
        self.enable_vlm = enable_vlm
        self.vlm_client = None
        
        if enable_vlm:
            self.vlm_client = AzureChatOpenAI(
                deployment_name=model_name,
                temperature=0,
                top_p=0.1,
                streaming=False,
            )
            self.image_caption_parser = JsonOutputParser(pydantic_object=ImageCaption)

    def process_markdown_content(self, content: str, base_dir: Path) -> str:
        """
        处理Markdown内容中的图片，返回处理后的内容（不保存文件）
        
        Args:
            content: Markdown内容
            base_dir: 图片基础目录
            
        Returns:
            处理后的Markdown内容
        """
        processed_content, image_analysis_results = self._process_images_in_markdown(content, base_dir)
        
        # 可选：保存分析报告
        if image_analysis_results:
            self._save_analysis_report(base_dir, content, processed_content, image_analysis_results)
        
        return processed_content

    def process_markdown_file(self, file_path: str) -> None:
        """
        处理Markdown文件中的图片（保存到新文件）
        
        Args:
            file_path: Markdown文件路径
        """
        md_file = Path(file_path)
        if not md_file.exists():
            raise FileNotFoundError(f"Markdown文件不存在: {file_path}")
        
        # 读取Markdown内容
        with open(md_file, 'r', encoding='utf-8') as f:
            original_content = f.read()
        
        # 处理图片描述
        processed_content, image_analysis_results = self._process_images_in_markdown(original_content, md_file.parent)
        
        # 保存处理后的Markdown到result目录
        self._save_processed_markdown(md_file, processed_content, image_analysis_results)

    def _process_images_in_markdown(self, content: str, md_dir: Path) -> Tuple[str, List[Dict]]:
        """
        处理Markdown中的图片，生成描述并替换[]中的内容，确保图片路径引用同级的images文件夹
        
        Args:
            content: Markdown内容
            md_dir: Markdown文件所在目录
            
        Returns:
            Tuple[处理后的Markdown内容, 图片分析结果列表]
        """
        image_analysis_results = []
        
        def replace_image(match):
            alt_text = match.group(1)  # 图片描述文字，如"图片"
            image_path = match.group(2)  # 图片路径，如"image/image_01.jpg"或"images/image_01.jpg"
            
            # 构建完整的图片路径，支持images或image目录
            # 优先尝试images目录（与md文件同级）
            if image_path.startswith("image/") or image_path.startswith("images/"):
                # 提取图片文件名
                img_filename = image_path.split("/")[-1]
                # 构建指向images目录的完整路径
                full_image_path = md_dir / "images" / img_filename
                # 保持原始路径格式，确保与md文件同级
                new_image_path = f"images/{img_filename}"
            else:
                # 如果不是以image/开头，尝试直接使用文件名
                img_filename = image_path
                full_image_path = md_dir / "images" / img_filename
                new_image_path = f"images/{img_filename}"
            
            # print(f"处理图片: {alt_text} -> {full_image_path}")
            
            analysis_result = {
                'original_alt': alt_text,
                'image_path': str(full_image_path),
                'relative_path': image_path,
                'caption_generated': False,
                'new_alt': alt_text
            }
            
            if full_image_path.exists():
                # 生成图片描述
                caption = self.analyze_image_caption(full_image_path)
                if caption:
                    # 用生成的描述替换[]中的内容
                    new_alt_text = caption
                    analysis_result.update({
                        'caption_generated': True,
                        'new_alt': new_alt_text,
                        'generated_caption': caption
                    })
                else:
                    new_alt_text = alt_text
                    print(f"⚠️ 无法生成图片描述，保持原样: {alt_text}")
            else:
                new_alt_text = alt_text
                print(f"❌ 图片文件不存在: {full_image_path}")
            
            image_analysis_results.append(analysis_result)
            # 返回更新后的图片引用，确保指向同级的images目录
            return f"![{new_alt_text}]({new_image_path})"
        
        # 替换所有图片标记
        processed_content = self.image_pattern.sub(replace_image, content)
        return processed_content, image_analysis_results

    def _save_analysis_report(self, base_dir: Path, original_content: str, processed_content: str, image_results: List[Dict]):
        """
        保存分析报告
        
        Args:
            base_dir: 基础目录
            original_content: 原始内容
            processed_content: 处理后的内容
            image_results: 图片分析结果
        """
        # 
        pass
    

    def _save_processed_markdown(self, original_file: Path, processed_content: str, image_results: List[Dict]) -> None:
        """
        保存处理后的Markdown文件到与原始文件相同的目录，确保与images文件夹同级
        """
        # 生成结果文件名，保存在原始文件的同级目录
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        original_name = original_file.stem
        result_filename = f"{original_name}_processed_{timestamp}.md"
        # 将处理后的文件保存在原始文件同级目录，而不是result目录
        result_file = original_file.parent / result_filename
        
        # 创建结果报告
        report_content = self._generate_analysis_report(original_file, processed_content, image_results)
        
        # 保存处理后的Markdown
        try:
            with open(result_file, 'w', encoding='utf-8') as f:
                f.write(processed_content)
            print(f"✓ 处理后的Markdown已保存到: {result_file}")
        except Exception as e:
            print(f"✗ 保存Markdown文件失败: {str(e)}")

    def _generate_analysis_report(self, original_content, processed_content: str, image_results: List[Dict], timestamp: str = None) -> str:
        """
        生成图片分析报告
        
        Args:
            original_content: 原始内容或原始文件路径
            processed_content: 处理后的内容
            image_results: 图片分析结果
            timestamp: 时间戳
            
        Returns:
            报告内容
        """
        if timestamp is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # 处理original_content参数（可能是Path对象或字符串）
        if isinstance(original_content, Path):
            original_name = original_content.name
        else:
            original_name = "内容处理"
        
        report = []
        report.append(f"# 文档图片分析报告")
        report.append("")
        report.append(f"**分析时间**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        report.append(f"**处理的图片数量**: {len(image_results)}")
        report.append("")
        
        # 统计信息
        processed_count = sum(1 for img in image_results if img['caption_generated'])
        report.append("## 处理统计")
        report.append(f"- 总图片数: {len(image_results)}")
        report.append(f"- 成功处理: {processed_count}")
        report.append(f"- 处理失败: {len(image_results) - processed_count}")
        report.append("")
        
        # 详细结果
        if image_results:
            report.append("## 详细分析结果")
            report.append("")
            
            for i, img in enumerate(image_results, 1):
                report.append(f"### 图片 {i}")
                report.append(f"- **原始路径**: `{img['relative_path']}`")
                report.append(f"- **原始描述**: `{img['original_alt']}`")
                
                if img['caption_generated']:
                    report.append(f"- **生成描述**: `{img['new_alt']}`")
                    report.append(f"- **状态**: ✅ 成功")
                else:
                    report.append(f"- **最终描述**: `{img['new_alt']}`")
                    if not Path(img['image_path']).exists():
                        report.append(f"- **状态**: ❌ 图片文件不存在")
                    else:
                        report.append(f"- **状态**: ⚠️ 模型处理失败")
                report.append("")
        
        # 处理后的内容预览
        report.append("## 处理后的文档预览")
        report.append("```markdown")
        # 只显示前1000字符作为预览
        preview_content = processed_content[:1000] + "..." if len(processed_content) > 1000 else processed_content
        report.append(preview_content)
        report.append("```")
        
        return "\n".join(report)

    def analyze_image_caption(self, img_path: Path) -> Optional[str]:
        """
        调用视觉语言模型为图片生成描述
        
        Args:
            img_path: 图片文件路径
            
        Returns:
            图片描述文本，如果失败则返回None
        """
        if not self.enable_vlm or not self.vlm_client:
            return None
            
        try:
            # 读取图片并编码为 base64
            with open(img_path, "rb") as image_file:
                image_data = base64.b64encode(image_file.read()).decode('utf-8')
            
            # 获取格式化指令
            format_instructions = self.image_caption_parser.get_format_instructions()
            
            # 构造系统提示词
            image_caption_prompt = f"""请分析图片并生成一个200字以内的图片描述，使用JSON格式输出。

分析以下方面:
1. 主要内容/主题，
2. 包含的关键信息点，必须提取图片中所有可见的报错代码（Error Codes）、红字警告信息、弹窗文本以及关键的状态数值（如‘未连接’、‘Timeout’）。如果包含日志文本，请按原样转录关键行。
3. 严禁进行任何主观联想。


输出格式必须严格为:
{format_instructions}

只返回JSON，不要有其他说明文字。"""
            
            # 构造包含图片的消息
            message = HumanMessage(
                content=[
                    {
                        "type": "text",
                        "text": image_caption_prompt
                    },
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:image/jpeg;base64,{image_data}"
                        }
                    }
                ]
            )
            
            # 调用模型
            response = self.vlm_client.invoke([message])
            
            # 解析 JSON 响应
            result = self.image_caption_parser.parse(response.content)
            
            # 组合标题和描述作为 caption
            if isinstance(result, dict) and 'title' in result and 'description' in result:
                caption = f"{result['title']}: {result['description']}"
                # print(f"✅ 图片分析完成: {img_path.name} -> {caption}")
                return caption
            else:
                print(f"❌ VLM 返回格式错误: {result}")
                return None
            
        except Exception as e:
            print(f"❌ 调用 VLM 模型失败: {str(e)}")
            return None


__all__ = ['MarkdownImageProcessor']