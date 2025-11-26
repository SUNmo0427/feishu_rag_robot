import sys
import os
import json
from pathlib import Path
from typing import Dict
import lark_oapi as lark

from config import Config
from block_request import BlockRequest
from image_local import ImageLocal
from to_markdown import FeishuBlockToMarkdown
from image_vlm import MarkdownImageProcessor

class FeishuDocumentProcessor:
    def __init__(self, app_id: str, app_secret: str, enable_vlm: bool = False):
        self.client = lark.Client.builder() \
            .app_id(app_id) \
            .app_secret(app_secret) \
            .log_level(lark.LogLevel.ERROR) \
            .build()
        
        self.enable_vlm = enable_vlm
        self.md_dir = Config.MD_DIR
        self.image_dir = Config.IMAGE_DIR
        self.json_dir = Config.JSON_DIR
        self.processed_json_dir = Config.PROCESSED_JSON_DIR
        
        self.block_request = BlockRequest(self.client)
        self.image_local = ImageLocal(self.client, self.image_dir, self.processed_json_dir)

    def process_document_with_images(self, document_id: str, download_images: bool = True, process_with_vlm: bool = None) -> bool:
        use_vlm = process_with_vlm if process_with_vlm is not None else self.enable_vlm
        print(f"🚀 处理文档: {document_id}")
        
        # 1. 获取
        blocks_data = self.block_request.get_document_blocks(document_id)
        if not blocks_data: return False
        
        # 2. 保存原始JSON
        json_path = self.block_request.save_json(self.json_dir, document_id, blocks_data)
        
        # 3. 下载图片
        if download_images:
            tokens = self.image_local.extract_image_tokens_from_json(json_path)
            if tokens:
                _, token_map = self.image_local.download_images_from_tokens(tokens)
                json_path = self.image_local.replace_tokens_with_local_paths(json_path, token_map)
                with open(json_path, 'r', encoding='utf-8') as f:
                    blocks_data = json.load(f)

        # 4. 转 Markdown
        converter = FeishuBlockToMarkdown(self.image_dir, self.md_dir)
        md_content = converter.convert_blocks_to_markdown(blocks_data)
        
        # 5. VLM 增强
        if use_vlm:
            vlm = MarkdownImageProcessor(enable_vlm=True)
            md_content = vlm.process_markdown_content(md_content, self.md_dir)
        
        # 6. 保存
        save_path = self.md_dir / f"{document_id}.md"
        with open(save_path, 'w', encoding='utf-8') as f:
            f.write(md_content)
            
        print(f"✅ 完成，文件已保存: {save_path}")
        return True