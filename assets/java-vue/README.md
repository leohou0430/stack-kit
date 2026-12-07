# 展品目录

这个合成样例提供单模块 Spring Boot API 和 Vue 查询页面。默认监听本机，配置示例见 [.env.example](.env.example)。使用 JDK 21、Maven 3.9 或兼容的新版本、[Web 清单](web/package.json)中的 Node/npm，以及 Python 3。

```bash
(cd web && npm ci && npm run check && npm run build)
mvn -B clean verify
python3 scripts/smoke.py
java -jar target/exhibit-catalog.jar
```

启动后在本机 8080 端口打开页面。可查询「蓝色」或无匹配关键词。Shell 或部署进程可设置 `APP_PORT` 和 `APP_BIND_ADDRESS`。初次安装需要访问依赖仓库。

Java 的检查入口是 `mvn validate`，应用格式用 `mvn spring-javaformat:apply`。如果只想移植门禁，从 [POM](pom.xml) 和 [Checkstyle 规则](config/checkstyle/checkstyle.xml) 合并相应条目，并保留目标项目的业务、依赖和打包方式。

## PostgreSQL 与 Flyway

有持久化需求时，先完成 Web 构建，再从模板根目录运行：

```bash
mvn -B -Ppostgresql clean verify
```

建立隔离的本地 PostgreSQL 库和迁移账号。参照[连接变量模板](postgresql/.env.example)，通过 shell 或运行工具注入 `APP_DB_URL`、`APP_DB_USER`、`APP_DB_PASSWORD`。使用实际对应的本地库和账号，保留应用的本机监听地址。显式启用 Spring profile：

```bash
SPRING_PROFILES_ACTIVE=postgresql java -jar target/exhibit-catalog-postgresql.jar
```

启动时 Flyway 执行 [V001](postgresql/V001__create_exhibit_label.sql) 和 [V002](postgresql/V002__add_visibility.sql)。检查 `flyway_schema_history` 中已成功的版本和实际表结构。验证旧库升级时，在第二个隔离库首次启动前临时设置 `SPRING_FLYWAY_TARGET=1`，写入 V001 合成数据，停止应用，取消该变量后重启并核对回填。也可使用[原始 SQL 夹具](postgresql/verify.sql)独立检查结构和回填。通过此样例确认迁移接线后，将合成表和内存查询替换为目标项目的领域模型和仓储。
