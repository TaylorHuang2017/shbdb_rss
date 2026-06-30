"""
Azure Blob Storage 上传脚本

将生成的RSS文件上传到Azure Blob Storage对象存储。
通过环境变量获取连接信息，适配GitHub Actions CI/CD流程。
"""

import os
import sys
from pathlib import Path

from azure.storage.blob import BlobServiceClient, ContentSettings

# 文件路径
BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"
RSS_FILE = DATA_DIR / "shbdb_focus.rss"


def get_blob_service_client() -> BlobServiceClient:
    """
    从环境变量创建Blob服务客户端。

    支持两种认证方式（优先级从高到低）：
    1. AZURE_STORAGE_CONNECTION_STRING: 完整连接字符串
    2. AZURE_STORAGE_ACCOUNT + AZURE_STORAGE_KEY: 账号和密钥

    Returns:
        BlobServiceClient实例

    Raises:
        ValueError: 未配置任何认证信息时抛出异常
    """
    connection_string = os.environ.get("AZURE_STORAGE_CONNECTION_STRING", "")
    if connection_string:
        return BlobServiceClient.from_connection_string(connection_string)

    account_name = os.environ.get("AZURE_STORAGE_ACCOUNT", "")
    account_key = os.environ.get("AZURE_STORAGE_KEY", "")
    if account_name and account_key:
        account_url = f"https://{account_name}.blob.core.windows.net"
        return BlobServiceClient(
            account_url=account_url,
            credential=account_key,
        )

    raise ValueError(
        "未配置Azure Storage认证信息。"
        "请设置 AZURE_STORAGE_CONNECTION_STRING 或 "
        "AZURE_STORAGE_ACCOUNT + AZURE_STORAGE_KEY 环境变量。"
    )


def upload_rss_to_blob() -> str:
    """
    上传RSS文件到Azure Blob Storage。

    配置项（通过环境变量）：
    - AZURE_CONTAINER_NAME: 容器名称（默认: rss）
    - AZURE_BLOB_NAME: Blob名称（默认: shbdb_focus.rss）

    Returns:
        上传后的Blob URL

    Raises:
        FileNotFoundError: RSS文件不存在时抛出异常
        ValueError: 认证信息未配置时抛出异常
    """
    if not RSS_FILE.exists():
        raise FileNotFoundError(f"RSS文件不存在: {RSS_FILE}")

    container_name = os.environ.get("AZURE_CONTAINER_NAME", "rss")
    blob_name = os.environ.get("AZURE_BLOB_NAME", "shbdb_focus.rss")

    client = get_blob_service_client()
    blob_client = client.get_blob_client(container=container_name, blob=blob_name)

    # 上传文件，设置Content-Type为application/rss+xml
    with open(RSS_FILE, "rb") as f:
        blob_client.upload_blob(
            f,
            overwrite=True,
            content_settings=ContentSettings(
                content_type="application/rss+xml; charset=utf-8"
            ),
        )

    blob_url = blob_client.url
    print(f"上传成功: {blob_url}")
    return blob_url


def main():
    """主函数：执行上传流程。"""
    print("开始上传RSS文件到Azure Blob Storage...")

    try:
        url = upload_rss_to_blob()
        print(f"RSS feed URL: {url}")
    except FileNotFoundError as e:
        print(f"错误: {e}")
        sys.exit(1)
    except ValueError as e:
        print(f"配置错误: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"上传失败: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
