# 巨石文件拆分策略

## 何时需要拆分

### 触发条件

| 指标 | 阈值 | 说明 |
|------|------|------|
| 文件行数 | > 1000 行 | 超过此阈值应考虑拆分 |
| 文件大小 | > 50KB | 大文件会快速消耗上下文窗口 |
| 函数/类数量 | > 20 个 | 职责过多，需要分离 |
| 导入依赖数 | > 30 个 | 可能涉及多个领域 |

### 例外情况（不拆分）

以下情况可以保留大文件：

1. **自动生成的代码** - 如 protobuf 生成文件、绑定代码
2. **单一职责的配置文件** - 如路由表、大型映射表
3. **第三方库的 vendor 文件** - 不应修改外部依赖
4. **历史遗留且稳定的核心文件** - 风险大于收益时

## 拆分策略

### 策略 1: 按职责/领域拆分（推荐）

将不同业务领域或技术职责的代码分离。

**示例 - 重构前:**
```
utils.ts (2000 lines)
├── date utilities
├── string utilities
├── math utilities
├── network utilities
└── file utilities
```

**重构后:**
```
utils/
├── date.ts
├── string.ts
├── math.ts
├── network.ts
└── file.ts
```

### 策略 2: 按抽象层级拆分

分离接口定义、实现细节、和基础设施代码。

**示例:**
```
# 重构前
service.ts
├── interface definitions
├── business logic
├── database queries
└── http handlers

# 重构后
service/
├── types.ts      # 接口和类型定义
├── core.ts       # 纯业务逻辑
├── repository.ts # 数据访问层
└── handler.ts    # HTTP 处理层
```

### 策略 3: 按使用场景拆分

将常用功能和高级/特殊功能分离。

**示例:**
```
# 重构前
api-client.ts (1500 lines)
├── basic GET/POST
├── authentication
├── retry logic
├── caching
├── rate limiting
└── batch operations

# 重构后
api-client/
├── index.ts      # 基础功能（常用）
├── auth.ts       # 认证相关
├── advanced.ts   # 高级功能（批量、流式）
└── internal/     # 内部实现细节
    ├── retry.ts
    ├── cache.ts
    └── rate-limit.ts
```

## 渐进式拆分流程

### 阶段 1: 分析 (10%)

1. 读取并理解文件整体结构
2. 识别自然边界（函数分组、类、注释分隔的区块）
3. 绘制依赖关系图（哪些部分相互依赖）
4. 确定拆分后的文件结构

### 阶段 2: 准备 (20%)

1. 确保有完整的测试覆盖
2. 创建备份分支: `git checkout -b split/monolith-file`
3. 准备新的目录结构

### 阶段 3: 渐进拆分 (60%)

**关键原则: 每次只移动一个逻辑单元**

```
循环:
  1. 选择下一个要移动的逻辑单元
  2. 移动到新文件
  3. 更新导入/导出
  4. 运行测试: just test-all 或等价命令
  5. 如果测试通过 → commit
  6. 如果测试失败 → 修复或回滚 (git reset --hard)
```

### 阶段 4: 清理 (10%)

1. 删除原文件（如果完全拆分）
2. 更新主入口文件（index.ts/mod.rs/lib.rs）
3. 运行完整测试套件
4. 运行代码格式化: just fmt-all
5. 最终 commit

## 依赖处理

### 循环依赖问题

拆分可能暴露隐藏的循环依赖。

**解决方案:**

1. **提取共享类型**到独立文件
2. **使用接口/traits** 解耦具体实现
3. **依赖注入** 替代直接导入

### 示例 - 解决循环依赖

```typescript
// 重构前: A.ts 导入 B.ts，B.ts 导入 A.ts

// 重构后:
types.ts      # 共享的类型定义
├── interface A
└── interface B

a.ts          # 实现 A，依赖 types.ts
└── import { B } from './types'

b.ts          # 实现 B，依赖 types.ts
└── import { A } from './types'
```

## 各语言特定建议

### Rust

- 利用 `mod` 系统组织子模块
- 使用 `pub(crate)` 控制可见性
- 将 `impl` 块分散到多个文件（使用 `impl Trait for Type`）

### TypeScript/JavaScript

- 使用 barrel exports (index.ts)
- 利用路径别名简化导入
- 考虑使用 namespace（谨慎使用）

### Python

- 使用 `__init__.py` 组织包结构
- 相对导入 vs 绝对导入的选择
- 注意 `if __name__ == "__main__"` 块的放置

### Go

- 利用包（package）自然拆分
- 一个目录一个包
- 注意包名与目录名的对应关系

## 测试策略

### 拆分过程中的测试

1. **单元测试** - 每次移动后运行相关单元测试
2. **集成测试** - 确保模块间交互正常
3. **类型检查** - 静态类型检查捕获导入错误

### 测试命令模板

```bash
# Rust
cargo test --lib
cargo check

# TypeScript
npm run test
npm run type-check

# Python
pytest
mypy .

# Go
go test ./...
go build ./...
```

## 常见陷阱

### 陷阱 1: 过度拆分

**症状:** 每个函数一个文件，难以导航

**解决:** 保持相关功能在一起，按领域而非按函数拆分

### 陷阱 2: 深层嵌套

**症状:** `src/a/b/c/d/e/f/module.ts`

**解决:** 限制目录深度为 3-4 层，扁平化优先

### 陷阱 3: 过早优化

**症状:** 拆分尚未稳定的代码，导致频繁重构

**解决:** 等待代码稳定后再拆分，或保留重构空间

### 陷阱 4: 忽视 barrel 文件

**症状:** 拆分后导入路径变得冗长

**解决:** 维护良好的 index.ts/mod.rs 作为公共 API 入口
