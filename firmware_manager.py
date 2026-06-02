"""
固件管理器 - 处理小智固件下载和管理
"""
import os
import ssl
import urllib.request
import zipfile
import threading
import json
from path_utils import get_firmware_dir, get_resource_path

class FirmwareManager:
    def __init__(self, app):
        self.app = app
        self.esptool_manager = app.esptool_manager
    
    def scan_firmware_dir(self):
        """扫描固件目录"""
        self.app.log_message("system", "正在扫描固件目录...")
        
        self.esptool_manager.firmware_files = []
        self.esptool_manager.firmware_category = {}
        
        firmware_dir = get_firmware_dir()
        if not os.path.exists(firmware_dir):
            os.makedirs(firmware_dir)
            return
        
        for chip_dir in os.listdir(firmware_dir):
            chip_path = os.path.join(firmware_dir, chip_dir)
            if os.path.isdir(chip_path):
                for file in os.listdir(chip_path):
                    if file.endswith('.bin') or file.endswith('.zip'):
                        full_path = os.path.join(chip_path, file)
                        display_name = f"[{chip_dir.upper()}] {file}"
                        self.esptool_manager.firmware_files.append((display_name, full_path))
                        if chip_dir not in self.esptool_manager.firmware_category:
                            self.esptool_manager.firmware_category[chip_dir] = []
                        self.esptool_manager.firmware_category[chip_dir].append((display_name, full_path))
        
        display_values = [item[0] for item in self.esptool_manager.firmware_files]
        self.esptool_manager.firmware_combo['values'] = display_values
        
        if self.esptool_manager.firmware_files:
            self.esptool_manager.firmware_combo.current(0)
            self.esptool_manager.firmware_path.set(self.esptool_manager.firmware_files[0][1])
        
        self.app.log_message("system", f"找到 {len(self.esptool_manager.firmware_files)} 个固件文件，共 {len(self.esptool_manager.firmware_category)} 个型号")
    
    def download_micropython(self):
        """下载小智固件"""
        chip = self.esptool_manager.micropython_chip_var.get()
        version = self.esptool_manager.micropython_version_var.get()
        
        self.app.log_message("system", f"正在获取固件链接: {chip} {version}")
        
        threading.Thread(target=self.download_thread, args=(chip, version), daemon=True).start()
    
    def get_available_firmwares(self, version):
        """获取指定版本的可用固件列表"""
        try:
            ssl_context = ssl._create_unverified_context()
            opener = urllib.request.build_opener(urllib.request.HTTPSHandler(context=ssl_context))
            urllib.request.install_opener(opener)
            
            # 使用 GitHub API 获取 release 信息
            api_url = f"https://api.github.com/repos/78/xiaozhi-esp32/releases/tags/{version}"
            request = urllib.request.Request(
                api_url,
                headers={'User-Agent': 'Mozilla/5.0'}
            )
            
            with urllib.request.urlopen(request, timeout=10, context=ssl_context) as response:
                data = json.loads(response.read().decode('utf-8'))
                
                assets = data.get('assets', [])
                available_firmwares = []
                
                for asset in assets:
                    name = asset['name']
                    if name.endswith('.zip'):
                        available_firmwares.append({
                            'name': name,
                            'url': asset['browser_download_url'],
                            'size': asset['size']
                        })
                
                return available_firmwares
                
        except Exception as e:
            self.app.log_message("error", f"获取固件列表失败: {str(e)}")
            return []
    
    def find_matching_firmware(self, chip, available_firmwares):
        """查找匹配芯片的固件"""
        chip_lower = chip.lower()
        
        for firmware in available_firmwares:
            name_lower = firmware['name'].lower()
            
            # 尝试匹配芯片型号
            if chip_lower in name_lower:
                return firmware
            
            # 更宽松的匹配
            if 'esp32s3' in chip_lower and 'esp32s3' in name_lower:
                return firmware
            if 'esp32c3' in chip_lower and 'esp32c3' in name_lower:
                return firmware
            if 'esp32c6' in chip_lower and 'esp32c6' in name_lower:
                return firmware
            if 'esp32' in chip_lower and 'esp32' in name_lower and 's3' not in name_lower and 'c3' not in name_lower and 'c6' not in name_lower:
                return firmware
        
        # 如果没有找到匹配的，返回第一个可用的
        if available_firmwares:
            self.app.log_message("system", f"未找到 {chip} 专用固件，尝试第一个可用固件")
            return available_firmwares[0]
        
        return None
    
    def download_thread(self, chip, version):
        """下载线程"""
        try:
            if version == "latest":
                version = "v2.2.6"
            
            # 获取可用固件列表
            self.app.log_message("system", "正在获取可用固件列表...")
            available_firmwares = self.get_available_firmwares(version)
            
            if not available_firmwares:
                self.app.log_message("error", "未找到可用的固件")
                self.esptool_manager.micropython_status_var.set("下载失败")
                return
            
            # 查找匹配的固件
            firmware = self.find_matching_firmware(chip, available_firmwares)
            
            if not firmware:
                self.app.log_message("error", f"未找到 {chip} 的固件")
                self.esptool_manager.micropython_status_var.set("下载失败")
                return
            
            url = firmware['url']
            filename = firmware['name']
            
            self.app.log_message("system", f"找到固件: {filename}")
            
            # 准备下载
            chip_dir = get_resource_path(os.path.join("firmware", chip))
            if not os.path.exists(chip_dir):
                os.makedirs(chip_dir)
            
            save_path = os.path.join(chip_dir, filename)
            
            self.esptool_manager.micropython_file_var.set(save_path)
            self.esptool_manager.micropython_status_var.set("正在下载...")
            
            # 下载固件
            self.download_file(url, save_path)
            
            self.esptool_manager.mp_progress['value'] = 100
            self.esptool_manager.micropython_status_var.set("下载完成")
            self.app.log_message("success", f"固件下载完成: {save_path}")
            
            # 刷新固件列表
            self.scan_firmware_dir()
            
        except Exception as e:
            self.esptool_manager.micropython_status_var.set("下载失败")
            self.app.log_message("error", f"下载失败: {str(e)}")
    
    def download_file(self, url, save_path):
        """下载文件"""
        ssl_context = ssl._create_unverified_context()
        opener = urllib.request.build_opener(urllib.request.HTTPSHandler(context=ssl_context))
        urllib.request.install_opener(opener)
        
        def progress_callback(block_num, block_size, total_size):
            if total_size > 0:
                percent = min(100, int(block_num * block_size * 100 / total_size))
                self.esptool_manager.mp_progress['value'] = percent
                self.esptool_manager.micropython_status_var.set(f"下载中... {percent}%")
        
        urllib.request.urlretrieve(url, save_path, reporthook=progress_callback)
