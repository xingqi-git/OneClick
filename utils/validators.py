# -*- coding: utf-8 -*-
"""通用输入校验"""

import re

# Windows 文件名非法字符
_INVALID_FILENAME_CHARS = re.compile(r'[\\/:*?"<>|]')


def has_invalid_filename_chars(name):
    """文件名是否含 Windows 非法字符：\\ / : * ? " < > |"""
    return bool(_INVALID_FILENAME_CHARS.search(name))
