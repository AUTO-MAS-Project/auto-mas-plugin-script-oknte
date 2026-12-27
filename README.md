<!-- auto-mas:i18n
{
  "display_name_i18n": {"de_DE":"ok-nte-Adapter","sv_SE":"ok-nte-adapter","zh_TW":"ok-nte 專項","zh_CN":"ok-nte 专项","en":"ok-nte adapter","ja":"ok-nte アダプター"},
  "description_i18n": {"de_DE":"Verwaltet ok-nte-Instanzen und -Konten in AUTO-MAS.","sv_SE":"Hantera ok-nte-instanser och -konton i AUTO-MAS.","zh_TW":"在 AUTO-MAS 中管理 ok-nte 託管與帳號。","zh_CN":"在 AUTO-MAS 中管理 ok-nte 托管与账号。","en":"Manage ok-nte instances and accounts in AUTO-MAS.","ja":"AUTO-MAS で ok-nte の実行設定とアカウントを管理します。"},
  "tags_i18n": {"de_DE":["Neverness to Everness","Skriptadapter"],"sv_SE":["Neverness to Everness","Skriptadapter"],"zh_TW":["異環","腳本轉接"],"zh_CN":["异环","脚本适配"],"en":["Neverness to Everness","Script adapter"],"ja":["Neverness to Everness","スクリプト"]}
}
-->

<h1 align="center">AUTO-MAS · ok-nte 专项</h1>

<p align="center">通过 ok-nte 管理《异环》的托管、账号和计划。</p>

<p align="center">
  <a href="https://github.com/AUTO-MAS-Project/auto-mas-plugin-script-oknte/stargazers"><img alt="Stars" src="https://img.shields.io/github/stars/AUTO-MAS-Project/auto-mas-plugin-script-oknte?style=flat-square"></a>
  <a href="https://github.com/AUTO-MAS-Project/auto-mas-plugin-script-oknte/forks"><img alt="Forks" src="https://img.shields.io/github/forks/AUTO-MAS-Project/auto-mas-plugin-script-oknte?style=flat-square"></a>
  <a href="https://github.com/AUTO-MAS-Project/auto-mas-plugin-script-oknte/commits/main"><img alt="最近提交" src="https://img.shields.io/github/last-commit/AUTO-MAS-Project/auto-mas-plugin-script-oknte?style=flat-square"></a>
  <a href="https://github.com/AUTO-MAS-Project/auto-mas-plugin-script-oknte/graphs/contributors"><img alt="贡献人数" src="https://img.shields.io/github/contributors/AUTO-MAS-Project/auto-mas-plugin-script-oknte?style=flat-square"></a>
  <a href="https://github.com/AUTO-MAS-Project/auto-mas-plugin-script-oknte/actions/workflows/ci.yml"><img alt="CI" src="https://img.shields.io/github/actions/workflow/status/AUTO-MAS-Project/auto-mas-plugin-script-oknte/ci.yml?style=flat-square"></a>
  <a href="https://pypi.org/project/auto-mas-oknte-adapter/"><img alt="PyPI" src="https://img.shields.io/pypi/v/auto-mas-oknte-adapter?style=flat-square"></a>
  <a href="https://github.com/AUTO-MAS-Project/auto-mas-plugin-script-oknte/blob/main/LICENSE"><img alt="许可证" src="https://img.shields.io/github/license/AUTO-MAS-Project/auto-mas-plugin-script-oknte?style=flat-square"></a>
</p>

<!-- maintainers:start -->
**主要负责人**　待组织确认
<!-- maintainers:end -->

## 功能介绍

为《异环》账号安排任务和计划，按需打开 ok-nte 原生设置或只读查看备份。账号页的「插件配置」分组会显示识别到的第三方插件选项，受限字段会以只读方式显示。

## 首次使用

1. 在插件中心启用 ok-nte 专项，在托管列表添加 ok-nte 安装。
2. 使用《异环》国服 PC 版时，在游戏绑定中点击「前往游戏管理」，编辑已绑定的客户端。将「可执行程序」设为安装目录下的 `Client\WindowsNoEditor\HT\Binaries\Win64\HTGame.exe`。「启动器」可留空，自动查找失败时再选择 `NTELauncher\NTEGame.exe`，不要选择根目录下的 `NTELauncher.exe`。
3. 打开账号设置，核对任务和第三方插件选项。需要修改只读项时，在上游原生界面设置。
4. 先运行一个账号并核对报告，再将托管加入计划。

## 问题反馈

遇到问题或有功能建议，请前往 [AUTO-MAS 主仓 Issues](https://github.com/AUTO-MAS-Project/AUTO-MAS/issues) 反馈。

## 参与贡献

先阅读[插件开发与调试](https://doc.auto-mas.top/developer/plugins/fundamentals/develop.html)。插件源码位于 [src](https://github.com/AUTO-MAS-Project/auto-mas-plugin-script-oknte/tree/main/src)，SDK 和第三方依赖见 [pyproject.toml](https://github.com/AUTO-MAS-Project/auto-mas-plugin-script-oknte/blob/main/pyproject.toml)。历次更新见[更新日志](https://github.com/AUTO-MAS-Project/auto-mas-plugin-script-oknte/blob/main/CHANGELOG.md)。

<details>
<summary>开发、测试与发布说明</summary>

### 专项能力

- 接管 `OkNteConfig`、`OkNteUserConfig`、`OkNtePlanConfig` 托管、账号与计划表配置，兼容历史 `UserData`、`LaunchMode` 与关闭策略迁移。
- 支持自动代理（`AUTO_PROXY`）、原生配置会话（`SCRIPT_CONFIG`）、只读备份查看（`SCRIPT_VIEW`）及 Windows 桌面分身动作。
- 支持 OK-NTE 任务与第三方插件动态配置识别（`插件配置` 分组、静态 AST 字段元信息提取、受限/只读降级提示与安全同步）。
- 随 wheel 交付符合宿主 CSP 的托管 / 账号 / 计划三页 `PluginBlock` 定制界面与中英日三语词表。

### 本地联调

将该仓库置于主仓 `plugins/oknte_adapter` 后，在主仓根目录运行：

```powershell
$env:AUTO_MAS_HOST_SOURCE = (Get-Location).Path
$env:PYTHONPATH = "$((Get-Location).Path);$((Get-Location).Path)\plugins\oknte_adapter\src"
uv run --no-sync python -m pytest plugins/oknte_adapter/tests/ -v
```

</details>

## 关于

### 特别鸣谢

- 感谢 ok-nte 开发者维护《异环》任务脚本和原生配置界面。

### 贡献者

感谢以下贡献者对本项目做出的贡献

<a href="https://github.com/AUTO-MAS-Project/auto-mas-plugin-script-oknte/graphs/contributors">

  <img src="https://contrib.rocks/image?repo=AUTO-MAS-Project/auto-mas-plugin-script-oknte" />

</a>

### Star History

[![仓库 Star 趋势](https://api.star-history.com/chart?repos=AUTO-MAS-Project/auto-mas-plugin-script-oknte&type=date)](https://www.star-history.com/?repos=AUTO-MAS-Project/auto-mas-plugin-script-oknte&type=date)

### 官方社区

欢迎加入 AUTO-MAS 项目组官方社群！

- QQ 交流群：[957750551](https://qm.qq.com/q/bd9fISNoME)
- QQ 开发者交流群：[1094208135](https://qm.qq.com/q/MJYbfjwScM)
- Telegram：[@AUTO_MAS_top](https://t.me/AUTO_MAS_top)
