import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

class Config:
    # 基础路径
    BASE_DIR = Path(os.path.dirname(os.path.abspath(__file__)))
    DATA_DIR = BASE_DIR / "data"
    
    # 飞书数据存储路径
    MD_DIR = DATA_DIR
    IMAGE_DIR = DATA_DIR / "images"
    JSON_DIR = DATA_DIR / "json_raw"
    PROCESSED_JSON_DIR = DATA_DIR / "json_processed"

    # 确保目录存在
    for p in [MD_DIR, IMAGE_DIR, JSON_DIR, PROCESSED_JSON_DIR]:
        p.mkdir(parents=True, exist_ok=True)