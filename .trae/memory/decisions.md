# 技术决策记录

## 2026-11 P0 重构三项（transfer_stat 收口 / 线程登记统一 / get_files 拆分）
- **transfer_stat 收口**：SSHTools 与 WindowsTools 各新增 `begin_transfer()/end_transfer()/abort()/is_aborted()` 作为唯一读写入口。语义不变（1=传输中，0=空闲兼已中止）；`abort()` 额外同步置 `win_tool.transfer_stat=0`，修掉"请求中止时漏置本地复制标志"的隐患。全文件裸赋值/裸比较清零，disconnect 两处合并为 `abort()`。
- **线程登记统一（方案下调）**：原报告建议独立 ThreadManager 类，实际扫描到 sc_threads 访问点约 100 处（MainWindowLogic 40 / resource_monitor_dialog 50 / weak_net_dialog 5），全量换类改动面过大且无真机验证。改为在 MainWindowLogic 内加三个方法 `_register_thread(thread, worker, **extra)`（返回 sc_thread_N，value={'thread','worker'}+extra）、`_unregister_thread(name)`（幂等 pop）、`_abort_threads(predicate)`（SSHTools 先 Ctrl+C 再 abort，WindowsTools 直接 abort，返回命中数）；只替换 MainWindowLogic 内 10 处注册/10 处注销与 2 处中止点，`stop_single_button`/`stop_all_in_group` 收敛为一行调用。resource_monitor_dialog / weak_net_dialog 仍直接操作同一字典与 thread_count（兼容，未改）。
- **get_files 拆分**：主函数只做流程编排（前置校验 → sudo 前缀 → 源存在性 → begin_transfer → 时间戳/base_dir），其余拆为 6 个私有方法：`_collect_remote_entries`（find 筛选+整目录直传判定+进度，含 mtime_dic）、`_build_grouped_entries`（相对路径+跨源重名消歧，staticmethod）、`_upload_entry_lists`（本地生成列表文件并经 put_file 上传）、`_cleanup_remote_artifacts`（闭包提升为实例方法，带参）、`_remote_pack`（tar -cf/-rf + chmod + du + 失败诊断，返回 (大小, 错误明细)，中止或无效包返回 0）、`_download_and_process`（get_file + 落包/解包 + 清理 + end_transfer，返回 bool）。所有 return False 前的"清理远端 + end_transfer"行为保持一致。
- 验证：三文件 py_compile + import 通过；两轮冒烟脚本通过（transfer_stat 语义/abort 幂等/注册注销中止/分组条目/tar 命令参数/下载异常回滚）。**待真机回归**：打包下载、中止、文件浏览器下载。

## 2026-11 获取文件打包：默认包名纠偏为 .tar（内容不压缩，禁止 .tar.gz 名不副实）
- 服务器端 tar -cf 无压缩（见下条），但旧默认包名 `当前时间_IP.tar.gz` 会让解压工具按 gzip 解纯 tar 而报错。
- 默认值改 `当前时间_IP.tar`（config_schema / get_files_dialog placeholder / create_sc fallback），渲染精确匹配默认串落为 `{时间}-{IP}.tar`。**不写任何旧串兼容/迁移**（用户 2026-12-01 明确要求，见 conventions.md）：老配置里的旧字面量不再纠偏，重存按钮即可。

## 2026-12-01 P1 三项（对话框去重 / 常量收口 / connect 副作用说明）
- **获取文件与发送文件对话框去重**：两者源路径列表、筛选条件编辑区、服务器下拉联动是逐行复制的两份。新增 `dialogs/source_list_dialog_mixin.py`（`SourceListDialogMixin`），共享 `_load_server_list/select_server/_on_ip_changed/_on_username_changed/_rebuild_filter_frame/_move_filter_frame_into_grid/_refresh_filter_title/_update_item_display/_refresh_all_item_numbers/_add_source_item/_on_del_source/_on_source_selected/_on_filter_changed/reset`；差异留在各自类：添加入口、`_reset_target()`（目的路径控件）、`create_sc/edit_sc`。两文件合计减约 500 行。**copy_files_dialog 未并入**：其筛选区结构确实不同，保留自有实现。
- **报告与实际不符的两条**（P1-4 前半 / P1-5 前半）：11 个 `UI/*.py` 全部被对应对话框继承，不存在"两套平行 UI 源"或孤儿文件；项目内也**没有 IP/端口校验正则**（根本未做校验），因此不新建无人调用的校验函数。
- **真正重复的校验**：Windows 文件名非法字符正则 `[\\/:*?"<>|]` 出现在 MainWindowLogic 与 get_files_dialog 两处 → 新建 `utils/validators.py` 的 `has_invalid_filename_chars()` 收口，两处 `import re` 一并移除。
- **批量跳过类型**：`MainWindowLogic.SKIP_BATCH_TYPES` 上移到 `config_schema.NON_BATCH_COMMAND_TYPES`。未改枚举：指令类型在配置里是字符串，转枚举会在每个配置边界加映射，收益为零。
- **monitor_scripts.py 不做 base64（P1-6 否决）**：base64 会让 1105 行 shell 变成不可读字符串，占位符仍要替换，漏改风险没消除，调试与 diff 全废。现状只有 4 个占位符（SAMPLE_FREQ/OUTPUT_DIR/TARGET_PROCS/MAX_DURATION），且用 `str.replace` 而非 `str.format`，不存在双花括号问题。若要进一步简化，方向是脚本改走命令行参数、取消占位符替换。
- **connect() 补 docstring**：写明非 root 会执行一次 `echo 密码 | sudo -S true` 的副作用。遗留风险（未改，待确认）：密码经 shell 拼接，含特殊字符时探测结果不可靠，值也可能出现在服务器进程参数里；稳妥做法是改用 stdin 写入密码。

## 2026-11 sudo 能力连接期探测 + 传输按权限分层（sudo_ok 体系）
- **连接期探测**：`SSHTools.connect()` 末尾执行 `echo 密码 | sudo -S true` 一次（root 直连直接 sudo_ok=True），退出码 0=有权限 / 127=无 sudo 命令 / 其他=无 sudoers 权限，结果缓存 `self.sudo_ok`，与 `_sftp_ok` 成对的连接期状态；本连接内不重探。
- **快捷按钮 get_files 分叉**：非 root 且 sudo_ok 才拼 sudo 前缀；无 sudo 全程不提权，靠 find 保留部分结果 + tar_errors 明细实现"能下多少下多少"的部分成功语义；chmod 644 仅在 sudo 路径执行。放弃"先不用 sudo 失败再补"方案：find 无权限时静默返回部分结果，无法可靠判定是否需要 sudo。
- **文件浏览器直传 + sudo 兜底**：`_fb_download` 改两段式管线——第一段逐项直传（文件 `get_file` 平铺、文件夹 `get_dir` 整体递归，无服务器临时文件，类型来自浏览器行数据 `is_dir`）；单项失败收集残留清理，收尾（主线程）询问"是否用 sudo 重试"，选是对失败项走 get_files sudo 链路（第二段 worker）。直传阶段必须 `transfer_stat=1` 且给 get_file/get_dir 传中止检查回调（SFTP 分支的 _print_progress 不生效）。`download_requested` 信号改为携带 `(路径, is_dir)` 元组。**直传进度**走既有 log_progress→运行信息面板同行刷新管线：字节级回调合并中止检查，phase='download'、extra=`名称|大小|已传|序号|总数` 5 段，`_format_progress` 按 op_id 前缀 `fb_download` 渲染"文件i/N: 名 pct% (MB)"（无总体百分比——直传不预查远端大小）；双击打开走简单格式 `pct% (MB)`。get_file/get_dir 两后端（SFTP/SCP）回调签名统一为 `(name, size, sent)`。
- **双击打开对齐**：`_fb_open_file` 改 get_file 直传 OneClick_Temp，失败同样询问 sudo → get_files 单源兜底；编辑会话登记/打开方式收尾不变。
- **死代码清理**：`self.sudo` 属性（6 处赋值零读取）与死方法 `get_root_priority()`（全项目无调用）删除；fs_stat 注释同步。
- 冒烟通过：sudo/无 sudo 两路径命令构造、无 sudo tar 失败容错（tar_errors 继续下载 / 无包返回 False+清理）、transfer_stat 中止。真机实测待用户回报。

## 2026-11 统一传输策略层（SFTP 优先 / SCP+exec 降级）——取代旧"一律 SCP"约定
- 背景：大量现场网络策略掐 SFTP 子系统；但通用软件还面对反向场景（chroot sftp-only 账户只放行 SFTP、限制 exec），exec-only 方案同样会挂 → 双后端才是"通用"。
- 设计（用户定版）：`SSHTools.connect()` 连接期嗅探一次（open_sftp + 5 秒 sock 超时防黑洞挂起），结果缓存实例（`_sftp_ok`/`_sftp_client`），本连接内零重嗅探。
- 统一入口全部在 ssh_tools.py：`put_file`/`get_file`/`get_dir`（传输，SFTP 后端 + SCPClient 降级）+ `fs_listdir/fs_normalize/fs_home/fs_exists/fs_rename/fs_remove/fs_mkdir/fs_touch/fs_rmtree`（目录管理，SFTP 后端 + exec 命令降级）。
- 运行期自愈：SFTP 通道级失败（SSHException/EOFError/无 errno OSError）→ `_mark_sftp_down` 永久降级 + 本次 SCP/exec 重试；文件级错误（IOError 带 errno：不存在/无权限）原样上抛不降级；用户中止（`TransferAborted`，`_print_progress` 抛出）原样上抛不降级。**注意 fs 操作发生在 transfer_stat==0 时，中止判定绝不能用 transfer_stat 区分**。
- exec 列目录用 `find -maxdepth 1 -printf '%y\t%s\t%T@\t%f\n'`（一次拿全类型/大小/时间戳，空格文件名安全；换行符文件名不支持——已接受的取舍）。
- 接入点：send_files/get_files 内部传输、文件浏览器全部目录操作、upload_single_file（编辑回传）、资源监控 2 处脚本上传、绘图更新数据。外部散装 `open_sftp`/`SCPClient` 已清零，仅 ssh_tools.py 持有。死代码 `clean_empty_dir` 已删。

## 2026-11 快捷按钮配置：通用键名迁移机制（config_schema.py）
- 配置键名「文件暂存路径」统一改为「临时文件路径」。**不做新旧键兼容读取**：缺新键即默认值，保存只写新键（用户明确要求）。
- 改键名等配置结构变更，只改 `utils/config_schema.py` 的 `RENAMES`（旧→新映射）+ `TYPE_SCHEMAS`（各类型规范键+默认值），加载/导入经 `add_button`、编辑保存经 `edit_button` 统一收口规范化。未来再改任何键名只需加一条 RENAMES。

## 2026-11 配置缺失键三档自适应
1. 可推导：`临时文件路径` 缺失/空 → 按 `用户名` 推导 `/home/{用户名}`；
2. 公认默认：`端口` 缺失/空 → `'22'`；
3. 必填不猜：IP/用户名/密码缺失不造数据，点击时 `_check_required_then_run`（MainWindowLogic）拦截并提示右键编辑补全。方案讨论后用户选定 B（点击时拦截）。

## work_dir（临时文件路径）校验双保险
- 运行时收口：`SSHTools.resolve_work_dir`（utils/ssh_tools.py）——非 `/` 开头/含反斜杠/盘符的路径一律回退 `/home/{用户名}`，不抛异常。send_files/get_files 及资源监控、弱网的脚本/日志/清理路径全部经它。
- 前端校验：`validate_work_dir`（dialogs/base_dialog.py）——非空必须 Linux 绝对路径，不合法红框；base/resource/send/get/weak_net 五个对话框保存时接入。

## SSH 连接参数
- paramiko connect 统一加 `allow_agent=False, look_for_keys=False`（ssh_tools.py 与 server_check_run_dialog.py 两处连接点），规避 Windows ssh-agent 管道残留导致的 `[Errno 22] Invalid argument: \\.\pipe\openssh-ssh-agent`。

## 标签栏滚动箭头压标签修复（ScrollSafeTabBar）
- MainWindowLogic 的 ScrollSafeTabBar：绘制完后用底色覆盖左右滚动按钮占位区，标签干净截断。
- 分组/终端两处 QTabWidget 均换用；分组栏**不要 setStyleSheet**（会让 QTabBar 走 QStyleSheetStyle 渲染路径，几何随系统主题/DPI 变化，曾在测试机复现箭头压标签），corner「+」容器父对象设为 tabWidget 与终端栏一致。

## 2026-12-01 P2 五项（刷新防抖 / 打包进度 / 线程竞态 / find 下推 / 终端可用性）
- **文件浏览器刷新防抖**：`FileBrowserWidget.refresh()` 不再直接 `_load_path`，改为记录挂起路径 + 200ms 单次 QTimer，多次请求合并为一次；`_load_path()` 入口停表并清挂起（导航即最新结果），避免定时器稍后把视图刷回旧目录。SFTP 列目录仍是同步调用，防抖只解决重复触发。
- **打包进度按组推进**：`_remote_pack` 首条发 (0, 组数, '服务器端打包中')，每组 tar 完成后发 (g+1, 组数, 源目录名)，末条仍是 (1,1,'打包完成 (xMB)')。不做包大小轮询（需额外 dirsize/du 轮询，收益低）；单组极大时进度仍会停在该组，按组粒度是取舍结果。资源监控下载进度框补 `phase=='pack'` 分支同步显示。
- **sc_threads 竞态收口**：注册/注销全部改走 `_register_thread/_unregister_thread`（幂等 pop），finished 闭包**捕获本次线程名到局部变量**再判等后置空实例属性，杜绝"旧线程 finish 把新线程 id 置 None"；closeEvent 的"存在性检查 + 取值"合并为一次 `.get()`，不使用 `[]` 二次索引。
- **find 名称条件下推**：`_find_name_expr` 生成 `-name` 子句——包含'和'=逐个 AND，包含'或'=`\( ... -o ... \)`，不包含组=每个关键词 `! -name`（因 `_match_filename` 中不包含的'和'/'或'语义等价，都是"一个都不许出现"）。关键词内 `* ? [ ] \` 按字面量转义（保证不漏筛），再按 shell 双引号规则转义 `\ " $ \``；Python 端 `_match_filename` 精筛保留，作为语义兜底。
- **终端可用性**：滚轮改为一格 3 行并驱动滚动条（自动跟随由 `_on_scrollbar_changed` 统一维护，去掉原来 super().wheelEvent 的间接行为）；新增 Ctrl+Shift+F 搜索（QInputDialog 取词 → 全屏高亮 + 跳到首个命中，同词重复搜索自动跳下一个，空词清除高亮）、右键"复制全部"（历史+当前屏整段文本）、Ctrl+Shift+A 全选。高亮不预计算全量命中表，只在绘制可见行时按行扫描，避免 2000 行历史每帧全扫。
- 验证：py_compile + 导入通过；冒烟覆盖防抖合并/导航撤销、分组进度序列、find 表达式字符串与"下推必须不漏筛"随机对拍、终端搜索/全选/整段文本/滚轮行数与跳转可见性。**待真机回归**。

## 其他
- 绘图窗口「更新数据」的单文件下载改走 SCP（GraphWindowLogic do_update），与主传输约定一致；不加 sftp/scp 降级（用户明确要求，全项目无降级机制）。背景：2026-11-23 起某现场网络策略阻断 sftp 子系统（exec/SCP 正常），导致 sftp 版更新数据全挂，详见 pitfalls.md。
- 版本号固定 Windows 四段式 `2.5.0.0`（version.py），spec 直接 split 转元组，格式错立即报错。
- 绘图保存默认文件名 = 标签页名（GraphWindowLogic `_NamedCanvas.get_default_filename`）；节点树勾选复选框自动切标签+选节点。
- 记事本窗口尺寸持久化（键：窗口宽度/窗口高度，默认 480×360，resizeEvent 400ms 防抖）。
