# 随包模板与使用方式

模板全部使用合成业务，在目标目录按需复制或合并。独立使用本技能无需访问来源仓库，也无需安装其他 Skill。编译器、包管理器、框架和测试依赖由模板声明，通过各自公开仓库解析。

| 需要的能力 | 可复制的文件 |
|---|---|
| Java、Checkstyle、格式和测试 | [Maven POM](../assets/java-vue/pom.xml)、[Checkstyle](../assets/java-vue/config/checkstyle/checkstyle.xml)、[Spring JavaFormat](../assets/java-vue/.springjavaformatconfig)、[Lombok](../assets/java-vue/lombok.config) |
| 前端 lint、格式、类型和构建 | [Web 清单](../assets/java-vue/web/package.json)、[锁文件](../assets/java-vue/web/package-lock.json)、[ESLint](../assets/java-vue/web/eslint.config.js)、[Prettier](../assets/java-vue/web/.prettierrc.json)、[格式忽略规则](../assets/java-vue/web/.prettierignore)、[npm 工具链配置](../assets/java-vue/web/.npmrc)、[TypeScript](../assets/java-vue/web/tsconfig.json)、[Vite](../assets/java-vue/web/vite.config.ts) |
| 配置、CI 与交付 | [示例环境变量](../assets/java-vue/.env.example)、[忽略规则](../assets/java-vue/.gitignore)、[应用配置](../assets/java-vue/src/main/resources/application.properties)、[CI](../assets/java-vue/.github/workflows/quality.yml)、[OpenAPI](../assets/java-vue/api/openapi.json)、[验收脚本](../assets/java-vue/scripts/smoke.py) |
| PostgreSQL + Flyway | [Maven profile](../assets/java-vue/pom.xml)、[运行配置](../assets/java-vue/src/main/resources/application-postgresql.properties)、[连接变量模板](../assets/java-vue/postgresql/.env.example)、[初始迁移](../assets/java-vue/postgresql/V001__create_exhibit_label.sql)、[增量迁移](../assets/java-vue/postgresql/V002__add_visibility.sql)及[验收 SQL](../assets/java-vue/postgresql/verify.sql) |
| 记录检查结果 | [审计报告样板](../assets/audit-report.md) |

## 独立运行 Java 与 Vue 样板

复制 `assets/java-vue/` 的全部内容到新的空目录，包含点号开头的配置和 `.github/`。目标目录自带[启动说明](../assets/java-vue/README.md)。从复制后的根目录运行。需要 JDK 21、Maven 3.9 或兼容的新版本、`web/package.json` 中声明的 Node/npm，以及 Python 3。初次安装需要能访问包仓库。

```bash
(cd web && npm ci && npm run check && npm run build)
mvn -B clean verify
python3 scripts/smoke.py
```

正式打包要求 Web 构建存在，制品内含 Web 静态资源。脚本在临时目录启动 JAR 并使用本机随机端口，验证 HTML 和 JavaScript 字节、HTTP 搜索命中、空结果及响应结构，退出时停止进程。需要实际浏览器检查时，可用 `java -jar target/exhibit-catalog.jar` 启动，在默认的本机 8080 端口打开页面，分别查询「蓝色」和无匹配关键词。

使用 `mvn validate` 可单独执行 Java 格式与 Checkstyle。使用 `mvn spring-javaformat:apply` 应用 Java 格式。前端的 `npm run format` 只在 Web 包范围内格式化。环境变量通过本地 shell 或部署工具注入。模板的应用配置有安全的 loopback 默认值，点号环境文件仅作示例，应用不会自动读取它。示例只用匿名只读数据，登录、数据库和外部服务由目标项目按需选择。

## 向现有项目移植门禁

- Maven 项目复制 Checkstyle XML，并从示例 POM 合并 Checkstyle 插件、引擎依赖及对应属性。保留目标 POM 的框架、打包和启动配置。使用 Spring JavaFormat 时合并其插件执行和格式文件。Lombok 的依赖、处理器及配置只供已选择 Lombok 的项目采用。用两份合成 Java 违规分别验证主源码与测试源码均触发目标规则。
- Vue 项目合并 ESLint、Prettier、TypeScript 及相应开发依赖。核对 TypeScript 包含业务、测试、Vue 模板和实际构建工具类型。示例来自 Vite 项目，其他构建栈用自己的构建类型与配置文件。工具脚本并入现有 package.json，通过现有包管理器重新生成目标项目锁文件。模板锁文件与模板清单成对使用。
- CI 可复用质量检查的顺序和退出语义。沿用目标项目的构建、打包与部署方式。将示例的烟测替换为目标制品的独立验收。

## PostgreSQL + Flyway 样板

需要持久化且未指定数据库时，采用 PostgreSQL + Flyway。使用随包 Java + Vue 模板时，完成 Web 静态构建后执行 `mvn -B -Ppostgresql clean verify`。在隔离数据库上，按[启动说明](../assets/java-vue/README.md#postgresql-与-flyway)注入连接变量并运行 `target/exhibit-catalog-postgresql.jar`。基础制品可以继续按默认命令构建和启动。

Maven profile 将 Flyway 启动器、PostgreSQL 适配模块、JDBC 驱动和两份版本 SQL 打入数据库制品。运行时 Spring profile 读取显式连接变量，并在应用就绪前执行迁移。数据库制品用于验证迁移接线。合成目录查询仍使用内存数据，目标项目需实现自己的仓储和写入流程。

如只保留迁移示例，把 [三份 SQL](../assets/java-vue/postgresql/verify.sql) 放在同一目录，在新建隔离库用 `psql -X --set=ON_ERROR_STOP=1 --dbname=隔离库 --file=verify.sql` 验证。脚本相对加载两份迁移并在检查后回滚。样例假定少量数据且切换期间停止旧版写入。大表回填与新旧应用并行写入需要设计并验证额外步骤。

## 校验和生成公共分发包

从 Skill 根目录运行 `python3 scripts/package_skill.py` 校验随包文件和 Markdown 本地引用。追加公共资源时更新[文件清单](../scripts/public-files.txt)。生成分发包时加上输出 ZIP 路径。工具按清单写入相对路径，排除本机元数据和构建产物。对外发布前还要核对正文、示例和上游许可信息。
