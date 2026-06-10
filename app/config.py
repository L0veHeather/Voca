import os


class Settings:
    app_name = "Voca Code Search"
    domain = os.getenv("APP_DOMAIN", "search.code.voca.ljnode.com")
    mysql_url = os.getenv(
        "MYSQL_URL",
        "mysql+pymysql://voca:voca_password@mysql:3306/voca?charset=utf8mb4",
    )
    redis_url = os.getenv("REDIS_URL", "redis://:redis_password@redis:6379/0")
    admin_username = os.getenv("ADMIN_USERNAME", "admin")
    admin_password = os.getenv("ADMIN_PASSWORD", "ChangeMe123!")
    token_ttl_seconds = int(os.getenv("TOKEN_TTL_SECONDS", "86400"))
    search_cache_seconds = int(os.getenv("SEARCH_CACHE_SECONDS", "60"))


settings = Settings()
