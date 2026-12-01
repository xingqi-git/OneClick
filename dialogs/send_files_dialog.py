from PyQt5 import QtCore
from PyQt5.QtWidgets import (QDialog, QListWidget,
                             QListWidgetItem, QHBoxLayout, QPushButton, QVBoxLayout,
                             QWidget, QSizePolicy, QLabel, QLineEdit)
from UI import send_files_dlg
from .base_dialog import sc_class2str, wrap_server_info_in_frame, validate_work_dir
from .source_list_dialog_mixin import SourceListDialogMixin
from utils.config_schema import derive_home


class SendFilesDialog(QDialog, send_files_dlg.Ui_Dialog, SourceListDialogMixin):
    """初始化对象时，需要传入主窗口，因为按下生成快捷方式按钮后需要主窗口调用添加快捷按钮的方法"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setupUi(self)

        # 设置窗口标志
        self.setWindowFlags(QtCore.Qt.WindowType.Dialog | QtCore.Qt.WindowType.WindowCloseButtonHint)

        self.parent = parent

        # 保存对话框的所有配置项
        self.sc_cfg = {}
        self._loading = False  # 编辑模式加载标志，防止 textChanged 覆盖名称

        # 将服务器信息行用边框包裹起来
        # 前6行：选择服务器、IP、端口、用户名、密码、临时文件路径
        wrap_server_info_in_frame(self, self.gridLayout, 6)

        # 筛选条件标题加粗
        font = self.label_12.font()
        font.setBold(True)
        self.label_12.setFont(font)

        # 目的路径和快捷按钮名称加粗
        font_bold = self.label_10.font()
        font_bold.setBold(True)
        self.label_10.setFont(font_bold)
        self.label_11.setFont(font_bold)

        # 源路径列表数据：[{路径, 修改时间, 名称包含, 名称不包含}, ...]
        self.source_items = []
        self._ignore_filter_change = False  # 加载条目时暂时屏蔽筛选条件变更

        # 改造UI
        self._build_source_list_ui()
        self._rebuild_filter_frame()
        self._move_filter_frame_into_grid()

        self.save_pushButton.clicked.connect(self.create_sc)
        self.reset_pushButton.clicked.connect(self.reset)
        self.close_pushButton.clicked.connect(self.close)
        self._load_server_list()

        # IP输入框变化时，自动生成快捷按钮名称
        self.linux_ip_lineEdit.textChanged.connect(self._on_ip_changed)

        # 创建时间下拉菜单的选项字典，因为编辑按钮时传入的是str，需要将str对应为下拉的索引
        self.time_dic = {}
        for index in range(self.time_comboBox.count()):
            text = self.time_comboBox.itemText(index)
            self.time_dic[text] = index

        # 临时文件路径：用户名变化时自动联动更新
        self.username_lineEdit.textChanged.connect(self._on_username_changed)
        if self.username_lineEdit.text():
            self.work_dir_lineEdit.setText(derive_home(self.username_lineEdit.text()))

        # 筛选条件变化 → 同步到当前选中条目
        self.time_comboBox.currentIndexChanged.connect(self._on_filter_changed)
        self.include_lineEdit.textChanged.connect(self._on_filter_changed)
        self.exclude_lineEdit.textChanged.connect(self._on_filter_changed)
        self.include_logic_group.buttonClicked.connect(self._on_filter_changed)
        self.exclude_logic_group.buttonClicked.connect(self._on_filter_changed)

        # 默认不添加条目，列表为空
        self.source_list.setCurrentRow(-1)

        # 调整 tab 顺序：按视觉从上到下、从左到右
        self._set_tab_order()

    def _set_tab_order(self):
        """设置 tab 顺序，确保按视觉从上到下、从左到右"""
        # 服务器信息区域
        self.setTabOrder(self.server_comboBox, self.linux_ip_lineEdit)
        self.setTabOrder(self.linux_ip_lineEdit, self.sshport_lineEdit)
        self.setTabOrder(self.sshport_lineEdit, self.username_lineEdit)
        self.setTabOrder(self.username_lineEdit, self.passwd_lineEdit)
        self.setTabOrder(self.passwd_lineEdit, self.work_dir_lineEdit)
        # 源路径列表 + 按钮
        self.setTabOrder(self.work_dir_lineEdit, self.source_list)
        self.setTabOrder(self.source_list, self.add_file_btn)
        self.setTabOrder(self.add_file_btn, self.add_dir_btn)
        self.setTabOrder(self.add_dir_btn, self.del_source_btn)
        # 筛选条件区域
        self.setTabOrder(self.del_source_btn, self.time_comboBox)
        self.setTabOrder(self.time_comboBox, self.include_lineEdit)
        self.setTabOrder(self.include_lineEdit, self.include_radio_and)
        self.setTabOrder(self.include_radio_and, self.include_radio_or)
        self.setTabOrder(self.include_radio_or, self.exclude_lineEdit)
        self.setTabOrder(self.exclude_lineEdit, self.exclude_radio_and)
        self.setTabOrder(self.exclude_radio_and, self.exclude_radio_or)
        # 目的路径 → 快捷按钮名称 → 底部按钮
        self.setTabOrder(self.exclude_radio_or, self.server_path_lineEdit)
        self.setTabOrder(self.server_path_lineEdit, self.sc_name_lineEdit)
        self.setTabOrder(self.sc_name_lineEdit, self.save_pushButton)
        self.setTabOrder(self.save_pushButton, self.reset_pushButton)
        self.setTabOrder(self.reset_pushButton, self.close_pushButton)

    def _build_source_list_ui(self):
        """将原来的源路径行改造成带标题的列表 + 添加/删除按钮"""
        # 从 gridLayout 中移除原来的源路径控件
        self.gridLayout.removeWidget(self.label_7)
        self.gridLayout.removeWidget(self.local_path_pushButton)
        self.label_7.setParent(None)
        self.label_7.deleteLater()
        self.local_path_pushButton.setParent(None)
        self.local_path_pushButton.deleteLater()

        # 标题
        self.source_title_label = QLabel("源路径")
        title_font = self.source_title_label.font()
        title_font.setBold(True)
        self.source_title_label.setFont(title_font)

        # 创建列表控件
        self.source_list = QListWidget()
        self.source_list.setObjectName("source_list")
        self.source_list.setMinimumHeight(80)
        self.source_list.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

        # 创建按钮
        self.add_file_btn = QPushButton("添加文件")
        self.add_file_btn.setObjectName("add_file_btn")
        self.add_dir_btn = QPushButton("添加文件夹")
        self.add_dir_btn.setObjectName("add_dir_btn")
        self.del_source_btn = QPushButton("删除")
        self.del_source_btn.setObjectName("del_source_btn")

        # 按钮布局
        btn_layout = QHBoxLayout()
        btn_layout.addWidget(self.add_file_btn)
        btn_layout.addWidget(self.add_dir_btn)
        btn_layout.addWidget(self.del_source_btn)
        btn_layout.addStretch()

        # 整体容器（标题 + 列表 + 按钮）
        container = QWidget()
        vbox = QVBoxLayout(container)
        vbox.setContentsMargins(0, 0, 0, 0)
        vbox.setSpacing(4)
        vbox.addWidget(self.source_title_label)
        vbox.addWidget(self.source_list)
        vbox.addLayout(btn_layout)

        # 插入到 gridLayout 第1行（frame 下面），跨2列
        self.gridLayout.addWidget(container, 1, 0, 1, 2)

        # 连接信号
        self.add_file_btn.clicked.connect(self._on_add_file)
        self.add_dir_btn.clicked.connect(self._on_add_dir)
        self.del_source_btn.clicked.connect(self._on_del_source)
        self.source_list.currentRowChanged.connect(self._on_source_selected)
        self.source_list.itemDoubleClicked.connect(self._on_source_double_clicked)

    def _on_add_file(self):
        """添加文件按钮：打开原生文件选择对话框"""
        from PyQt5.QtWidgets import QFileDialog
        paths, _ = QFileDialog.getOpenFileNames(self, "选择源文件", "", "")
        for path in paths:
            row = self._add_source_item(path)
            self.source_list.setCurrentRow(row)

    def _on_add_dir(self):
        """添加文件夹按钮：打开原生文件夹选择对话框"""
        from PyQt5.QtWidgets import QFileDialog
        path = QFileDialog.getExistingDirectory(self, "选择源文件夹")
        if path:
            row = self._add_source_item(path)
            self.source_list.setCurrentRow(row)

    def _on_source_double_clicked(self, item):
        """双击条目：重新选择路径（按原路径类型弹对应对话框）"""
        import os
        from PyQt5.QtWidgets import QFileDialog
        row = self.source_list.row(item)
        if row < 0:
            return
        old_path = self.source_items[row]['路径']
        default_dir = os.path.dirname(old_path)
        if os.path.isdir(old_path):
            path = QFileDialog.getExistingDirectory(self, "选择源文件夹", default_dir)
        else:
            file_path, _ = QFileDialog.getOpenFileName(self, "选择源文件", default_dir, "")
            path = file_path
        if path:
            self.source_items[row]['路径'] = path
            self._update_item_display(row)

    def _reset_target(self):
        """重置服务器目的路径控件"""
        self.server_path_lineEdit.clear()

    def create_sc(self):
        text_list = [
            self.linux_ip_lineEdit,
            self.username_lineEdit,
            self.passwd_lineEdit,
            self.sshport_lineEdit,
            self.server_path_lineEdit,
            self.sc_name_lineEdit
        ]
        # 每次点生成快捷方式按钮时，都先初始化所有输入框的样式
        self.source_list.setStyleSheet("")
        for t in text_list:
            t.setStyleSheet("")

        # 如果有输入框为空，则高亮显示
        for t in text_list:
            if not t.text().strip():
                t.setStyleSheet("QLineEdit { border: 2px solid red; }")
                return

        # 校验源路径列表
        valid_items = [item for item in self.source_items if item['路径']]
        if not valid_items:
            self.source_list.setStyleSheet("QListWidget { border: 2px solid red; }")
            self.parent.update_run_info("请至少添加一个源路径", "WARNING")
            return

        # 校验临时文件路径：必须是 Linux 绝对路径，不能填 Windows 路径
        if not validate_work_dir(self.work_dir_lineEdit):
            self.parent.update_run_info("临时文件路径必须是 Linux 绝对路径（/ 开头），不能填 Windows 路径", "WARNING")
            return

        # 将输入框内容保存到字典
        self.sc_cfg['指令类型'] = sc_class2str[self.__class__.__name__]
        self.sc_cfg['IP'] = self.linux_ip_lineEdit.text()
        self.sc_cfg['用户名'] = self.username_lineEdit.text()
        self.sc_cfg['密码'] = self.passwd_lineEdit.text()
        self.sc_cfg['端口'] = self.sshport_lineEdit.text()
        self.sc_cfg['源路径列表'] = valid_items[:]
        self.sc_cfg['服务器路径'] = self.server_path_lineEdit.text()
        self.sc_cfg['指令名称'] = self.sc_name_lineEdit.text()
        self.sc_cfg['临时文件路径'] = self.work_dir_lineEdit.text().strip()

        # 将快捷方式的配置内容传递给主窗口，区分编辑模式还是添加模式
        if self.parent:
            if hasattr(self, 'button_id'):
                self.parent.edit_button(self.sc_cfg, self.button_id)
            else:
                self.parent.add_button(self.sc_cfg)
        # 关闭对话框
        self.accept()

    def edit_sc(self, button_id):
        self.button_id = button_id  # 变为自己的属性，用于按下保存按钮时父窗口调用编辑按钮函数
        self._loading = True  # 加载中，防止 textChanged 覆盖名称
        sc_data = self.parent.sc_buttons[button_id]['config']
        self.linux_ip_lineEdit.setText(sc_data['IP'])
        self.sshport_lineEdit.setText(sc_data['端口'])
        self.username_lineEdit.setText(sc_data['用户名'])
        self.passwd_lineEdit.setText(sc_data['密码'])
        self.server_path_lineEdit.setText(sc_data['服务器路径'])
        self.sc_name_lineEdit.setText(sc_data['指令名称'])
        # 回显临时文件路径
        if '临时文件路径' in sc_data:
            self.work_dir_lineEdit.setText(sc_data['临时文件路径'])

        # 回显源路径列表（兼容旧版配置）
        self.source_items = []
        self.source_list.clear()
        if '源路径列表' in sc_data:
            for item in sc_data['源路径列表']:
                include = item.get('名称包含', {"关键词": [], "逻辑": "或"})
                exclude = item.get('名称不包含', {"关键词": [], "逻辑": "和"})
                # 兼容旧版：列表里可能还是"文件名包含"字符串
                if '文件名包含' in item and isinstance(item['文件名包含'], str):
                    include = item['文件名包含']
                self._add_source_item(
                    item.get('路径', ''),
                    item.get('修改时间', '全部'),
                    include,
                    exclude
                )
        elif '本地路径' in sc_data:
            # 兼容旧版单条配置
            modify_time = sc_data.get('修改时间', '全部')
            include = sc_data.get('文件名包含', '')
            self._add_source_item(sc_data['本地路径'], modify_time, include)

        if self.source_list.count() > 0:
            self.source_list.setCurrentRow(0)

        self._loading = False  # 加载完成

        # 重置后列表为空，不添加条目

