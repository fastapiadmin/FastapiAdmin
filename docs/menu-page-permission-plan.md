# 菜单与页面严格权限控制方案

> 状态：AI 四页已实现（2026-12-11）  
> 目标：菜单只负责导航；页面是否显示由页面级权限控制；没有权限时显示“暂无权限”
>
> 已实现：`sys_menu.access_permission`、`:view / :query / :search`、后端菜单树过滤、路由守卫、布局内暂无权限页、AI 四页按钮级控制。，不请求业务接口。

## 一、现状

当前系统的权限链路：

```text
角色分配菜单
  → 动态路由是否注册
  → 侧栏是否显示

菜单/按钮 permission
  → 加入用户 prems
  → v-hasPerm 和后端接口鉴权
```

关键问题：

1. 路由可见性只看角色是否分配了菜单，不看菜单 permission。
2. 菜单 permission 去掉后，菜单仍然显示、路由仍然注册。
3. 页面没有统一的页面级权限守卫。
4. 菜单 permission 和查询按钮 permission 经常重复，无法区分“能进页面”和“能查列表”。

相关代码：

```text
backend/app/modules/system/user/service.py  UserService._load_menus
backend/app/modules/system/user/service.py  UserService.current_info
backend/app/core/permission.py              collect_role_permissions
frontend/web/src/router/MenuProcessor.ts   mapMenuNode
frontend/web/src/router/guards.ts          RoutePermissionValidator
```

## 二、目标模型

```text
菜单（type=1/2）
  → 只负责导航和路由
  → access_permission 只作为“页面访问权限码”
  → 不再参与列表查询/增删改权限

按钮（type=3）
  → 查询 / 新增 / 编辑 / 删除 / 导出 / 运行
  → 其中查询按钮同时承担页面访问权限

页面
  → 没有 access_permission 对应用户权限
  → 显示“暂无权限”
  → 不发起列表请求
```

说明：`access_permission` 是菜单记录上的**页面权限指针**，不是自动授权。授权仍必须由角色勾选对应按钮获得。

## 三、数据模型

### 3.1 新字段

`sys_menu` 增加：

```text
access_permission varchar(100) null
comment='页面访问权限码；为空表示不做页面级限制'
```

文件：

```text
backend/app/modules/system/menu/model.py
backend/app/modules/system/menu/schema.py
```

`MenuCreateSchema`、`MenuUpdateSchema`、`MenuOutSchema`、`MenuTreeOutSchema` 同步增加字段。

### 3.2 AI 四个菜单的配置

```text
智能体菜单      access_permission = module_task:ai:agent:query
智能团队菜单    access_permission = module_task:ai:team:query
技能菜单        access_permission = module_task:ai:skill:query
MCP 服务菜单    access_permission = module_task:ai:mcp:query
```

对应查询按钮已经存在：

```text
module_task:ai:agent:query
module_task:ai:team:query
module_task:ai:skill:query
module_task:ai:mcp:query
```

菜单自身的 `permission` 在回填完成后清空。

### 3.3 历史角色回填

迁移必须保证：

```text
原本拥有 AI 菜单的角色
  → 自动补上对应查询按钮的 sys_role_menus 关联
```

否则上线后这些角色会把页面看成“暂无权限”。

回填要求：

- 幂等，可重复执行
- 只补缺失关系，不删除现有授权
- 迁移后清空权限缓存
- 部署后建议相关用户重新登录一次

## 四、后端菜单过滤

### 4.1 过滤位置

`UserService._load_menus` 返回菜单列表后、`traversal_to_tree` 之前过滤。

超级管理员：

```text
不做过滤
```

普通用户：

```text
allowed = set(self.auth.permissions)
```

### 4.2 过滤规则

菜单节点：

```text
access_permission 为空
  → 保留（兼容尚未迁移的菜单）

access_permission 在 allowed 中
  → 保留

access_permission 不在 allowed 中
  → 删除该菜单及其全部子节点
```

目录节点：

```text
目录本身没有 access_permission
  → 保留其下至少一个可见子节点
  → 所有子节点都被删除时，目录也删除
```

按钮节点：

```text
父菜单被删除
  → 按钮不返回

父菜单保留
  → 按钮按原有权限返回（用于前端按钮可见性）
```

过滤后的菜单树必须保证：

- 不出现“只有目录、没有可见子菜单”的空目录
- 不把隐藏菜单的按钮权限泄露到菜单树
- 父级路径和 `active_path` 不指向已隐藏菜单

### 4.3 权限收集

`collect_role_permissions` 继续从角色菜单收集按钮权限。

页面访问权限来自查询按钮，不从 `access_permission` 自动加入 prems。

这样可以做到：

```text
角色有菜单，没有查询按钮
  → 菜单被过滤掉
  → 页面不可见
```

而不是“菜单可见但页面暂无权限”。

## 五、前端控制

### 5.1 类型与菜单映射

```text
frontend/web/src/api/module_system/menu.ts
frontend/web/src/api/module_system/user.ts
frontend/web/src/router/MenuProcessor.ts
frontend/web/src/types/router/index.ts
```

增加：

```ts
access_permission?: string | null;
```

路由 meta：

```ts
meta.accessPermission = item.access_permission
```

### 5.2 路由守卫

在 `frontend/web/src/router/guards.ts` 增加页面权限判断：

```text
to.meta.accessPermission 存在
  + 当前用户没有该权限
  → 跳转 /403
```

后端已经过滤菜单树，前端守卫是第二道防线，用于：

- 旧标签页/旧路由缓存
- 直接输入 URL
- 菜单刷新竞态

### 5.3 页面无权限兜底

新增统一组件：

```text
frontend/web/src/components/feedback/fa-no-permission/index.vue
```

内容：

```text
图标
暂无权限
请联系管理员分配「XXX」页面访问权限
返回首页
```

AI 管理共享页增加守卫：

```vue
<FaNoPermission v-if="!canView" />
<FaTablePage v-else ... />
```

`canView` 为 false 时：

- 不挂载 `FaTable`
- 不执行 `useTable` 的首次请求
- 不触发搜索、导出、删除等操作

### 5.4 查询/重置按钮

如果还需要独立控制查询/重置：

```text
module_task:ai:agent:search
```

`FaSearchBar`：

```vue
:show-search="canSearch"
:show-reset="canSearch"
```

`canSearch` 只控制搜索控件，不决定页面是否显示。

## 六、角色授权界面

菜单不再承载操作权限，授权树中：

```text
☑ 智能体
  ☑ 查询
  ☐ 新增
  ☐ 编辑
  ☐ 删除
```

需要明确提示：

```text
菜单只控制导航；页面访问请勾选“查询”按钮
```

否则管理员只勾菜单、不勾查询，会出现页面被过滤掉的情况。

可选优化：

- 未勾选查询按钮时，菜单行显示“未授权页面”警告
- 保存前提示“X 个菜单没有页面访问权限”
- 不建议自动勾选查询按钮，否则无法显式撤销页面访问

## 七、迁移步骤

### Phase 0：只加字段，不改变行为

- 增加 `access_permission` 字段
- 所有菜单该字段为空
- 后端过滤逻辑对空值直接放行
- 验收：上线后菜单与现有行为完全一致

### Phase 1：AI 四页试点

- 设置四个 AI 菜单 `access_permission`
- 保留查询按钮
- 回填已有角色的查询按钮关联
- 清空菜单 `permission`
- 后端过滤 + 前端守卫 + 暂无权限页
- 验收四种角色矩阵

### Phase 2：标准页面推广

逐模块设置 `access_permission`：

```text
系统管理
监控管理
日志管理
任务管理
```

每个模块先确认：

- 是否有查询按钮
- 哪些历史角色只有菜单
- 回填脚本是否覆盖

### Phase 3：清理旧语义

- 菜单 `permission` 只保留历史兼容，不再新增
- 文档和菜单编辑页明确“菜单 permission 已废弃”
- 后续版本可删除该字段

## 八、验收矩阵

| 场景 | 菜单 | 页面 | 列表接口 | 操作按钮 |
|---|---|---|---|---|
| 无菜单 | 不显示 | 直接 URL → 403 | 403 | 不显示 |
| 有菜单，无查询按钮 | 不显示 | 不可访问 | 403 | 不显示 |
| 有菜单，有查询按钮 | 显示 | 正常 | 200 | 按按钮权限 |
| 有菜单，有查询，无新增 | 显示 | 正常 | 200 | 新增隐藏 |
| 超级管理员 | 全部显示 | 全部可访问 | 200 | 全部显示 |

必须同时测试：

- 刷新页面
- 直接输入 URL
- 旧标签页
- 切换角色
- 清缓存后首次登录
- 角色授权保存后立即生效

## 九、风险

1. **历史角色被锁死**：回填不完整会导致页面消失，必须先在测试库验证。
2. **权限缓存**：菜单/角色变更后需清理缓存，否则要等缓存过期。
3. **目录过滤**：父目录不能残留空壳。
4. **旧标签页**：已打开页面可能持有旧路由，需要前端守卫兜底。
5. **前后端不一致**：后端过滤了菜单，前端仍从 roles.menus 收集权限时可能拿到隐藏按钮，建议后续统一以 `permissions` 字段为准。
6. **全站推广风险**：标准页面大量依赖菜单 permission，不能一次性清空。

## 十、待确认

1. 是否先只做 AI 四页试点？
2. 页面访问权限是否直接复用 `:query`，还是新增 `:view`？
3. 无权限时是显示页面内“暂无权限”，还是跳转 `/403`？
4. 查询/重置是否需要独立的 `:search` 权限？
