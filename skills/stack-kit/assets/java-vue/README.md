# 展品目录

这个样板使用合成数据，提供单模块 Spring Boot API 和 Vue 查询页面。基础制品匿名只读；数据库、身份和写入能力作为 `postgresql` 与 `identity` 两个可选切片构建。默认监听本机，配置示例见 [.env.example](.env.example)。需要 JDK 21、[Web 清单](web/package.json)中声明的 Node/npm（Node `^24.15.0 || >=26`、npm `>=11`），以及 Python 3；Maven 由随包的 Wrapper 固定到 3.10.3 并自动下载。

```bash
sh scripts/verify.sh
java -jar target/exhibit-catalog.jar
```

`verify.sh` 是本地和 CI 共用的入口：冻结安装前端依赖，运行 lint、格式、类型、组件测试和覆盖率，构建并打包，再用真实浏览器验收启动后的基础 JAR。启动后在本机 8080 端口打开页面，可查询「蓝色」或无匹配关键词。Shell 或部署进程可设置 `APP_PORT` 和 `APP_BIND_ADDRESS`。初次安装需要访问依赖仓库。

基础制品提供 `GET /api/exhibits?q=` 和 `GET /actuator/health`。查询参数最长 100 个字符，非法参数返回 `application/problem+json`；响应结构以 [OpenAPI](api/openapi.json) 为准。构建包含可复现的时间戳、`META-INF/build-info.properties`、只含提交信息的 `git.properties` 和嵌入制品的 CycloneDX SBOM `META-INF/sbom/application.cdx.json`；Lombok 不进入运行时产物。

Java 的检查入口是 `./mvnw process-sources`，同时运行 Checkstyle（含明文 HTTP 检查与 `@SuppressWarnings` 抑制）、Spring JavaFormat 和全部源码根；应用格式用 `./mvnw spring-javaformat:apply`。测试包含单元测试、`@WebMvcTest` 切片、上下文加载和 ArchUnit 包边界检查。`npm run generate:api` 从 `api/openapi.json` 生成 `web/src/generated/api.ts`，运行时用同一份 schema 校验响应。如果只想移植门禁，从 [POM](pom.xml) 和 [Checkstyle 规则](config/checkstyle/checkstyle.xml) 合并相应条目，并保留目标项目的业务、依赖和打包方式。

## 可选切片

入口支持 `--postgresql`、`--identity` 和 `--all`：

```bash
sh scripts/verify.sh --postgresql
sh scripts/verify.sh --identity
sh scripts/verify.sh --all
```

两个切片沿用 Maven profile + Spring profile 的组合，各自产出独立制品，基础制品保持匿名只读。

### PostgreSQL 与写入幂等

`--postgresql` 构建 `target/exhibit-catalog-postgresql.jar`，把目录查询换成真实 JDBC 仓储，并增加带 `Idempotency-Key` 请求头的 `POST /api/exhibits`。脚本要求本机装有 PostgreSQL 服务端工具（`pg_config`、`initdb`、`pg_ctl`、`psql`、`pg_dump`、`pg_restore`），在临时目录里启动一个只监听本机的实例，不需要事先建库。

切片内验证：

- 空库安装和旧库升级执行 [V001](postgresql/V001__create_exhibit_label.sql)、[V002](postgresql/V002__add_visibility.sql) 和 [V003](postgresql/V003__add_request_key.sql)，旧库回填保留数据，缺失回执键不会重复创建行。
- 仓储只返回 `visibility=public` 的行；写入在同一事务中由唯一约束保证同一 `Idempotency-Key` 只创建一行，重复与并发请求返回同一回执。
- 迁移脚本被篡改校验和时应用拒绝启动；失败的迁移回滚后不留下半成品表。
- 执行 `pg_dump`/`pg_restore` 恢复演练，比对恢复库与源库的迁移历史和业务行。
- 用 [PostgreSQL OpenAPI](postgresql/openapi.json) 校验 200/201/400 响应与 ProblemDetail。

手动验证时，先在 `web/` 执行 `npm ci`，再从样板根目录运行：

```bash
./mvnw -B -Ppostgresql clean verify
python3 scripts/postgresql.py
```

建立隔离的本地 PostgreSQL 库和迁移账号。参照[连接变量模板](postgresql/.env.example)，通过 shell 或运行工具注入 `APP_DB_URL`、`APP_DB_USER`、`APP_DB_PASSWORD`，保留本机监听地址。显式启用 Spring profile：

```bash
SPRING_PROFILES_ACTIVE=postgresql java -jar target/exhibit-catalog-postgresql.jar
```

初始迁移只建表；写入接口的幂等键列和约束由 V003 添加。`postgresql/verify.sql` 是可在空库独立执行的 SQL 夹具，验证两次迁移和约束后的回填结果。

### 身份与资源授权

`--identity` 构建 `target/exhibit-catalog-identity.jar`，加入 Spring Security OAuth2 Resource Server，用 HS256 合成 JWT 验证身份和按主体隔离的资源：

- `GET /api/exhibits` 和 `GET /actuator/health` 保持匿名可用。
- `/api/drafts` 需要 `Authorization: Bearer`。`GET /api/drafts` 只返回当前主体的草稿；读取其他主体的草稿按 404 ProblemDetail 返回。
- `APP_JWT_SECRET` 必须由环境注入且不少于 32 字节，缺失或过短时应用拒绝启动。真实项目应换成组织现有的 OIDC 与密钥管理。

```bash
./mvnw -B -Pidentity clean verify
python3 scripts/identity.py
```

`scripts/identity.py` 只启动本机临时进程，生成合成 JWT，验证匿名拒绝、主体隔离、过期令牌拒绝、输入校验和公开目录仍可访问。真实 OIDC、远端身份提供方和浏览器登录状态不在此切片的验证范围内。

### 环境与数据

点号环境文件仅作示例，应用不会自动读取，需由 shell 或部署工具注入。默认值只绑定 loopback。所有数据、身份和密钥均为合成或测试专用；启用哪个切片就按对应模板准备连接和密钥。向已有项目移植时，按[模板使用说明](../../references/templates.md#向现有项目移植门禁)合并配置，不要用模板锁文件覆盖目标项目的依赖关系。
