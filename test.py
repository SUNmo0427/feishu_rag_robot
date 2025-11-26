import os
from dotenv import load_dotenv
from neo4j import GraphDatabase, basic_auth  # 确保引入 basic_auth

load_dotenv()

# 获取配置
uri = os.getenv("GRAPH_DATABASE_URL") # 或者 GRAPH_DATABASE_URL
user = os.getenv("GRAPH_DATABASE_USERNAME", "neo4j")
password = os.getenv("GRAPH_DATABASE_PASSWORD")

print(f"正在尝试连接: {uri} (用户: {user})")

if not uri or not password:
    print("❌ 错误: .env 文件中缺少 GRAPH_DATABASE_URL 或 GRAPH_DATABASE_PASSWORD")
    exit(1)

try:
    # 连接 Neo4j Aura (云端必须用 neo4j+s://)
    driver = GraphDatabase.driver(uri, auth=(user, password))
    driver.verify_connectivity()
    print("✅ 连接成功！Neo4j 配置正确，网络通畅。")
    driver.close()
except Exception as e:
    print("\n❌ 连接失败！")
    print(f"错误信息: {e}")