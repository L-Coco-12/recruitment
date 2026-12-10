"""用户级模型凭据：加密存储、掩码与优先级解析。"""

import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken
from flask import current_app, has_app_context

import config

DDL = """
CREATE TABLE IF NOT EXISTS user_agent_settings (
  user_id INT PRIMARY KEY,
  api_key_encrypted TEXT NOT NULL,
  base_url VARCHAR(255) NOT NULL,
  model VARCHAR(100) NOT NULL,
  updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
"""


def ensure_table(conn):
    """幂等创建用户凭据表（由 init-db 调用）。"""
    with conn.cursor() as cur:
        cur.execute(DDL)


def _fernet(secret=None):
    """由应用会话密钥派生对称加密密钥；密钥变化会使旧凭据不可解密。"""
    if secret is None:
        secret = (
            current_app.config["SECRET_KEY"]
            if has_app_context()
            else config.SECRET_KEY
        )
    digest = hashlib.sha256(secret.encode("utf-8")).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def mask_api_key(api_key):
    """只回显尾号，避免完整 Key 进入页面。"""
    key = (api_key or "").strip()
    if not key:
        return ""
    return "****" + key[-4:] if len(key) > 4 else "****"


def save_user_agent_config(conn, user_id, api_key, base_url, model):
    token = _fernet().encrypt(api_key.strip().encode("utf-8")).decode("ascii")
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO user_agent_settings (user_id, api_key_encrypted, base_url, model) "
            "VALUES (%s, %s, %s, %s) "
            "ON DUPLICATE KEY UPDATE "
            "api_key_encrypted=VALUES(api_key_encrypted), "
            "base_url=VALUES(base_url), "
            "model=VALUES(model)",
            (user_id, token, base_url.strip(), model.strip()),
        )
    conn.commit()


def get_user_agent_config(conn, user_id):
    """读取并解密用户凭据；不存在或无法解密时返回 None。"""
    if not user_id:
        return None
    with conn.cursor() as cur:
        cur.execute(
            "SELECT api_key_encrypted, base_url, model "
            "FROM user_agent_settings WHERE user_id=%s",
            (user_id,),
        )
        row = cur.fetchone()
    if not row:
        return None
    try:
        api_key = _fernet().decrypt(row[0].encode("ascii")).decode("utf-8")
    except (InvalidToken, ValueError):
        return None
    api_key = api_key.strip()
    if not api_key:
        return None
    return {
        "api_key": api_key,
        "base_url": row[1],
        "model": row[2],
        "enabled": True,
    }


def clear_user_agent_config(conn, user_id):
    with conn.cursor() as cur:
        cur.execute("DELETE FROM user_agent_settings WHERE user_id=%s", (user_id,))
    conn.commit()


def resolve_user_agent_config(conn, user_id, server_config):
    """用户 Key 优先；没有可用用户 Key 时回退服务端配置。"""
    user_config = get_user_agent_config(conn, user_id)
    if user_config and user_config.get("enabled"):
        return user_config
    return server_config
