# Spec Delta

## MODIFIED Requirements

### Requirement: 页面结构
系统 SHALL 提供 5 个分析页面：总览、薪资、地域、技能、要求·公司；登录用户额外可从导航进入 Agent 问答页与 API 设置页；页面间通过导航互相切换；任一页面在图表数据为空时 MUST 正常渲染并显示空态提示，不得返回错误页。

#### Scenario: 正常渲染
- **WHEN** 依次访问 5 个页面
- **THEN** 每页均成功渲染，无错误页

#### Scenario: 空数据容错
- **WHEN** 当前筛选条件下某图表无数据
- **THEN** 页面显示空态提示而非报错

#### Scenario: 问答与设置入口
- **WHEN** 已登录用户访问任一分析页面
- **THEN** 导航显示 Agent 问答与 API 设置入口

#### Scenario: 未配置凭据
- **WHEN** 服务端与用户都未配置模型 Key
- **THEN** 问答页显示配置提示与设置入口，5 个分析页面仍正常渲染
