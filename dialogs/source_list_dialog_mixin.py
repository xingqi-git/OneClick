# -*- coding: utf-8 -*-
"""获取文件 / 发送文件对话框的共享逻辑（源路径列表、筛选条件编辑区、服务器下拉联动）。

这两个对话框此前把这些逻辑逐行复制成两份，改一处必须同步另一处，已经出现过漂移。
现在收敛为一份 mixin：

- 宿主类在 __init__ 中调用 _load_server_list()；
- 宿主类实现 _reset_target()（各自的目的路径控件重置）与各自的添加入口
  （获取文件用 _on_add_source，发送文件用 _on_add_file/_on_add_dir）及双击编辑；
- 宿主类需提供同名控件：server_comboBox、linux_ip_lineEdit、sshport_lineEdit、
  username_lineEdit、passwd_lineEdit、work_dir_lineEdit、sc_name_lineEdit、
  source_list、source_items、time_comboBox、time_dic、include_lineEdit、
  exclude_lineEdit、include_radio_and、include_radio_or、exclude_radio_and、
  exclude_radio_or、label_9、filename_lineEdit、label_12、frame、verticalLayout、
  gridLayout_2，以及 _ignore_filter_change、_loading 标志。
"""

from PyQt5.QtWidgets import (QLabel, QLineEdit, QWidget, QHBoxLayout,
                             QRadioButton, QButtonGroup, QListWidgetItem)

from dialogs.base_dialog import sc_class2str
from utils.config_schema import derive_home


class SourceListDialogMixin(object):
    """获取文件 / 发送文件对话框的共享实现"""

    # ---------- 服务器下拉 ----------
    def _load_server_list(self):
        """把服务器列表填入下拉框，默认不选中"""
        for server in self.parent.servers_cfg:
            self.server_comboBox.addItem(server['服务器名称'], server)
        self.server_comboBox.setCurrentIndex(-1)
        self.server_comboBox.activated.connect(self.select_server)

    def select_server(self, index):
        data = self.server_comboBox.currentData()
        self.linux_ip_lineEdit.setText(data['IP'])
        self.sshport_lineEdit.setText(data['端口'])
        self.username_lineEdit.setText(data['用户名'])
        self.passwd_lineEdit.setText(data['密码'])
        self.sc_name_lineEdit.setText(
            f'{sc_class2str[self.__class__.__name__]}：' + self.server_comboBox.currentText())
        self.work_dir_lineEdit.setText(derive_home(data['用户名']))

    def _on_ip_changed(self, ip):
        """手动填写 IP 时，自动生成快捷按钮名称"""
        if getattr(self, '_loading', False):
            return
        if self.server_comboBox.currentIndex() != -1:
            return
        if ip.strip():
            self.sc_name_lineEdit.setText(f'{sc_class2str[self.__class__.__name__]}：{ip}')
        else:
            self.sc_name_lineEdit.clear()

    def _on_username_changed(self, username):
        """用户名变化时自动更新临时文件路径"""
        if username:
            self.work_dir_lineEdit.setText(derive_home(username))

    # ---------- 筛选条件编辑区 ----------
    def _rebuild_filter_frame(self):
        """重建筛选条件 frame：修改时间 + 名称包含 + 名称不包含"""
        self.gridLayout_2.removeWidget(self.label_9)
        self.gridLayout_2.removeWidget(self.filename_lineEdit)
        self.label_9.setParent(None)
        self.label_9.deleteLater()
        self.filename_lineEdit.setParent(None)
        self.filename_lineEdit.deleteLater()

        # ---- 名称包含行 ----
        self.label_include = QLabel("名称包含")
        self.include_lineEdit = QLineEdit()
        self.include_lineEdit.setPlaceholderText("多个关键词用 / 分隔")

        include_logic_widget = QWidget()
        include_logic_layout = QHBoxLayout(include_logic_widget)
        include_logic_layout.setContentsMargins(0, 0, 0, 0)
        include_logic_layout.setSpacing(6)
        include_logic_label = QLabel("逻辑：")
        self.include_radio_and = QRadioButton("和")
        self.include_radio_or = QRadioButton("或")
        self.include_radio_or.setChecked(True)
        self.include_logic_group = QButtonGroup(self)
        self.include_logic_group.addButton(self.include_radio_and)
        self.include_logic_group.addButton(self.include_radio_or)
        include_logic_layout.addWidget(include_logic_label)
        include_logic_layout.addWidget(self.include_radio_and)
        include_logic_layout.addWidget(self.include_radio_or)

        include_row_widget = QWidget()
        include_row_layout = QHBoxLayout(include_row_widget)
        include_row_layout.setContentsMargins(0, 0, 0, 0)
        include_row_layout.setSpacing(8)
        include_row_layout.addWidget(self.include_lineEdit, 1)
        include_row_layout.addWidget(include_logic_widget)

        self.gridLayout_2.addWidget(self.label_include, 2, 0, 1, 1)
        self.gridLayout_2.addWidget(include_row_widget, 2, 1, 1, 1)

        # ---- 名称不包含行 ----
        self.label_exclude = QLabel("名称不包含")
        self.exclude_lineEdit = QLineEdit()
        self.exclude_lineEdit.setPlaceholderText("多个关键词用 / 分隔")

        exclude_logic_widget = QWidget()
        exclude_logic_layout = QHBoxLayout(exclude_logic_widget)
        exclude_logic_layout.setContentsMargins(0, 0, 0, 0)
        exclude_logic_layout.setSpacing(6)
        exclude_logic_label = QLabel("逻辑：")
        self.exclude_radio_and = QRadioButton("和")
        self.exclude_radio_or = QRadioButton("或")
        self.exclude_radio_and.setChecked(True)
        self.exclude_logic_group = QButtonGroup(self)
        self.exclude_logic_group.addButton(self.exclude_radio_and)
        self.exclude_logic_group.addButton(self.exclude_radio_or)
        exclude_logic_layout.addWidget(exclude_logic_label)
        exclude_logic_layout.addWidget(self.exclude_radio_and)
        exclude_logic_layout.addWidget(self.exclude_radio_or)

        exclude_row_widget = QWidget()
        exclude_row_layout = QHBoxLayout(exclude_row_widget)
        exclude_row_layout.setContentsMargins(0, 0, 0, 0)
        exclude_row_layout.setSpacing(8)
        exclude_row_layout.addWidget(self.exclude_lineEdit, 1)
        exclude_row_layout.addWidget(exclude_logic_widget)

        self.gridLayout_2.addWidget(self.label_exclude, 3, 0, 1, 1)
        self.gridLayout_2.addWidget(exclude_row_widget, 3, 1, 1, 1)

        # 内边距与服务器信息边框保持一致
        self.gridLayout_2.setContentsMargins(8, 8, 8, 8)
        self.gridLayout_2.setVerticalSpacing(6)

    def _move_filter_frame_into_grid(self):
        """将筛选条件 frame 移到 gridLayout 中，放在源路径列表下面、目的路径上面"""
        self.verticalLayout.removeWidget(self.frame)
        self.gridLayout.addWidget(self.frame, 2, 0, 1, 2)

    def _refresh_filter_title(self, row):
        if row < 0:
            self.label_12.setText("源路径筛选条件")
        else:
            self.label_12.setText(f"第{row + 1}号源路径筛选条件")

    # ---------- 源路径列表 ----------
    def _update_item_display(self, row):
        if row < 0 or row >= len(self.source_items):
            return
        item = self.source_list.item(row)
        path = self.source_items[row]['路径']
        display = f"{row + 1}. {path}" if path else f"{row + 1}. (未设置路径，请双击编辑)"
        item.setText(display)
        item.setToolTip(path)

    def _refresh_all_item_numbers(self):
        for i in range(len(self.source_items)):
            self._update_item_display(i)

    def _add_source_item(self, path, modify_time="全部", include=None, exclude=None):
        if include is None:
            include = {"关键词": [], "逻辑": "或"}
        if exclude is None:
            exclude = {"关键词": [], "逻辑": "和"}
        item_data = {
            '路径': path,
            '修改时间': modify_time,
            '名称包含': include,
            '名称不包含': exclude
        }
        self.source_items.append(item_data)
        item = QListWidgetItem("")
        self.source_list.addItem(item)
        row = len(self.source_items) - 1
        self._update_item_display(row)
        return row

    def _on_del_source(self):
        row = self.source_list.currentRow()
        if row < 0:
            return
        if len(self.source_items) <= 1:
            return
        self.source_items.pop(row)
        self.source_list.takeItem(row)
        self._refresh_all_item_numbers()
        if row >= len(self.source_items):
            row = len(self.source_items) - 1
        self.source_list.setCurrentRow(row)

    def _on_source_selected(self, row):
        if row < 0 or row >= len(self.source_items):
            return
        self._ignore_filter_change = True
        item = self.source_items[row]
        if item['修改时间'] in self.time_dic:
            self.time_comboBox.setCurrentIndex(self.time_dic[item['修改时间']])
        else:
            self.time_comboBox.setCurrentIndex(0)

        inc = item.get('名称包含', {"关键词": [], "逻辑": "或"})
        self.include_lineEdit.setText(
            "/".join(inc.get('关键词', [])) if isinstance(inc, dict) else (inc if inc else ""))
        if isinstance(inc, dict):
            if inc.get('逻辑') == '和':
                self.include_radio_and.setChecked(True)
            else:
                self.include_radio_or.setChecked(True)
        else:
            self.include_radio_or.setChecked(True)

        exc = item.get('名称不包含', {"关键词": [], "逻辑": "和"})
        self.exclude_lineEdit.setText(
            "/".join(exc.get('关键词', [])) if isinstance(exc, dict) else "")
        if isinstance(exc, dict):
            if exc.get('逻辑') == '和':
                self.exclude_radio_and.setChecked(True)
            else:
                self.exclude_radio_or.setChecked(True)
        else:
            self.exclude_radio_and.setChecked(True)

        self._refresh_filter_title(row)
        self._ignore_filter_change = False

    def _on_filter_changed(self):
        if self._ignore_filter_change:
            return
        row = self.source_list.currentRow()
        if row < 0 or row >= len(self.source_items):
            return

        inc_text = self.include_lineEdit.text().strip()
        inc_keywords = [k.strip() for k in inc_text.split("/") if k.strip()]
        inc_logic = "和" if self.include_radio_and.isChecked() else "或"
        self.source_items[row]['名称包含'] = {"关键词": inc_keywords, "逻辑": inc_logic}

        exc_text = self.exclude_lineEdit.text().strip()
        exc_keywords = [k.strip() for k in exc_text.split("/") if k.strip()]
        exc_logic = "和" if self.exclude_radio_and.isChecked() else "或"
        self.source_items[row]['名称不包含'] = {"关键词": exc_keywords, "逻辑": exc_logic}

        self.source_items[row]['修改时间'] = self.time_comboBox.currentText()

    # ---------- 重置 ----------
    def reset(self):
        """重置连接字段与源路径列表；目的路径由宿主类的 _reset_target 处理"""
        self.server_comboBox.setCurrentIndex(-1)
        self.linux_ip_lineEdit.clear()
        self.username_lineEdit.clear()
        self.passwd_lineEdit.clear()
        self.sshport_lineEdit.clear()
        self.work_dir_lineEdit.clear()
        self.sc_name_lineEdit.clear()
        self._reset_target()
        self.source_items = []
        self.source_list.clear()
        self.time_comboBox.setCurrentIndex(0)
        self.include_lineEdit.clear()
        self.exclude_lineEdit.clear()
        self.include_radio_or.setChecked(True)
        self.exclude_radio_and.setChecked(True)

    def _reset_target(self):
        """重置目的路径相关控件（由宿主类实现）"""
        raise NotImplementedError
