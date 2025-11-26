import json
from pathlib import Path
from typing import Dict, Optional
import lark_oapi as lark
from lark_oapi.api.docx.v1 import *

class BlockRequest:
    """处理飞书文档块相关的请求操作"""
    
    def __init__(self, client: lark.Client):
        self.client = client
    
    def get_document_blocks(self, document_id: str) -> Optional[Dict]:
        """
        获取文档块数据
        
        Args:
            document_id: 飞书文档ID
            
        Returns:
            文档块数据字典，失败返回None
        """
        print(f"📄 获取文档块: {document_id}")
        
        try:
            request = ListDocumentBlockRequest.builder() \
                .document_id(document_id) \
                .page_size(500) \
                .document_revision_id(-1) \
                .build()
            
            # 直接使用客户端请求，不需要手动设置访问令牌
            response: ListDocumentBlockResponse = self.client.docx.v1.document_block.list(request)
            
            if not response.success():
                print(f"❌ 获取文档块失败: {response.code} - {response.msg}")
                return None
            
            # 使用原始响应内容构建字典
            raw_data = json.loads(response.raw.content)
            return raw_data.get("data", None)
        
        except Exception as e:
            print(f"❌ 获取文档块异常: {e}")
            return None
    
    def save_json(self, json_dir: Path, document_id: str, blocks_data: Dict) -> Path:
        """
        保存JSON数据到文件
        
        Args:
            json_dir: JSON目录
            document_id: 文档ID（用于文件名）
            blocks_data: 文档块数据
            
        Returns:
            保存的文件路径
        """
        filename = f"{document_id}_blocks.json"
        filepath = json_dir / filename
        
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(blocks_data, f, ensure_ascii=False, indent=2)
        
        print(f"💾 JSON文件已保存: {filepath}")
        return filepath


__all__ = ['BlockRequest']