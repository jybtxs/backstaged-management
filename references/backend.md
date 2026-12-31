# 后台实现约定

依据 [master 的 84da092 快照](https://github.com/jybtx/backstaged-management/tree/84da0920984f757de242cecfc439ae8c15a8554c)。下文给出可独立使用的实现规则。新建项目采用文中的改进，兼容旧库时用字段、路由和响应适配层保留既有契约，明确说明差异。

## 从仓库映射到目标语言

| 仓库位置 | 应保留的行为 |
| --- | --- |
| `config/backstaged.php`、`routes/backstaged.php`、`src/Console/stubs/route.stub` | 后台前缀、独立 admin 身份域、可配置登录字段、公开登录、受保护的首页和资源路由。首页在安装时另外注册。 |
| `src/Http/Controllers`、`src/Requests` | 控制器处理输入输出，创建和更新分别校验，只传递允许写入的字段。 |
| `src/Services`、`src/Repositories/Eloquent`、`src/Models` | 服务负责用例、事务和约束，仓储或框架查询层负责读写，模型表达关系。 |
| `database/migrations`、`src/Console/Seeds` | 四表、菜单与角色初始数据。用户指定已有数据库时先建立映射。 |
| `src/Http/Middleware/AuthAdminMiddleware.php`、`src/Helps/helpers.php`、`src/Services/SiderBarService.php` | 服务端鉴权、按钮判断和角色侧栏使用同一授权规则。 |

优先保留调用者的框架。需要代选时，可用下列对应方式组织代码。其他语言按相同职责映射。

| 栈示例 | 入口与校验 | 服务与数据访问 | 权限与页面 |
| --- | --- | --- | --- |
| PHP / Laravel | Controller、FormRequest | Service、Eloquent | Guard、Middleware、Blade |
| Java / Spring Boot | MVC、DTO 校验 | Service、Repository 或 Mapper | Spring Security、Thymeleaf |
| Go / Gin | Handler、绑定与校验 | Service、Repository、SQL 或 ORM | 中间件、html/template |
| Python / Django | View、Form 或 Serializer | 服务函数、QuerySet | 自定义权限检查、Django Templates |
| TypeScript / NestJS | Controller、DTO、Pipe | Provider、项目 ORM | Guard、视图引擎或独立前端 |
| C# / ASP.NET Core | Controller、输入模型 | 应用服务、EF Core | Policy、Razor |

## 按确认的运行环境配置项目

根据[第二轮确认](../SKILL.md)落实配置。示例配置只保留非敏感参数和密钥占位符。所选服务在本机不可用时，仍交付目标配置并说明哪些检查未完成。未经确认不更换数据库、缓存或 Web 服务器。

| 选择 | 实现与验证 |
| --- | --- |
| 数据库 | 将 pgsql、Postgres 识别为 PostgreSQL。按所选数据库配置驱动、连接参数与迁移，使用同类型的隔离测试库验证初始化、读写和事务。 |
| 缓存 | 配置相应客户端、存储和应用独立的键前缀，验证写入、读取、失效和受控清理。关闭业务缓存时跳过其读写，不注册无效的清理入口和权限。保留会话、验证码及登录限流所需的存储。 |
| Web 服务器 | 按所选服务交付站点配置或启动命令，匹配项目的公开目录、应用进程或反向代理、后台前缀和静态资源。验证配置语法、登录页、资源和受保护路由。 |
| 初始管理员 | 将确认的登录名用于首次初始化，按下文约定设置密码。在隔离环境验证首次登录和重复初始化。 |

## 表和业务约束

| 数据 | 仓库关键字段 | 新实现的处理 |
| --- | --- | --- |
| `admins` | `id, username, name, email, role_id, is_ban, telphone, password, avatar, remember_token` | 默认一人一个角色。账号唯一，角色外键类型与主键一致。兼容旧拼写 `telphone`，新库电话可用字符串。密码和令牌仅内部使用。 |
| `roles` | `id, name, description` | 管理员与角色联查，分页显示。拒绝删除仍被引用的角色，或先按明确指令迁移成员。 |
| `menus` | `id, pid, name, icon, controller, url, active, description, sort, active_model` | 根节点旧值为 0，分组可没有跳转地址。父节点必须存在，禁止自指和环。`active` 是高亮匹配规则，`active_model` 是可授权动作的名称和值数组。 |
| `permissions` | `role_id, menu_id, authority` | `authority` 是该角色在单个菜单下选中的动作值数组。新库对角色和菜单建联合唯一约束，删除关联项时清理授权。旧库两个数组用 JSON 文本存储。 |

- **身份**　实现可刷新的验证码、登录限流和统一失败提示。`is_ban=1` 拒绝登录并使已登录身份失效。浏览器默认独立会话，登录成功轮换会话标识，退出用 POST 并注销。Cookie 认证的写请求启用框架 CSRF 防护。遵循已有身份提供方和认证方式。
- **管理员**　按 ID 倒序分页，显示角色、状态与头像。新建使用框架密码哈希，编辑留空保留原哈希。校验头像格式、内容和大小，存储键由服务端生成，替换成功后再清理属于该记录的旧文件。分配角色前校验操作者可授范围。
- **角色**　按菜单树展示动作复选框，回显已选值。完整保存时在同一事务中同步角色与全部授权，显式空集合清空权限，部分更新省略权限字段则保留。防止自助提权、越级授权，以及删改最后一个可用的最高权限管理员或其角色导致无人可管理。保留超级管理员删除保护，用角色标识判断。
- **菜单**　可新增、修改、排序、管理图标与动作。沿用原删除行为时将直接子项提升到根，在事务内移除关联授权，保留子项自身授权。删动作时同步撤销旧授权。菜单中的控制器名只用作已注册资源的标识，禁止动态执行任意类或方法。

## 路由、授权和导航

读取 [admin-contract.json](../assets/admin-contract.json)。所有路径相对 `prefix`，只拼接一次。固定路由先匹配，限制 `{id}` 的格式。按菜单的稳定 `key` 解析父子关系和数据库 ID。将 `resource: true` 的菜单代入 `resource_routes` 的 `{resource}`，用已实现路由的 `name/value` 构建 `active_model`。非资源菜单使用自己的 `actions`。分组键只服务导航。

例如 `manager` 映射到管理员菜单的 `controller`，其 `pid` 取后台管理分组的实际 ID。旧版 Web 模式下 `url=admin/manager`、`active=admin/manager*`，父级汇总子项规则。新项目可按路由名判断高亮。独立前端分别约定页面地址和 API 地址，侧栏指向页面。清单不含由认证库或项目自定义的验证码、当前用户等辅助端点，需要时随实现注册并列入接口文档。

1. 公开登录与必要的验证码入口。已登录身份可进基础控制台和退出，控制台按权限加载数据。启用业务缓存时，清理操作单独检查 `dashboard.clear`，仅清本应用后台的缓存。关闭业务缓存时，从默认映射中省略 `POST /clear`、对应菜单动作和按钮。旧仓库中间件还放行了 `logs`，未发现对应基础路由，不据此新增或放行日志功能。
2. 把每个业务处理器显式绑定到 `资源.动作`。例如 `GET /admin/manager/8/edit` 检查 `manager.edit`，`PATCH /admin/manager/8` 检查 `manager.update`。保留原有七个动作词。上游的三个 `show` 控制器为空，需要详情时补全实现，否则从路由和授权表单一起移除。
3. `mode=page` 代表页面路由。独立前端可以保留 `create/edit` 为客户端页面权限，或在没有独立页面时省略并写清映射。表单如需单独预取，给预取接口绑定相应读取权限。保存始终独立检查 `store/update`。
4. 从登录身份取角色。有效动作取 **已实现动作 ∩ 菜单允许动作 ∩ 角色授权**。缺项、失效或未注册一律拒绝。另行检查租户、记录归属等适用约束。用路由元数据，避免按 URL 字符串截取来推断权限。变更前缀仅重建链接和高亮。旧数据含前缀时用一次性迁移转换。
5. 批量读取当前角色的权限和菜单。沿用原侧栏的根节点升序、直接子项降序，平局按 ID 稳定排序。列表入口需要 `index`，缺少独立权限的分组可为可见子项补齐祖先，隐藏空分组，分组本身不赋予动作。没有授权时仅展示基础控制台。授权、菜单、角色或状态变化后立即使相关缓存失效。

### 添加业务示例

用户要求商品管理与上架时，建立 `product` 资源及对应菜单，补上数据模型、迁移、请求校验、服务和页面或 API。把 `POST /admin/product/{id}/publish` 显式绑定到 `product.publish`。菜单动作增加 `{"name":"上架","value":"publish"}`。若某角色的商品权限仅为 `["index","show"]`，则能看列表和详情，看不到上架按钮，直接提交上架也会被拒绝。授予后再测试成功及状态变化。

## 初始化与回归

使用增量迁移，按稳定键依次创建角色、菜单、权限、首位管理员。重复执行避免产生重复行、重置密码或恢复已撤销授权。仅给管理角色显式分配所需权限，普通角色从最少权限开始。原仓库的 [安装命令](https://github.com/jybtx/backstaged-management/blob/84da0920984f757de242cecfc439ae8c15a8554c/src/Console/ExportSeedCommand.php) 会执行 `migrate:refresh` 并写入宿主文件，勿直接套用到已有工程。

首次创建管理员时，先检查是否已经初始化。已有管理员时跳过创建，不索取旧密码，不覆盖已有账号或提升同名用户权限。需要创建时使用确认的用户名或登录邮箱，并按所选方式设置密码。

- **本地设置**。通过交互命令的隐藏输入或受限的一次性初始化界面询问“请输入管理员密码”和“请再次输入管理员密码”。两次不一致或未通过项目密码校验时不创建账号，提示重新输入。
- **部署注入**。初始化时从约定的密钥引用读取。缺少密钥时明确提示需配置的名称，停止创建账号，不生成默认密码。
- **存储与验证**。只保存框架生成的密码哈希，不在代码、命令行参数、日志、截图或交付说明中写入明文。测试使用隔离凭据，验证密码不一致或密钥缺失时不会创建可登录账号，重复初始化不会改变已有密码。

按原样迁移角色名称时，参考 `RoleTableSeeder` 中的超级管理员、普通用户、站点管理员、发布人员、运营总监、编辑和总编。新项目按实际业务取舍，跳过演示账号、固定密码和给普通用户全量授权的示例逻辑。

| 测试条件 | 应观察的结果 |
| --- | --- |
| 未登录、错误验证码、已禁用、退出后复用会话 | 无法获取受保护数据，登录错误不会建立会话 |
| 只给 `manager.index` | 侧栏有后台管理和管理员入口，直接写入被拒绝，数据库不变 |
| 可打开编辑页但无 `update` | 无保存能力，直接更新也失败 |
| 撤销所有业务权限并沿用原会话 | 业务入口消失，旧接口拒绝访问，退出仍可用 |
| 改用 `/ops`，再次初始化 | 登录、链接、提交、高亮一致，无重复数据，撤权结果保留 |
| 删除有子项的菜单或提交循环父级 | 前者按约定处理子项和关联权限，后者拒绝且原树保持完整 |

安全实现可参照 OWASP 的[授权](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)、[会话管理](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)和 [CSRF 防护](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html)指南。
