# 文件类型拆分指南

## 代码文件

### 类/结构体文件

**拆分信号:**
- 类超过 500 行
- 类有多个职责（违反单一职责原则）
- 方法可以按功能分组（CRUD、计算、转换等）

**拆分方式:**
```
# Rust
user_service.rs (800 lines)
└── 拆分为:
    user/
    ├── mod.rs          # 重新导出
    ├── service.rs      # 核心服务
    ├── validation.rs   # 验证逻辑
    └── queries.rs      # 数据库查询

# TypeScript
UserService.ts (900 lines)
└── 拆分为:
    user/
    ├── index.ts
    ├── UserService.ts
    ├── UserValidator.ts
    └── UserRepository.ts
```

### 工具函数文件

**拆分信号:**
- 函数按领域自然分组
- 某些函数很少被使用
- 函数之间有独立的测试套件

**拆分方式:**
- 按功能领域（date, string, array, network）
- 按使用频率（core vs extended）
- 按依赖关系（纯函数 vs 副作用函数）

## 配置文件

### 大型配置对象

**拆分信号:**
- 配置文件 > 500 行
- 不同环境需要不同配置部分
- 配置可以被逻辑分组

**拆分方式:**
```yaml
# 重构前: config.yaml (800 lines)
database:
  host: localhost
  # ... 50 lines
ncache:
  servers:
    # ... 30 lines
logging:
  # ... 40 lines

# 重构后: config/
database.yaml
ncache.yaml
logging.yaml

# 主配置引用子配置
config.yaml:
imports:
  - database.yaml
  - ncache.yaml
  - logging.yaml
```

## 文档文件

### Markdown 文档

**拆分信号:**
- 文档 > 1000 行
- 包含多个独立主题
- 有清晰的章节边界

**拆分方式:**
```
# 重构前: guide.md (2000 lines)

# 重构后: guide/
├── README.md           # 概览和导航
├── getting-started.md
├── configuration.md
├── advanced-topics/
│   ├── caching.md
│   ├── security.md
│   └── performance.md
└── api-reference.md
```

### API 文档

**拆分方式:**
- 按资源/端点分组
- 按功能模块分组
- 分离示例和参考文档

## 测试文件

### 大型测试文件

**拆分信号:**
- 测试文件 > 1000 行
- 测试不同功能领域
- 测试执行时间差异大

**拆分方式:**
```
# Rust
tests/
├── integration_tests.rs (1500 lines)
└── 拆分为:
    ├── user_tests.rs
    ├── order_tests.rs
    └── common/
        └── mod.rs      # 共享的测试工具

# Python
tests/
├── test_main.py (1200 lines)
└── 拆分为:
    ├── test_user.py
    ├── test_order.py
    └── conftest.py     # 共享 fixtures
```

## 样式/模板文件

### CSS/SCSS

**拆分方式:**
- 按组件分离
- 按功能分离（layout, typography, colors）
- 按页面分离

### 模板文件

**拆分方式:**
- 提取可复用的 partials
- 按页面/路由分离
- 按功能区块分离

## 数据文件

### JSON/YAML 数据

**拆分信号:**
- 数据文件 > 500KB
- 数据可以被逻辑分组
- 不同部分由不同团队维护

**拆分方式:**
```
# 重构前: translations.json (2MB)

# 重构后: translations/
├── en/
│   ├── common.json
│   ├── auth.json
│   └── checkout.json
├── zh/
│   ├── common.json
│   ├── auth.json
│   └── checkout.json
└── index.js            # 合并导出
```

## 特殊文件类型

### 生成的代码

**原则:** 不拆分生成的代码，而是改进生成器配置

**例外:**
- 生成的代码被手动修改过
- 生成器不支持按需生成

### 第三方代码 (vendor)

**原则:** 不拆分，保持原样以便更新

**如果需要修改:**
- 使用 patch 文件
- 或 fork 后修改

### 脚本文件

**拆分信号:**
- 脚本超过 300 行
- 脚本执行多个独立任务
- 脚本有复杂的参数解析

**拆分方式:**
```
scripts/
├── deploy.sh (400 lines)
└── 拆分为:
    ├── deploy/
    │   ├── main.sh
    │   ├── pre-check.sh
    │   ├── build.sh
    │   └── verify.sh
    └── deploy.sh       # 调用子脚本的入口
```
