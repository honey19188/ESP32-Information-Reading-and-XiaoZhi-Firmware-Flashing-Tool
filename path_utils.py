"""
路径工具 - 处理打包后的可执行文件路径问题
"""
import os
import sys
import inspect

def get_app_dir():
    """获取应用程序所在目录（固定为 F:\小智方案）"""
    return r"F:\小智方案"

def get_firmware_dir():
    """获取固件目录"""
    return os.path.join(get_app_dir(), 'firmware')

def get_resource_path(relative_path):
    """获取资源文件的绝对路径"""
    app_dir = get_app_dir()
    return os.path.join(app_dir, relative_path)
