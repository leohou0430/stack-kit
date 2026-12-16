# 随包模板与使用方式

样板全部使用合成业务；模板是样板中可按需复制或合并到目标目录的文件。独立使用本技能无需访问来源仓库，也无需安装其他 Skill。编译器、包管理器、框架和测试依赖由模板声明，通过各自公开仓库解析。

| 需要的能力 | 可复制的文件 |
|---|---|
| Java、Checkstyle、格式和测试 | [Maven POM](../assets/java-vue/pom.xml)、[Checkstyle](../assets/java-vue/config/checkstyle/checkstyle.xml)、[Spring JavaFormat](../assets/java-vue/.springjavaformatconfig)、[Lombok](../assets/java-vue/lombok.config)、[边界与切片测试](../assets/java-vue/src/test/java/example/catalog/ArchitectureTest.java) |
| 前端 lint、格式、类型和构建 | [Web 清单](../assets/java-vue/web/package.json)、[锁文件](../assets/java-vue/web/package-lock.json)、[ESLint](../assets/java-vue/web/eslint.config.js)、[Prettier](../assets/java-vue/web/.prettierrc.json)、[格式忽略规则](../assets/java-vue/web/.prettierignore)、[npm 工具链配置](../assets/java-vue/web/.npmrc)、[TypeScript](../assets/java-vue/web/tsconfig.json)、[Vite](../assets/java-vue/web/vite.config.ts)、[生成的 API 类型](../assets/java-vue/web/src/generated/api.ts) |
| 配置、CI 与交付 | [示例环境变量](../assets/java-vue/.env.example)、[忽略规则](../assets/java-vue/.gitignore)、[应用配置](../assets/java-vue/src/main/resources/application.properties)、[CI](../assets/java-vue/.github/workflows/quality.yml)、[依赖更新](../assets/java-vue/.github/dependabot.yml)、[OpenAPI](../assets/java-vue/api/openapi.json)、[验收脚本](../assets/java-vue/scripts/smoke.py)、[契约校验](../assets/java-vue/web/contract.ts)、[浏览器验收](../assets/java-vue/web/browser.ts) |
| PostgreSQL + Flyway | [Maven profile](../assets/java-vue/pom.xml)、[运行配置](../assets/java-vue/src/main/resources/application-postgresql.properties)、[连接变量模板](../assets/java-vue/postgresql/.env.example)、[初始迁移](../assets/java-vue/postgresql/V001__create_exhibit_label.sql)、[增量迁移](../assets/java-vue/postgresql/V002__add_visibility.sql)、[幂等键迁移](../assets/java-vue/postgresql/V003__add_request_key.sql)、[切片 OpenAPI](../assets/java-vue/postgresql/openapi.json)、[验收 SQL](../assets/java-vue/postgresql/verify.sql)、[运行时验收](../assets/java-vue/scripts/postgresql.py) |
| 身份与资源授权 | [身份切片变量](../assets/java-vue/identity/.env.example)、[身份切片配置](../assets/java-vue/src/identity/java/example/catalog/identity/IdentityConfiguration.java)、[运行时验收](../assets/java-vue/scripts/identity.py)、[请求头与资源隔离测试](../assets/java-vue/src/identity/test/java/example/catalog/identity/DraftControllerTest.java) |
| 记录检查结果 | [审计报告模板](../assets/audit-report.md) |

## 独立运行 Java 与 Vue 样板

复制 `assets/java-vue/` 的全部内容到新的空目录，包含点号开头的配置和 `.github/`。目标目录自带[启动说明](../assets/java-vue/README.md)。从复制后的根目录运行。需要 JDK 21、`web/package.json` 中声明的 Node/npm（当前为 Node `^24.15.0 || >=26`、npm `>=11`），以及 Python 3。Maven 由随包的 Wrapper 固定到 3.10.3 并自动下载；也可使用已安装的 Maven 3.10.x。初次安装需要能访问包仓库。

```bash
sh scripts/verify.sh
```

入口脚本依次执行冻结安装、前端门禁（lint、格式、类型检查、组件测试和覆盖率）、Maven 构建和带浏览器的制品验收。烟测在临时目录启动 JAR 并使用本机随机端口，验证 HTML 和 JavaScript 字节、健康端点、HTTP 搜索命中、空结果、400 ProblemDetail 及响应结构，并检查构建信息、SBOM 和不含构建机信息的 git 属性，退出时停止进程。

可选切片：

- `--postgresql`：构建数据库制品，在临时 PostgreSQL 实例上验证空库安装、旧库升级、真实仓储查询、幂等写入与并发重试、迁移失败回滚、恢复演练和 PostgreSQL 契约。
- `--identity`：构建身份制品，用合成 JWT 验证匿名拒绝、主体隔离、过期令牌拒绝、输入校验和公开目录仍可访问。
- `--all`：依次运行以上切片和基础制品验收。前置条件见[样板启动说明](../assets/java-vue/README.md#可选切片)。

手动查看页面时，可用 `java -jar target/exhibit-catalog.jar` 启动，在默认的本机 8080 端口打开页面，分别查询「蓝色」和无匹配关键词。使用 `./mvnw process-sources` 可单独执行 Java 格式、Checkstyle 和明文 HTTP 检查；使用 `./mvnw spring-javaformat:apply` 应用 Java 格式。`npm run generate:api` 从 `api/openapi.json` 生成前端类型，前端的 `npm run format` 只在 Web 包范围内格式化。环境变量通过本地 shell 或部署工具注入。模板的应用配置有安全的 loopback 默认值，点号环境文件仅作示例，应用不会自动读取它。基础制品只用匿名只读数据，身份、写入和数据库能力在对应切片中按需组合。

## 向现有项目移植门禁

- Maven 项目复制 Checkstyle XML，并从样板 POM 合并 Checkstyle 插件、引擎依赖及对应属性，包括扩展检查与抑制机制。保留目标 POM 的框架、打包和启动配置。使用 Spring JavaFormat 时合并其插件执行和格式文件。Lombok 的依赖、处理器及配置只供已选择 Lombok 的项目采用。用两份合成 Java 违规分别验证主源码与测试源码均触发目标规则。
- Vue 项目合并 ESLint、Prettier、TypeScript 及相应开发依赖。核对 TypeScript 包含业务、测试、Vue 模板和实际 Node 工具脚本类型。样板来自 Vite 项目，其他构建栈用自己的构建类型与配置文件。工具脚本并入现有 package.json，通过现有包管理器重新生成目标项目锁文件。模板锁文件与模板清单成对使用。API 类型由 `api/openapi.json` 生成并纳入类型检查；修改契约后运行 `npm run generate:api`。
- 可复制模块边界、配置启动、契约和切片测试的写法，用目标项目自己的包名和入口替换合成路径。ArchUnit 规则应约束真实依赖方向；不要照抄合成切片文件。
- CI 可复用质量检查的顺序和退出语义，并保留动作固定到提交哈希的写法。沿用目标项目的构建、打包与部署方式。将样板的烟测替换为目标制品的独立验收。

## PostgreSQL + Flyway 样板

需要持久化且未指定数据库时，采用 PostgreSQL + Flyway。使用随包 Java + Vue 样板时，执行 `./mvnw -B -Ppostgresql clean verify`，再用 `python3 scripts/postgresql.py` 验证运行时。在隔离数据库上，按[启动说明](../assets/java-vue/README.md#postgresql-与写入幂等)注入连接变量并运行 `target/exhibit-catalog-postgresql.jar`。基础制品可以继续按默认命令构建和启动。

Maven profile 将 Flyway 启动器、PostgreSQL 适配模块、JDBC 驱动和三份版本 SQL 打入数据库制品，并把 `src/postgresql/java` 加入源码根。运行时 Spring profile 读取显式连接变量，并在应用就绪前执行迁移。数据库制品包含真实 JDBC 仓储和幂等写入：仓储只返回 `visibility=public` 的行；写入用唯一约束和 `ON CONFLICT` 让同一 `Idempotency-Key` 只创建一行并返回回执。身份授权由 `identity` 切片单独演示，目标项目应按需求组合两个机制。

如只保留迁移示例，把 `verify.sql` 放在迁移同目录，在新建隔离库用 `psql -X --set=ON_ERROR_STOP=1 --dbname=隔离库 --file=verify.sql` 验证。脚本相对加载三份迁移并在检查后回滚。样板假定少量数据且切换期间停止旧版写入。大表回填与新旧应用并行写入需要设计并验证额外步骤。

## 身份与资源授权样板

`identity` profile 把 `src/identity/java` 加入源码根，并加入 Spring Security OAuth2 Resource Server 与测试依赖。Spring profile `identity` 要求环境提供不少于 32 字节的 `APP_JWT_SECRET`，公开目录和健康端点保持匿名，草稿接口按 JWT `sub` 隔离资源，跨主体读取返回 404 ProblemDetail。合成 JWT 由 `scripts/identity.py` 在运行时生成，不随包保存私钥或固定密钥。真实项目应换成组织 OIDC、密钥轮换和浏览器登录边界，并保留正向和拒绝路径的服务端授权测试。

## 校验和生成公共分发包

从 Skill 根目录运行 `python3 scripts/package_skill.py` 校验随包文件和 Markdown 本地引用。追加公共资源时更新[文件清单](../scripts/public-files.txt)。生成分发包时加上输出 ZIP 路径。工具按清单写入相对路径，排除本机元数据和构建产物，并扫描本机路径、私钥和访问令牌。对外发布前还要核对正文、示例和上游许可信息。
