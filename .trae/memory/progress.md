# 当前进度与待办

## 已完成（2026-12-01）
- P1 三项完成（编译+导入+offscreen 冒烟通过）：①获取文件/发送文件对话框抽出 `dialogs/source_list_dialog_mixin.py` 共享 14 个方法，两文件净减约 500 行，`_reset_target()` 承接各自目的路径重置；②文件名非法字符正则收口到 `utils/validators.has_invalid_filename_chars`，`SKIP_BATCH_TYPES` 上移为 `config_schema.NON_BATCH_COMMAND_TYPES`；③`SSHTools.connect()` 补 docstring 说明 sudo 探测副作用。P1-6（monitor_scripts base64）经评估否决，理由见 decisions.md。**待真机回归**：获取文件/发送文件对话框（服务器下拉、筛选条件切换、重置、创建/编辑按钮）
- P2 五项完成（逐项 py_compile + 冒烟通过）：⑧文件浏览器目录刷新改 QTimer 单次 200ms 防抖 + 挂起路径合并，导航加载会撤销排队中的刷新；⑨`_remote_pack` 按组推进打包进度，资源监控下载进度框补 `pack` 分支；⑪get_files 名称条件全量下推 find（包含组按和/或组合、排除组逐个 `! -name`、关键词按字面量转义），Python 端精筛兜底；⑫sc_threads 竞态收口：注册/注销统一走 `_register_thread/_unregister_thread`，finished 闭包捕获本次线程名，closeEvent 存在性检查与取值合并为一次 get；⑩终端滚轮 3 行/格、Ctrl+Shift+F 搜索（高亮 + 同词跳到下一个）、右键"复制全部"、Ctrl+Shift+A 全选。**待真机回归**：文件浏览器刷新与排序、打包下载进度、终端滚动/搜索/复制
- 打包下载半成品清理：`_download_and_process` 新增下载后大小校验（本地 ≠ 远端即判失败），失败/中止/解包异常路径统一经 `_remove_local_artifact` 删除本地包；冒烟覆盖异常、静默截断、中止、正常落包四条路径
- 文件浏览器拥有者列解析改三级链（`_build_entries_from_attrs`）：SFTP longname 第3列优先（sshd 内部解析，MobaXterm 同款思路）→ `id -un` 批量解析兜底 → 数字 uid 回退；uid 缺失显示空串（原显示 'None'）。起因：某 32 位红帽 `id -un 0` 输出 "0"（id 命令不可靠），拥有者列全显示 0；exec 后端 `find %u` 不经 id 命令本就可靠，无需改。冒烟 7 条路径通过，**待真机回归**（红帽机器上拥有者列应显示 root）

## 已完成（2026-11 近期）
- P0 重构三项完成（编译+冒烟通过，**待真机回归**）：①transfer_stat 收口为 begin/end/abort/is_aborted 唯一入口（SSHTools+WindowsTools，abort 同步置 win_tool）；②线程登记统一为 MainWindowLogic._register_thread/_unregister_thread/_abort_threads 三方法（未建独立类，理由见 decisions.md），10 处注册/10 处注销/2 处中止点收敛；③get_files 拆为 6 个私有方法，主函数只做流程编排
- 界面简化一轮（用户推动）：四区域标题控件从源头删除（UI/MainWindow.py 为唯一源无 .ui）；清屏/指令管理挪入终端标签页连接条（清屏按标签各自清）；全局"结束所有/开始所有"按钮及 stop_sc/execute_all_buttons 删除，批量操作收敛为分组工具栏 全选/执行选中/停止选中 一套；get_files 修复三连（tar -T 参数错位、默认包名 .tar.gz 名不副实、源目录壳条目进打包列表致筛选失效+重复条目）；_print_progress 100% 档 logger.info() 零参调用残留导致所有下载到 100% 即失败；root 家目录推导 /home/root→/root（derive_home 单一真相源收口 10 处）；呈现层路径统一正斜杠 11 处；文件浏览器列标题三态排序；多数修改**待真机回归**
- sudo 能力连接期探测 + 传输按权限分层：connect() 探测缓存 sudo_ok；get_files 非 root 无 sudo 时全程不提权（部分成功语义）；文件浏览器下载改直传（get_file/get_dir）+ 失败询问 sudo 兜底；双击打开对齐；死代码 self.sudo/get_root_priority 清理。冒烟通过，**待用户真机实测**（无 sudo 用户下载、浏览器直传/兜底弹窗、中止）
- 终端回显接收循环改阻塞式读取（ssh_tools.get_output_continue）：原 sleep(0.1)+recv_ready 轮询平均引入 50ms 按键延迟、吞吐上限 40KB/s；现 channel.settimeout(0.5) 阻塞 recv + 抽干缓冲 + 增量 UTF-8 解码（修跨包乱码），空闲期 0.5s 做健康检查，超时语义保留历史 3 倍行为
- 弱网控制窗口 + 服务器列表编辑窗口改为自动落盘（600ms 防抖，启动/停止/关闭前冲刷）：删除手动保存按钮/关闭时三问/_original_* 快照，启动与停止前冲刷防抖；服务器列表 del/clear 行需手动调度（removeRow 不触发 cellChanged），主窗口 server_cfg_dialog 不再依赖 accept 返回码
- 弱网 sudo 提权（方案A+C）：脚本内 sudo tc + 凭据缓存，启动前三连探测（sudo 存在/密码/tc 存在）失败给明确原因，停止命令同步提权；脚本第4参数传密码（单引号包裹）
- 更新数据（GraphWindowLogic do_update）SFTP 改 SCP 单文件下载：某现场网络策略阻断 sftp 子系统，详见 pitfalls.md
- 快捷按钮配置通用键名迁移 + 三档自适应 + 必填键点击拦截（config_schema.py / MainWindowLogic）
- 临时文件路径全链路收口：resolve_work_dir（ssh_tools）+ 前端五对话框校验 + 资源监控四条链路 + 弱网三条链路 + 停止监控写日志/轮询 tail
- log_signal 双参数 emit 修复（资源监控/弱网状态轮询线程崩溃）
- ScrollSafeTabBar 标签栏滚动箭头修复 + 分组栏样式表清除（对齐终端栏）
- 绘图保存默认文件名=标签名、节点树勾选联动、记事本窗口尺寸持久化、spec 四段版本号清理
- 项目根目录 run.bat 一键运行（venv 完整路径）
- .trae/memory/ 项目记忆体系建立（本目录，随 git 跨电脑同步）

## 待办
- [ ] 用户测试机验证 P1/P2 改动（对话框、文件浏览器刷新与排序、打包进度、终端滚动/搜索）
- [ ] 用户测试机验证分组标签栏箭头（需用户自行打包后测）
- [ ] 服务器手动清理残留：`rm -rf "/home/osadmin/C:\Users\..."` 怪目录（用户自行决定）
- [ ] （可选）弱网对话框外层死变量 user_path/script_path/clean_cmd 清理（无功能风险）
- [ ] （可选）传输启动时自动清理陈旧 OneClick_temp* 残留（曾建议，用户未要求）

## 用户偏好备忘
- Windows 本地开发、远程 Linux 服务器打包工作流；打包精简、UPX 压缩。
- 打包发版（pyinstaller OneClick.spec --clean）由用户手动操作，AI 不代劳、不主动提醒。
- 排查类问题常要求"先只分析不改代码"，方案需经确认再动手。
- 使用 Trae IDE 模式为主，手动点运行验证 GUI 效果，改动要能看到 diff。
