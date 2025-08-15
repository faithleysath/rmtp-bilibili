# coding=utf-8
import json
import time
import urllib.request
import urllib.parse
import urllib.error
import http.cookiejar
import argparse
import hashlib
import sys

# --- 颜色定义 ---
class Colors:
    GREEN = '\033[92m'
    YELLOW = '\033[93m'
    RED = '\033[91m'
    CYAN = '\033[96m'
    ENDC = '\033[0m'
    BOLD = '\033[1m'

# 禁用Windows上的颜色，因为cmd不支持
if sys.platform == "win32":
    for attr in dir(Colors):
        if not attr.startswith("__"):
            setattr(Colors, attr, "")

# --- Bilibili API 常量 ---
APP_KEY = "aae92bc66f3edfab"
APP_SECRET = "af125a0d5279fd576c1b4418a3e8276d"
LIVEHIME_BUILD = "9343"
LIVEHIME_VERSION = "7.17.0.9343"

# --- 配置和工具函数 ---
CONFIG_FILE = "bili_config.json"

def save_cookies(cookies):
    """保存cookies到文件"""
    with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
        json.dump(cookies, f, ensure_ascii=False, indent=4)

def load_cookies():
    """从文件加载cookies"""
    try:
        with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}

def dict_to_cookie_str(cookie_dict):
    """将字典转换为cookie字符串"""
    return '; '.join([f"{k}={v}" for k, v in cookie_dict.items()])

def get_qr_code_image_url(data_str: str):
    """通过API将字符串转换为二维码图片的URL"""
    base_url = "https://api.qrtool.cn/"
    params = {
        "text": data_str,
        "size": 200,
        "level": "M"
    }
    return f"{base_url}?{urllib.parse.urlencode(params)}"

def sign_data(data: dict):
    """对B站API数据进行签名"""
    data.update({
        "ts": str(int(time.time())),
        "build": LIVEHIME_BUILD,
        "version": LIVEHIME_VERSION,
        "appkey": APP_KEY,
    })
    sorted_data = dict(sorted(data.items()))
    query = urllib.parse.urlencode(sorted_data) + APP_SECRET
    sign = hashlib.md5(query.encode('utf-8')).hexdigest()
    sorted_data["sign"] = sign
    return sorted_data

# --- Bilibili API 客户端 ---
class BilibiliClient:
    BASE_HEADERS = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36 Edg/123.0.0.0",
        "Referer": "https://link.bilibili.com/p/center/index",
        "Origin": "https://link.bilibili.com",
    }

    def __init__(self):
        self.cookies = load_cookies()
        self.csrf = self.cookies.get("bili_jct", "")
        self.room_id = None

    def _request(self, url, data=None, headers=None, method='POST'):
        full_headers = self.BASE_HEADERS.copy()
        if self.cookies:
            full_headers["Cookie"] = dict_to_cookie_str(self.cookies)
        if headers:
            full_headers.update(headers)

        req_data = urllib.parse.urlencode(data).encode('utf-8') if data else None
        req = urllib.request.Request(url, data=req_data, headers=full_headers, method=method)
        
        try:
            with urllib.request.urlopen(req) as response:
                return json.loads(response.read().decode('utf-8'))
        except urllib.error.URLError as e:
            print(f"{Colors.RED}请求失败: {e}{Colors.ENDC}")
            if isinstance(e, urllib.error.HTTPError):
                try:
                    print(f"{Colors.YELLOW}服务器响应: {e.read().decode('utf-8', errors='ignore')}{Colors.ENDC}")
                except Exception:
                    pass
            return None

    def is_login(self):
        if not self.cookies:
            return False
        url = "https://api.bilibili.com/x/web-interface/nav"
        res = self._request(url, method='GET')
        return res and res.get("code") == 0 and res.get("data", {}).get("isLogin")

    def login(self):
        if self.is_login():
            print(f"{Colors.GREEN}检测到有效登录，已跳过登录。{Colors.ENDC}")
            return True

        print(f"{Colors.YELLOW}正在获取登录二维码...{Colors.ENDC}")
        generate_url = 'https://passport.bilibili.com/x/passport-login/web/qrcode/generate'
        res = self._request(generate_url, method='GET')
        if not res or res['code'] != 0:
            print(f"{Colors.RED}获取二维码失败。{Colors.ENDC}")
            return False
        
        data = res['data']
        qrcode_key = data['qrcode_key']
        qr_url = data['url']
        
        print("请在浏览器中打开以下链接，然后使用Bilibili手机客户端扫描二维码登录：")
        print(f"{Colors.CYAN}{get_qr_code_image_url(qr_url)}{Colors.ENDC}")

        poll_url = f'https://passport.bilibili.com/x/passport-login/web/qrcode/poll?qrcode_key={qrcode_key}'
        while True:
            poll_res = self._request(poll_url, method='GET')
            if not poll_res: return False
            
            code = poll_res['data']['code']
            if code == 0:
                print(f"{Colors.GREEN}登录成功！{Colors.ENDC}")
                cookie_jar = http.cookiejar.CookieJar()
                handler = urllib.request.HTTPCookieProcessor(cookie_jar)
                opener = urllib.request.build_opener(handler)
                req = urllib.request.Request(poll_res['data']['url'], headers=self.BASE_HEADERS)
                opener.open(req)
                
                new_cookies = {cookie.name: cookie.value for cookie in cookie_jar}
                self.cookies = new_cookies
                self.csrf = self.cookies.get("bili_jct", "")
                save_cookies(self.cookies)
                return True
            elif code == 86038:
                print(f"{Colors.RED}二维码已失效，请重新运行脚本。{Colors.ENDC}")
                return False
            elif code == 86090:
                print(f"{Colors.YELLOW}已扫描，请在手机上确认登录...{Colors.ENDC}")
            time.sleep(3)

    def _get_room_id(self):
        if self.room_id: return self.room_id
        
        user_id = self.cookies.get('DedeUserID')
        if not user_id:
            print(f"{Colors.RED}Cookies中缺少DedeUserID，请重新登录。{Colors.ENDC}")
            return None

        url = f"https://api.live.bilibili.com/room/v2/Room/room_id_by_uid?uid={user_id}"
        res = self._request(url, method='GET')
        if res and res.get("code") == 0:
            self.room_id = res.get("data").get("room_id")
            return self.room_id
        print(f"{Colors.RED}获取直播间号失败，请检查是否已开通直播间。{Colors.ENDC}")
        return None

    def start_stream(self):
        if not self.is_login():
            print(f"{Colors.RED}请先登录。{Colors.ENDC}")
            if not self.login(): return

        room_id = self._get_room_id()
        if not room_id: return

        info_url = f"https://api.live.bilibili.com/room/v1/Room/get_info?room_id={room_id}"
        info_res = self._request(info_url, method='GET')
        if not info_res or info_res['code'] != 0:
            print(f"{Colors.RED}获取直播间信息失败。{Colors.ENDC}")
            return
        
        room_info = info_res['data']
        print(f"\n操作直播间: {Colors.CYAN}{room_info.get('title', 'N/A')}{Colors.ENDC} (ID: {Colors.CYAN}{room_info.get('room_id', 'N/A')}{Colors.ENDC})")

        if room_info['live_status'] == 1:
            print(f"{Colors.YELLOW}直播已经开启。推流码仅在开播时返回，无法重复获取。{Colors.ENDC}")
            print(f"{Colors.YELLOW}如需刷新推流码，请先下播再重新开播。{Colors.ENDC}")
            return

        print(f"{Colors.YELLOW}当前未开播，正在尝试开启直播并获取推流码...{Colors.ENDC}")
        start_url = "https://api.live.bilibili.com/room/v1/Room/startLive"
        start_data = {
            "room_id": room_id, "platform": "pc_link", "area_v2": 372,
            "csrf_token": self.csrf, "csrf": self.csrf,
        }
        signed_start_data = sign_data(start_data)
        start_res = self._request(start_url, data=signed_start_data)
        
        if start_res and start_res.get('code') == 0:
            print(f"{Colors.GREEN}开播成功！{Colors.ENDC}")
            rtmp_data = start_res.get("data", {}).get("rtmp", {})
            addr = rtmp_data.get("addr")
            code = rtmp_data.get("code")
            if addr and code:
                print("\n--- 推流信息 ---")
                print(f"服务器地址: {Colors.CYAN}{addr}{Colors.ENDC}")
                print(f"推流码: {Colors.CYAN}{code}{Colors.ENDC}")
                print("----------------\n")
            else:
                print(f"{Colors.YELLOW}开播成功，但未能从返回信息中获取推流码。{Colors.ENDC}")
        else:
            message = start_res.get('msg', '未知错误') if start_res else '请求失败'
            print(f"{Colors.RED}开播失败: {message}{Colors.ENDC}")
            if start_res and "qr" in (start_res.get("data") or {}):
                print(f"{Colors.YELLOW}需要人脸识别，请在浏览器中打开以下链接扫描二维码：{Colors.ENDC}")
                print(f"{Colors.CYAN}{get_qr_code_image_url(start_res['data']['qr'])}{Colors.ENDC}")

    def check_status(self):
        print(f"\n{Colors.BOLD}--- 状态检查 ---{Colors.ENDC}")
        if not self.is_login():
            print(f"登录状态: {Colors.RED}未登录{Colors.ENDC}")
            print(f"{Colors.BOLD}----------------{Colors.ENDC}\n")
            return

        print(f"登录状态: {Colors.GREEN}已登录{Colors.ENDC}")
        
        room_id = self._get_room_id()
        if not room_id:
            print(f"{Colors.BOLD}----------------{Colors.ENDC}\n")
            return

        info_url = f"https://api.live.bilibili.com/room/v1/Room/get_info?room_id={room_id}"
        info_res = self._request(info_url, method='GET')
        if not info_res or info_res['code'] != 0:
            print(f"{Colors.RED}获取直播间信息失败。{Colors.ENDC}")
            print(f"{Colors.BOLD}----------------{Colors.ENDC}\n")
            return
        
        room_info = info_res['data']
        live_status_text = f"{Colors.GREEN}直播中{Colors.ENDC}" if room_info.get('live_status') == 1 else f"{Colors.YELLOW}未开播{Colors.ENDC}"
        
        print(f"直播间标题: {Colors.CYAN}{room_info.get('title', 'N/A')}{Colors.ENDC}")
        print(f"直播间ID: {Colors.CYAN}{room_info.get('room_id', 'N/A')}{Colors.ENDC}")
        print(f"当前分区: {Colors.CYAN}{room_info.get('parent_area_name', 'N/A')} -> {room_info.get('area_name', 'N/A')}{Colors.ENDC}")
        print(f"直播状态: {live_status_text}")
        print(f"{Colors.BOLD}----------------{Colors.ENDC}\n")

    def stop_stream(self):
        if not self.is_login():
            print(f"{Colors.RED}请先登录。{Colors.ENDC}")
            if not self.login(): return

        room_id = self._get_room_id()
        if not room_id: return

        stop_url = "https://api.live.bilibili.com/room/v1/Room/stopLive"
        stop_data = {
            "room_id": room_id, "platform": "pc_link",
            "csrf_token": self.csrf, "csrf": self.csrf,
        }
        signed_stop_data = sign_data(stop_data)
        stop_res = self._request(stop_url, data=signed_stop_data)
        
        if stop_res and stop_res['code'] == 0:
            print(f"{Colors.GREEN}下播成功！{Colors.ENDC}")
        else:
            message = stop_res.get('msg', '可能当前并未开播') if stop_res else '请求失败'
            print(f"{Colors.RED}下播失败: {message}{Colors.ENDC}")

    def _get_area_list(self):
        url = "https://api.live.bilibili.com/room/v1/Area/getList"
        res = self._request(url, method='GET')
        if res and res.get('code') == 0:
            return res.get('data')
        print(f"{Colors.RED}获取分区列表失败。{Colors.ENDC}")
        return None

    def _select_area_interactive(self):
        area_data = self._get_area_list()
        if not area_data: return None

        print(f"\n{Colors.BOLD}--- 请选择主分区 ---{Colors.ENDC}")
        for i, main_area in enumerate(area_data):
            print(f"{i + 1}: {main_area['name']}")
        
        try:
            main_choice_str = input("请输入主分区序号: ")
            if not main_choice_str: return None
            main_choice = int(main_choice_str) - 1
            if not 0 <= main_choice < len(area_data):
                print(f"{Colors.RED}无效的序号。{Colors.ENDC}")
                return None
        except (ValueError, IndexError):
            print(f"{Colors.RED}无效的输入。{Colors.ENDC}")
            return None

        selected_main_area = area_data[main_choice]
        
        print(f"\n{Colors.BOLD}--- 请选择 '{selected_main_area['name']}' 下的子分区 ---{Colors.ENDC}")
        sub_areas = selected_main_area['list']
        for i, sub_area in enumerate(sub_areas):
            print(f"{i + 1}: {sub_area['name']}")

        try:
            sub_choice_str = input("请输入子分区序号: ")
            if not sub_choice_str: return None
            sub_choice = int(sub_choice_str) - 1
            if not 0 <= sub_choice < len(sub_areas):
                print(f"{Colors.RED}无效的序号。{Colors.ENDC}")
                return None
        except (ValueError, IndexError):
            print(f"{Colors.RED}无效的输入。{Colors.ENDC}")
            return None
            
        selected_sub_area = sub_areas[sub_choice]
        print(f"您选择了: {Colors.CYAN}{selected_main_area['name']} -> {selected_sub_area['name']}{Colors.ENDC} (ID: {Colors.CYAN}{selected_sub_area['id']}{Colors.ENDC})")
        return int(selected_sub_area['id'])

    def update_room_info(self, title=None, area_id=None, interactive_area=False):
        if not title and not area_id and not interactive_area:
            print(f"{Colors.RED}错误：请至少提供 --title 或 --area-id 参数，或使用交互模式。{Colors.ENDC}")
            return
        
        if interactive_area:
            area_id = self._select_area_interactive()
            if not area_id:
                print(f"{Colors.YELLOW}未选择分区，操作取消。{Colors.ENDC}")
                return

        if not self.is_login():
            print(f"{Colors.RED}请先登录。{Colors.ENDC}")
            if not self.login(): return

        room_id = self._get_room_id()
        if not room_id: return

        update_url = "https://api.live.bilibili.com/room/v1/Room/update"
        payload = {
            "room_id": room_id, "platform": "pc_link",
            "csrf_token": self.csrf, "csrf": self.csrf,
        }

        action_msg = ""
        if title:
            payload['title'] = title
            action_msg = f"标题为 '{title}'"
        elif area_id:
            payload['area_id'] = area_id
            action_msg = f"分区ID为 '{area_id}'"
        
        res = self._request(update_url, data=payload)

        if res and res.get('code') == 0:
            print(f"{Colors.GREEN}成功更新直播间信息: {action_msg}{Colors.ENDC}")
        else:
            message = res.get('msg', '未知错误') if res else '请求失败'
            print(f"{Colors.RED}更新失败: {message}{Colors.ENDC}")

# --- 主程序入口 ---
def main():
    parser = argparse.ArgumentParser(description="Bilibili直播辅助工具 (原生库版)")
    subparsers = parser.add_subparsers(dest="command", help="可用命令")

    subparsers.add_parser("start", help="自动开启直播并获取推流码")
    subparsers.add_parser("stop", help="自动停止直播")
    subparsers.add_parser("status", help="检查当前登录和直播状态")
    
    update_parser = subparsers.add_parser("update", help="更新直播间信息")
    update_group = update_parser.add_mutually_exclusive_group()
    update_group.add_argument("--title", type=str, help="设置新的直播间标题")
    update_group.add_argument("--area-id", type=int, help="通过ID设置新的分区")
    update_group.add_argument("--select-area", action="store_true", help="通过交互式菜单选择新分区")

    subparsers.add_parser("login", help="手动登录或刷新登录状态")

    args = parser.parse_args()
    client = BilibiliClient()

    if args.command == "start":
        client.start_stream()
    elif args.command == "stop":
        client.stop_stream()
    elif args.command == "status":
        client.check_status()
    elif args.command == "update":
        client.update_room_info(title=args.title, area_id=args.area_id, interactive_area=args.select_area)
    elif args.command == "login":
        client.login()
    else:
        while True:
            print(f"\n{Colors.BOLD}请选择操作:{Colors.ENDC}")
            print("1. 开播并获取推流码")
            print("2. 下播")
            print("3. 检查状态")
            print("4. 更新信息")
            print("5. 重新登录")
            print("0. 退出")
            choice = input("请输入选项: ")
            if choice == '1':
                client.start_stream()
            elif choice == '2':
                client.stop_stream()
            elif choice == '3':
                client.check_status()
            elif choice == '4':
                print("  a) 修改标题")
                print("  b) 修改分区")
                sub_choice = input("  请选择: ").lower()
                if sub_choice == 'a':
                    title = input("  请输入新标题: ")
                    client.update_room_info(title=title)
                elif sub_choice == 'b':
                    client.update_room_info(interactive_area=True)
                else:
                    print(f"{Colors.RED}无效的子选项。{Colors.ENDC}")
            elif choice == '5':
                client.login()
            elif choice == '0':
                break
            else:
                print(f"{Colors.RED}无效选项，请重新输入。{Colors.ENDC}")

if __name__ == "__main__":
    main()
