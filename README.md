# Voca Code Search

一个简单、完整的私有代码搜索服务：

- MySQL 8 保存账号和代码，使用 FULLTEXT 完成搜索。
- Redis 保存登录令牌和搜索结果缓存。
- FastAPI 提供搜索、索引、删除和健康检查 API。
- Nginx 使用域名 `search.code.voca.ljnode.com` 对外提供服务。

## 快速启动

```bash
cp .env.example .env
# 请先修改 .env 中所有密码
docker compose up --build -d
```

本地访问 `http://localhost`，线上使用前将 `search.code.voca.ljnode.com` 的 DNS A
记录指向服务器 IP。默认账号为 `admin`，密码来自 `.env` 的
`ADMIN_PASSWORD`。生产环境应在 Nginx 前配置 HTTPS。

## 使用 API

登录：

```bash
curl -X POST http://search.code.voca.ljnode.com/api/login \
  -H 'Content-Type: application/json' \
  -d '{"username":"admin","password":"ChangeMe123!"}'
```

写入或更新代码（同一仓库和路径会更新）：

```bash
curl -X PUT http://search.code.voca.ljnode.com/api/code \
  -H 'Authorization: Bearer YOUR_TOKEN' \
  -H 'Content-Type: application/json' \
  -d '{"repository":"demo","path":"src/auth.py","language":"python","content":"def authenticate(user): return user"}'
```

搜索：

```bash
curl 'http://search.code.voca.ljnode.com/api/search?q=authenticate&repository=demo' \
  -H 'Authorization: Bearer YOUR_TOKEN'
```

接口文档：`http://search.code.voca.ljnode.com/docs`。

批量索引一个本地仓库：

```bash
python3 scripts/index_repo.py /path/to/repository \
  --url http://localhost \
  --password 'YOUR_ADMIN_PASSWORD'
```

## 设计说明

搜索采用 MySQL FULLTEXT，适合轻量内部代码库，部署简单。每次写入或删除都会
递增 Redis 中的索引版本，因此旧搜索缓存会立即失效。令牌默认有效 24 小时，
搜索结果默认缓存 60 秒。
