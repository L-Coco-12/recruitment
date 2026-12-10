# Spec Delta

## ADDED Requirements

### Requirement: 岗位关键词检索
系统 SHALL 支持按岗位名或公司名称的关键词检索岗位，英文匹配 MUST 大小写不敏感；检索 MUST 可与期次、城市、学历、经验筛选组合，结果 MUST 只包含当前期次并遵循既有薪资统计口径；关键词 MUST 作为参数化查询处理，去除首尾空白后为空时 MUST 拒绝并提示，MUST NOT 返回全量数据。

#### Scenario: 关键词命中
- **WHEN** 查询 2020 期关键词 Java
- **THEN** 返回岗位名或公司名称包含 Java 的当前期岗位，以及命中数与薪资统计

#### Scenario: 与筛选组合
- **WHEN** 关键词为 Java，同时指定 城市=杭州、学历=本科
- **THEN** 只统计同时满足关键词与筛选条件的岗位

#### Scenario: 大小写不敏感
- **WHEN** 数据中同时存在 python 与 Python
- **THEN** 关键词 python 能命中两者

#### Scenario: 期次隔离
- **WHEN** 两个期次都存在名称相同的岗位
- **THEN** 只返回当前期次的岗位，不与其他期次合并或累计

#### Scenario: 空关键词
- **WHEN** 关键词去除首尾空白后为空
- **THEN** 检索被拒绝并返回明确提示，不返回全量岗位

#### Scenario: 无命中
- **WHEN** 关键词在当前期次没有匹配
- **THEN** 返回空结果与 0 条命中，不报错
