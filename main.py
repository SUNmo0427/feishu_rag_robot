import os
import asyncio
import logging
import sys
from pathlib import Path
from dotenv import load_dotenv

import cognee
from cognee.api.client import app as cognee_app
from fastapi.middleware.cors import CORSMiddleware
import chromadb

# 引入 LangChain 的 Markdown 切分工具
from langchain_text_splitters import MarkdownHeaderTextSplitter

from config import Config
from feishu_doc_processor import FeishuDocumentProcessor
# 导入图片分析处理器
from image_vlm import MarkdownImageProcessor

# 日志配置
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("AutoOpsGraph")

load_dotenv()

# ==========================================
# 1. 配置 Cognee 环境
# ==========================================
def configure_cognee():
    required_keys = ["LLM_API_KEY", "LLM_ENDPOINT", "LLM_API_VERSION", "LLM_MODEL"]
    for key in required_keys:
        if not os.getenv(key):
            logger.warning(f"⚠️ 环境变量 {key} 未设置")

    os.environ["LLM_PROVIDER"] = "azure"
    os.environ["LLM_API_BASE"] = os.getenv("LLM_ENDPOINT")
    os.environ["AZURE_OPENAI_API_KEY"] = os.getenv("LLM_API_KEY")
    os.environ["AZURE_OPENAI_ENDPOINT"] = os.getenv("LLM_ENDPOINT")
    os.environ["OPENAI_API_VERSION"] = os.getenv("LLM_API_VERSION")
    
    os.environ["EMBEDDING_PROVIDER"] = "azure"
    os.environ["EMBEDDING_API_BASE"] = os.getenv("EMBEDDING_ENDPOINT")
    os.environ["AZURE_OPENAI_EMBEDDING_API_KEY"] = os.getenv("EMBEDDING_API_KEY")

    # Neo4j 配置
    os.environ["GRAPH_DATABASE_PROVIDER"] = "neo4j"
    os.environ["GRAPH_DATABASE_URL"] = "bolt://localhost:7687"
    os.environ["GRAPH_DATABASE_USERNAME"] = "neo4j"
    os.environ["GRAPH_DATABASE_PASSWORD"] = "password"

async def setup_db():
    path = os.getenv("CHROMADB_PATH", "./data/chroma_db")
    os.makedirs(path, exist_ok=True)
    return chromadb.PersistentClient(path=path)

# ==========================================
# 2. 工具函数：切分与输入解析
# ==========================================
def chunk_markdown_content(markdown_text: str) -> list[str]:
    """基于标题切分 Markdown"""
    headers_to_split_on = [("#", "Header 1")]
    markdown_splitter = MarkdownHeaderTextSplitter(
        headers_to_split_on=headers_to_split_on,
        strip_headers=False 
    )
    docs = markdown_splitter.split_text(markdown_text)
    chunks = [doc.page_content for doc in docs if len(doc.page_content.strip()) > 10]
    return chunks

def parse_input_command(user_input: str):
    """
    智能解析用户输入，判断是图片、文本还是组合。
    返回: (image_path, text_query)
    """
    parts = user_input.strip().split(maxsplit=1)
    if not parts:
        return None, None
    
    first_token = parts[0]
    # 检查第一个词是否为存在的图片文件
    if os.path.isfile(first_token) and first_token.lower().endswith(('.jpg', '.jpeg', '.png', '.gif', '.bmp')):
        image_path = first_token
        text_query = parts[1] if len(parts) > 1 else None
        return image_path, text_query
    
    # 否则全是文本
    return None, user_input

# ==========================================
# 3. 核心查询逻辑 (复用且封装)
# ==========================================
async def perform_query(query_text: str, query_type: str = "text"):
    if not query_text or not query_text.strip():
        logger.warning("⚠️ 查询内容为空")
        return False
    
    logger.info(f"🔍 正在搜索 ({get_query_type_name(query_type)})...")
    try:
        results = await cognee.search(query_text)
        print(f"\n{'='*20} 🤖 回答 ({get_query_type_name(query_type)}) {'='*20}")
        if results:
            for i, res in enumerate(results, 1):
                print(f"[{i}] {res}")
        else:
            print("❌ 未找到相关答案，请尝试更换关键词。")
        print(f"{'='*50}\n")
        return True
    except Exception as e:
        logger.error(f"❌ 查询出错: {str(e)}")
        return False

def get_query_type_name(query_type: str) -> str:
    return {"text": "文字", "image": "图片", "image_text": "图片+文字"}.get(query_type, "未知")

async def analyze_image_and_query(image_path: str, additional_text: str = None):
    try:
        if not os.path.exists(image_path):
            logger.error("❌ 图片路径不存在")
            return
            
        logger.info(f"🖼️  正在分析图片语义: {image_path}")
        image_processor = MarkdownImageProcessor(enable_vlm=True)
        description = image_processor.analyze_image_caption(Path(image_path))
        
        if not description:
            logger.error("❌ 图片分析失败")
            return

        logger.info(f"✅ 图片语义: {description[:50]}...")
        
        if additional_text:
            query_text = f"图片现象: {description}\n用户问题: {additional_text}"
            await perform_query(query_text, "image_text")
        else:
            await perform_query(description, "image")
            
    except Exception as e:
        logger.error(f"❌ 图片处理流程出错: {e}")

# ==========================================
# 4. 初始化流程 (只运行一次)
# ==========================================
async def initialize_knowledge_graph():
    """初始化图谱：下载文档、切分、Cognify"""
    logger.info("🚀 系统正在初始化，请稍候...")
    configure_cognee()
    await setup_db()

    doc_id = os.getenv("FEISHU_DOC_ID")
    if not doc_id:
        logger.error("❌ 缺少 FEISHU_DOC_ID")
        return False

    md_file = Config.MD_DIR / f"{doc_id}.md"
    
    # 检查是否需要重新处理文档 (可选: 可以加个 force_update 参数)
    if not md_file.exists():
        logger.info("📄 从飞书拉取文档...")
        processor = FeishuDocumentProcessor(
            app_id=os.getenv("FEISHU_APP_ID"),
            app_secret=os.getenv("FEISHU_APP_SECRET"),
            enable_vlm=True 
        )
        if not processor.process_document_with_images(doc_id):
            return False

    with open(md_file, "r", encoding="utf-8") as f:
        content = f.read()

    logger.info("✂️  智能切分文档...")
    chunks = chunk_markdown_content(content)
    
    logger.info("🧠 注入 Cognee 知识库 (可能会花费一些时间)...")
    await cognee.prune.prune_data()
    await cognee.prune.prune_system(metadata=True)

    for chunk in chunks:
        await cognee.add(chunk)

    logger.info("🔍 构建知识图谱 (Neo4j)...")
    try:
        await cognee.cognify()
    except Exception as e:
        logger.error(f"图谱构建警告: {e}") # 允许继续运行，可能只是部分失败

    logger.info("✅ 初始化完成！服务已就绪。")
    return True

# ==========================================
# 5. 交互式主循环
# ==========================================
async def start_interactive_session():
    print("\n" + "*"*50)
    print("🤖 运维知识问答系统已启动 (Interactive Mode)")
    print("💡 使用提示:")
    print("   1. 输入文本直接提问 (如: Hviz怎么重启)")
    print("   2. 输入图片路径分析 (如: ./error.png)")
    print("   3. 图片+文本组合 (如: ./error.png 这个报错怎么修)")
    print("👉 输入 'q', 'quit' 或 'exit' 退出程序")
    print("*"*50 + "\n")

    # 使用 asyncio.get_event_loop().run_in_executor 来处理 input() 
    # 虽然在简单脚本中直接 input() 也没问题，但为了好习惯我们直接写个 loop
    while True:
        try:
            # 这里的 input 是阻塞的，但在 CLI 工具中通常可以接受
            # 如果需要完全非阻塞，可以使用 aioconsole
            user_input = input("🗣️  请输入问题 >>> ").strip()

            if user_input.lower() in ['q', 'quit', 'exit']:
                logger.info("👋 正在退出...")
                break
            
            if not user_input:
                continue

            # 解析输入
            img_path, text_content = parse_input_command(user_input)

            if img_path and text_content:
                # 模式3: 图片 + 文字
                await analyze_image_and_query(img_path, text_content)
            elif img_path:
                # 模式2: 纯图片
                await analyze_image_and_query(img_path)
            else:
                # 模式1: 纯文字
                await perform_query(text_content, "text")

        except KeyboardInterrupt:
            logger.info("\n👋 用户强制中断")
            break
        except Exception as e:
            logger.error(f"未知错误: {e}")

async def main():
    """主异步函数，在单个事件循环中执行所有操作"""
    try:
        # 1. 先初始化
        init_success = await initialize_knowledge_graph()
        
        # 2. 如果初始化成功，进入交互循环
        if init_success:
            await start_interactive_session()
        else:
            logger.error("❌ 初始化失败，程序退出")
    except KeyboardInterrupt:
        logger.info("👋 程序被用户中断")
    except Exception as e:
        logger.error(f"❌ 程序运行出错: {str(e)}")
        import traceback
        traceback.print_exc()

# ==========================================
# 6. 程序入口
# ==========================================
if __name__ == "__main__":
    # 只调用一次asyncio.run()，避免事件循环被关闭的问题
    asyncio.run(main())