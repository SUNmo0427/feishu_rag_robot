import json
import os
import io
from pathlib import Path
from typing import List, Dict, Optional, Tuple
from datetime import datetime
import lark_oapi as lark
from lark_oapi.api.drive.v1 import *

class ImageLocal:
    """处理图片下载和本地化操作"""
    
    def __init__(self, client: lark.Client, image_dir: Path, processed_json_dir: Path):
        self.client = client
        self.image_dir = image_dir
        self.processed_json_dir = processed_json_dir
    
    def download_image(self, token: str, filename: str) -> Optional[Path]:
        """
        使用SDK方式下载图片
        """
        try:
            # 使用SDK的下载接口
            request = DownloadMediaRequest.builder() \
                .file_token(token) \
                .build()
            
            response: DownloadMediaResponse = self.client.drive.v1.media.download(request)
            
            if not response.success():
                print(f"❌ 图片下载失败: {response.code} - {response.msg}")
                return None
            
            # 保存文件
            filepath = self.image_dir / filename
            
            # 正确处理响应内容
            if hasattr(response, 'file'):
                # 如果file属性是BytesIO对象，需要读取其内容
                if isinstance(response.file, io.BytesIO):
                    with open(filepath, 'wb') as f:
                        f.write(response.file.getvalue())
                # 如果file属性已经是bytes类型
                elif isinstance(response.file, bytes):
                    with open(filepath, 'wb') as f:
                        f.write(response.file)
                else:
                    print(f"❌ 不支持的响应文件类型: {type(response.file)}")
                    return None
                
                # 检查文件大小
                if os.path.exists(filepath) and os.path.getsize(filepath) > 0:
                    return filepath
                else:
                    print(f"❌ 下载的文件大小为0")
                    return None
            else:
                print(f"❌ 响应中没有文件内容")
                return None
                
        except Exception as e:
            print(f"❌ 图片下载异常: {e}")
            return None
    
    def extract_image_tokens_from_json(self, json_file_path: Path) -> List[str]:
        """
        从JSON文件中提取所有图片的token
        """
        print(f"🔍 从JSON文件中提取图片token: {json_file_path}")
        
        if not json_file_path.exists():
            print(f"❌ 错误: 文件不存在: {json_file_path}")
            return []
        
        try:
            with open(json_file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
        except Exception as e:
            print(f"❌ 读取JSON文件失败: {str(e)}")
            return []
        
        image_tokens = []
        
        # 遍历所有items，查找block_type为27（图片）的块
        for item in data.get('items', []):
            if item.get('block_type') == 27 and 'image' in item:
                image_data = item['image']
                if 'token' in image_data:
                    token = image_data['token']
                    image_tokens.append(token)
                    # print(f"📷 找到图片token: {token}")
        
        print(f"📊 总共找到 {len(image_tokens)} 张图片")
        return image_tokens
    
    def download_images_from_tokens(self, image_tokens: List[str]) -> Tuple[List[str], Dict]:
        """
        使用飞书API下载图片到指定目录
        返回下载文件路径与token的映射关系
        """
        if not image_tokens:
            return [], {}
        
        print(f"⬇️ 开始下载 {len(image_tokens)} 张图片...")
        
        downloaded_files = []  # 保存文件路径列表
        token_to_filepath = {}  # 映射关系：token -> 本地文件路径
        failed_tokens = []
        
        for i, token in enumerate(image_tokens, 1):
            try:
                # print(f"\n📥 正在下载第 {i}/{len(image_tokens)} 张图片 (token: {token})")
                
                # 生成文件名
                file_extension = '.jpg'  # 默认扩展名
                filename = f"image_{i:02d}_{token}{file_extension}"
                
                # 使用SDK方式下载图片
                filepath = self.download_image(token, filename)
                
                if filepath:
                    downloaded_files.append(str(filepath))
                    token_to_filepath[token] = str(filepath)
                    file_size = os.path.getsize(filepath)
                    # print(f"✅ 成功下载: {filename} ({file_size} bytes)")
                else:
                    error_msg = "图片下载失败"
                    print(f"❌ {error_msg}")
                    failed_tokens.append((token, error_msg))
                    
            except Exception as e:
                error_msg = f"处理图片时出错: {str(e)}"
                print(f"❌ {error_msg}")
                failed_tokens.append((token, error_msg))
        
        # 生成下载报告
        self._generate_download_report(downloaded_files, failed_tokens)
        
        return downloaded_files, token_to_filepath
    
    def replace_tokens_with_local_paths(self, json_file_path: Path, token_to_filepath: Dict) -> Optional[Path]:
        """
        将JSON文件中的图片token替换为本地文件路径
        
        Args:
            json_file_path: 原始JSON文件路径
            token_to_filepath: token到本地文件路径的映射字典
            
        Returns:
            处理后的文件路径，失败返回None
        """
        if not json_file_path.exists():
            print(f"❌ 错误: JSON文件不存在: {json_file_path}")
            return None
        
        try:
            # 读取原始JSON文件
            with open(json_file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            # 统计替换数量
            replace_count = 0
            
            # 遍历所有items，替换图片token为本地路径
            for item in data.get('items', []):
                if item.get('block_type') == 27 and 'image' in item:
                    image_data = item['image']
                    if 'token' in image_data:
                        token = image_data['token']
                        if token in token_to_filepath:
                            # 保存原始token信息
                            if 'original_token' not in image_data:
                                image_data['original_token'] = token
                            
                            # 替换为本地路径（相对路径）
                            local_path = token_to_filepath[token]
                            # 只保存文件名，因为图片文件夹与markdown文件同级
                            filename = Path(local_path).name
                            image_data['local_path'] = f"image/{filename}"  # 相对路径
                            image_data['token'] = f"file://{local_path}"  # 使用file协议表示本地文件
                            
                            replace_count += 1
                            # print(f"🔄 替换token: {token} -> image/{filename}")
            
            # 确定输出文件路径
            output_filename = f"{json_file_path.stem}_with_local_images{json_file_path.suffix}"
            output_path = self.processed_json_dir / output_filename
            
            # 保存修改后的JSON文件
            with open(output_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            
            print(f"✅ 成功替换 {replace_count} 个图片token为本地路径")
            print(f"💾 修改后的文件保存到: {output_path}")
            return output_path
            
        except Exception as e:
            print(f"❌ 替换token失败: {str(e)}")
            return None
    
    def _generate_download_report(self, downloaded_files: List[str], failed_tokens: List[Tuple[str, str]]):
        """生成下载报告"""
        report_path = self.image_dir / "download_report.txt"
        
        with open(report_path, 'w', encoding='utf-8') as f:
            f.write("图片下载报告\n")
            f.write("=" * 50 + "\n")
            f.write(f"下载时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write(f"下载目录: {self.image_dir}\n")
            f.write(f"成功下载: {len(downloaded_files)} 张\n")
            f.write(f"下载失败: {len(failed_tokens)} 张\n")
            f.write("\n")
            
            f.write("成功下载的文件:\n")
            f.write("-" * 30 + "\n")
            for filepath in downloaded_files:
                f.write(f"{filepath}\n")
            
            f.write("\n下载失败的文件:\n")
            f.write("-" * 30 + "\n")
            for token, error in failed_tokens:
                f.write(f"Token: {token} - 错误: {error}\n")
        
        print(f"📊 下载报告已保存到: {report_path}")


__all__ = ['ImageLocal']