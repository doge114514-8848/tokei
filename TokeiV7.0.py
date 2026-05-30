import asyncio
import websockets
import json
import re
import base64
import os
import io
import random
import time
from datetime import datetime
from PIL import Image, ImageDraw, ImageFont
from concurrent.futures import ThreadPoolExecutor
import sys

# ======================== 核心参数配置 ========================
RANDOM_ROOT_DIR = r"F:\随机"
IMAGE_ROOT_DIR = r"F:\CHP6"
DATA_WPAC = r"F:\PHJ\xrq_wpac_merged"
CSV_WPAC = r"F:\PHJ\WPAC_ACE_Daily.csv"
DATA_NATL = r"F:\PHJ\bst_natl_merged"
CSV_NATL = r"F:\PHJ\NATL_ACE_Daily.csv"
HEAT_ROOT_DIR = r"F:\HEAT"
ROOT_223_DIR = r"F:\223"
ROOT_EKU_DIR = r"F:\eku"
ACTIVE_DATA_FOLDER = r'F:/tokei/nhem_merged'
ACTIVE_ICON_FOLDER = r'F:/tokei/TC_ICON'
ACTIVE_NAME_CSV_PATH = r'F:/tokei/TC_Names.csv'

RANDOM_SUB_DIRS = {
    "CMA搞笑合集": r"\CMA搞笑合集",
    "BHH": r"\随机BHH语录",
    "随机吧务语录": r"\随机吧务语录",
    "随机理可表情包": r"\随机理可表情包",
    "随机气旋美图": r"\随机气旋美图",
}

NAPCAT_WS_URL = "ws://127.0.0.1:3001"
BOT_QQ = "1846893171"
WS_TOKEN = "12345678"

# 功能冷却时间（秒）
COOLDOWN_CONFIG = {
    "CHP6": 0, "SEASONAL": 60, "GOESM": 60, "HIMT": 60, "ADT": 0,
    "HEAT": 0, "CHIPS": 0, "RANDOM": 10, "ACTIVE": 10, "PDO": 0,
    "223": 0, "EKU": 0, "PMM": 0, "IOD": 0, "AMM": 0, "MJO": 0,
    "AI": 5,  # AI 问答冷却 5 秒
}

FUNCTIONS_ENABLED = {k: True for k in COOLDOWN_CONFIG}
THREAD_POOL_SIZE = 5
ADMIN_QQ = ["1738766797", "3640662168", "2104034846"]
PRIVATE_MESSAGE_ENABLED = True
CONFIG_FILE = "tokei_config.json"

thread_pool = ThreadPoolExecutor(max_workers=THREAD_POOL_SIZE)

# ======================== 模块导入 ========================
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

def import_module(module_name, func_name):
    try:
        module = __import__(module_name)
        return getattr(module, func_name) if hasattr(module, func_name) else None
    except ImportError as e:
        print(f"警告：无法导入{module_name}模块: {e}")
        return None

# 导入各功能模块
run_seasonal_lottery = import_module('Seasonal_Lottery_module', 'run_seasonal_lottery')
generate_goes_mesoscale = import_module('Goes_Mesoscale_module', 'generate_goes_mesoscale')
generate_himawari_target = import_module('Himawari_Target_module', 'generate_himawari_target')
run_adt = import_module('ADT_module', 'run_adt')
generate_active_map = import_module('Active_tc_module', 'generate_active_map')

# 从气候指数模块导入所有指数查询函数
query_pdo = import_module('Climate_Index_Module', 'query_pdo')
query_pmm = import_module('Climate_Index_Module', 'query_pmm')
query_iod = import_module('Climate_Index_Module', 'query_iod')
query_amm = import_module('Climate_Index_Module', 'query_amm')
query_mjo = import_module('Climate_Index_Module', 'query_mjo')

# 导入气象 AI 助手模块
ai_query = import_module('Meteorological_AI_Module', 'query_ai')
ai_clear = import_module('Meteorological_AI_Module', 'clear_ai_session')
ai_toggle = import_module('Meteorological_AI_Module', 'toggle_ai')
ai_status = import_module('Meteorological_AI_Module', 'get_ai_status')

# ======================== 配置管理器 ========================
class ConfigManager:
    def __init__(self, config_file):
        self.config_file = config_file
        self.config = self._load()

    def _load(self):
        default = {"groups": {}, "private": {}}
        if os.path.exists(self.config_file):
            try:
                with open(self.config_file, 'r', encoding='utf-8') as f:
                    cfg = json.load(f)
                    cfg.setdefault("groups", {})
                    cfg.setdefault("private", {})
                    return cfg
            except:
                pass
        return default

    def save(self):
        try:
            with open(self.config_file, 'w', encoding='utf-8') as f:
                json.dump(self.config, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"保存配置失败: {e}")

    def get_group_config(self, group_id):
        gid = str(group_id)
        if gid not in self.config["groups"]:
            self.config["groups"][gid] = {func: {"enabled": True, "last_used": 0} for func in COOLDOWN_CONFIG}
            self.save()
        return self.config["groups"][gid]

    def get_private_config(self, user_id):
        uid = str(user_id)
        if uid not in self.config["private"]:
            self.config["private"][uid] = {func: {"last_used": 0} for func in COOLDOWN_CONFIG}
            self.save()
        return self.config["private"][uid]

    def is_enabled(self, target_id, msg_type, func):
        if not FUNCTIONS_ENABLED.get(func, False):
            return False, "该功能已全局关闭"
        if msg_type == 'group':
            cfg = self.get_group_config(target_id)
            if not cfg.get(func, {}).get("enabled", True):
                return False, "该功能在此群聊中已关闭"
        return True, ""

    def check_cooldown(self, target_id, msg_type, func):
        cfg = self.get_group_config(target_id) if msg_type == 'group' else self.get_private_config(target_id)
        last = cfg.get(func, {}).get("last_used", 0)
        cd = COOLDOWN_CONFIG.get(func, 0)
        remain = cd - (time.time() - last)
        if remain > 0:
            return False, remain
        return True, 0

    def update_last_used(self, target_id, msg_type, func):
        cfg = self.get_group_config(target_id) if msg_type == 'group' else self.get_private_config(target_id)
        if func in cfg:
            cfg[func]["last_used"] = time.time()
            self.save()

    def set_function_status(self, group_id, func, enabled):
        cfg = self.get_group_config(group_id)
        if func in cfg:
            cfg[func]["enabled"] = enabled
            self.save()

config_manager = ConfigManager(CONFIG_FILE)

# ======================== 公共工具函数 ========================
def create_default_image(text="ERROR"):
    img = Image.new('RGB', (600, 400), color='#f5f5f5')
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("simhei.ttf", 30)
    except:
        font = ImageFont.load_default()
    draw.text((200, 180), text, fill='#333333', font=font)
    buffer = io.BytesIO()
    img.save(buffer, format='PNG')
    buffer.seek(0)
    return f"base64://{base64.b64encode(buffer.getvalue()).decode()}"

def load_image_as_base64(path):
    if not os.path.exists(path):
        return create_default_image()
    try:
        with open(path, 'rb') as f:
            return f"base64://{base64.b64encode(f.read()).decode()}"
    except:
        return create_default_image()

def load_file_text(path, default="未找到数据"):
    if os.path.exists(path):
        try:
            with open(path, 'r', encoding='utf-8') as f:
                return f.read()
        except:
            return "文件读取错误"
    return default

def load_image_text_pair(root_dir, name, prefix=""):
    text = load_file_text(os.path.join(root_dir, f"{name}.txt"), f"未找到对应的数据: {name}")
    img = load_image_as_base64(os.path.join(root_dir, f"{name}.png"))
    return text, img

def extract_image_path(result):
    match = re.search(r"已保存至: (.+\.png)", result)
    return match.group(1) if match else None

async def send_message(ws, msg_type, target_id, message):
    action = "send_group_msg" if msg_type == "group" else "send_private_msg"
    params = {"group_id": target_id, "message": message} if msg_type == "group" else {"user_id": target_id, "message": message}
    payload = {"action": action, "params": params, "echo": f"{action}_{target_id}_{time.time()}"}
    try:
        await ws.send(json.dumps(payload))
        return True
    except:
        return False

def run_async(func, *args, **kwargs):
    return thread_pool.submit(func, *args, **kwargs)

# ======================== 基础指令处理器 ========================
async def base_handler(ws, msg_data, func_name, processor):
    msg_type = msg_data.get('message_type', '')
    user_id = msg_data.get('user_id', 0)
    target_id = msg_data.get('group_id', user_id) if msg_type == 'group' else user_id
    raw_msg = msg_data.get('raw_message', '').strip()

    if msg_type == 'private' and not PRIVATE_MESSAGE_ENABLED:
        await send_message(ws, 'private', user_id, [{"type": "text", "data": {"text": "私信功能已关闭"}}])
        return

    enabled, reason = config_manager.is_enabled(target_id, msg_type, func_name)
    if not enabled:
        await send_message(ws, msg_type, target_id, [{"type": "text", "data": {"text": f"{func_name}不可用: {reason}"}}])
        return

    cd_ok, remain = config_manager.check_cooldown(target_id, msg_type, func_name)
    if not cd_ok:
        await send_message(ws, msg_type, target_id, [{"type": "text", "data": {"text": f"{func_name}冷却中，剩余{int(remain)}秒"}}])
        return

    await processor(ws, msg_type, target_id, raw_msg, func_name)

# 简单图文处理器（CHP6/223/EKU）
async def simple_image_text_processor(root_dir, regex_pattern, ws, msg_type, target_id, raw_msg, func_name):
    match = re.search(regex_pattern, raw_msg, re.IGNORECASE)
    if not match:
        await send_message(ws, msg_type, target_id, [{"type": "text", "data": {"text": f"格式错误！请使用：*{func_name} 文件名"}}])
        return
    name = match.group(1).strip()
    config_manager.update_last_used(target_id, msg_type, func_name)
    
    # 修改这里：添加 _CHP6 后缀（根据实际功能名动态添加）
    # 对于 CHP6 功能，在文件名后加上 _CHP6
    if func_name == "CHP6":
        file_base = f"{name}_{func_name}"
    else:
        file_base = name
    
    # 使用修改后的文件名读取
    text = load_file_text(os.path.join(root_dir, f"{file_base}.txt"), f"未找到对应的数据: {name}")
    img = load_image_as_base64(os.path.join(root_dir, f"{file_base}.png"))
    
    await send_message(ws, msg_type, target_id, [{"type": "text", "data": {"text": text}}, {"type": "image", "data": {"file": img}}])
# 气候指数通用处理器（PDO/PMM/IOD/AMM/MJO）
async def climate_index_processor(query_func, ws, msg_type, target_id, raw_msg, func_name):
    if query_func is None:
        await send_message(ws, msg_type, target_id, [{"type": "text", "data": {"text": f"{func_name}功能不可用"}}])
        return
    config_manager.update_last_used(target_id, msg_type, func_name)
    result = await asyncio.get_event_loop().run_in_executor(thread_pool, query_func, raw_msg)
    img_path = extract_image_path(result)
    if img_path and os.path.exists(img_path):
        img = await asyncio.get_event_loop().run_in_executor(thread_pool, load_image_as_base64, img_path)
        await send_message(ws, msg_type, target_id, [{"type": "image", "data": {"file": img}}])
        os.remove(img_path)
    else:
        await send_message(ws, msg_type, target_id, [{"type": "text", "data": {"text": result}}])

# 拼好季
async def seasonal_processor(ws, msg_type, target_id, raw_msg, func_name):
    if run_seasonal_lottery is None:
        await send_message(ws, msg_type, target_id, [{"type": "text", "data": {"text": "功能不可用"}}])
        return
    method = "natl" if "natl" in raw_msg.lower() else "wpac"
    config_manager.update_last_used(target_id, msg_type, func_name)
    await send_message(ws, msg_type, target_id, [{"type": "text", "data": {"text": "🎲 正在随机抽取..."}}])
    try:
        num, stats, map_path, ace_path = await asyncio.get_event_loop().run_in_executor(
            thread_pool, run_seasonal_lottery, method, DATA_WPAC, CSV_WPAC, DATA_NATL, CSV_NATL)
        map_img = await asyncio.get_event_loop().run_in_executor(thread_pool, load_image_as_base64, map_path)
        ace_img = await asyncio.get_event_loop().run_in_executor(thread_pool, load_image_as_base64, ace_path)
        await send_message(ws, msg_type, target_id, [
            {"type": "text", "data": {"text": stats}},
            {"type": "image", "data": {"file": map_img}},
            {"type": "image", "data": {"file": ace_img}}
        ])
        for p in [map_path, ace_path]:
            if os.path.exists(p): os.remove(p)
    except Exception as e:
        await send_message(ws, msg_type, target_id, [{"type": "text", "data": {"text": f"出错: {e}"}}])

# GOESM
async def goesm_processor(ws, msg_type, target_id, raw_msg, func_name):
    if generate_goes_mesoscale is None:
        await send_message(ws, msg_type, target_id, [{"type": "text", "data": {"text": "功能不可用"}}])
        return
    await send_message(ws, msg_type, target_id, [{"type": "text", "data": {"text": "🛰️ 处理中..."}}])
    config_manager.update_last_used(target_id, msg_type, func_name)
    try:
        img_path = await asyncio.get_event_loop().run_in_executor(thread_pool, generate_goes_mesoscale, raw_msg)
        if img_path and os.path.exists(img_path):
            img = await asyncio.get_event_loop().run_in_executor(thread_pool, load_image_as_base64, img_path)
            await send_message(ws, msg_type, target_id, [{"type": "image", "data": {"file": img}}])
            os.remove(img_path)
        else:
            await send_message(ws, msg_type, target_id, [{"type": "text", "data": {"text": "生成失败"}}])
    except Exception as e:
        await send_message(ws, msg_type, target_id, [{"type": "text", "data": {"text": f"出错: {e}"}}])

# HIMT
async def himt_processor(ws, msg_type, target_id, raw_msg, func_name):
    if generate_himawari_target is None:
        await send_message(ws, msg_type, target_id, [{"type": "text", "data": {"text": "功能不可用"}}])
        return
    await send_message(ws, msg_type, target_id, [{"type": "text", "data": {"text": "🛰️ 处理中..."}}])
    config_manager.update_last_used(target_id, msg_type, func_name)
    img_path, err = await asyncio.get_event_loop().run_in_executor(thread_pool, generate_himawari_target, raw_msg)
    if err:
        await send_message(ws, msg_type, target_id, [{"type": "text", "data": {"text": f"失败: {err}"}}])
    elif img_path and os.path.exists(img_path):
        img = await asyncio.get_event_loop().run_in_executor(thread_pool, load_image_as_base64, img_path)
        await send_message(ws, msg_type, target_id, [{"type": "image", "data": {"file": img}}])
        os.remove(img_path)
    else:
        await send_message(ws, msg_type, target_id, [{"type": "text", "data": {"text": "生成失败"}}])

# ADT
async def adt_processor(ws, msg_type, target_id, raw_msg, func_name):
    if run_adt is None:
        await send_message(ws, msg_type, target_id, [{"type": "text", "data": {"text": "功能不可用"}}])
        return
    match = re.search(r'\*ADT\s+([A-Za-z0-9]+)', raw_msg, re.IGNORECASE)
    if not match:
        await send_message(ws, msg_type, target_id, [{"type": "text", "data": {"text": "格式：*ADT ATCFID"}}])
        return
    config_manager.update_last_used(target_id, msg_type, func_name)
    result = await asyncio.get_event_loop().run_in_executor(thread_pool, run_adt, match.group(1).upper())
    await send_message(ws, msg_type, target_id, [{"type": "text", "data": {"text": result or "获取失败"}}])

# HEAT
async def heat_processor(ws, msg_type, target_id, raw_msg, func_name):
    match = re.match(r'\*heat\s+(\w+)\s+(\w+)\s+(\d{4})', raw_msg, re.IGNORECASE)
    if not match:
        await send_message(ws, msg_type, target_id, [{"type": "text", "data": {"text": "格式：*heat 类型 区域 年份"}}])
        return
    type_name, region, year = match.groups()
    valid_types = ["bst", "mimu", "xrq"]
    valid_regions = ["wpac", "natl", "epac", "sio", "spac", "nio", "aus"]
    if type_name.lower() not in valid_types or region.lower() not in valid_regions:
        await send_message(ws, msg_type, target_id, [{"type": "text", "data": {"text": "类型或区域无效"}}])
        return
    config_manager.update_last_used(target_id, msg_type, func_name)
    img_path = os.path.join(HEAT_ROOT_DIR, f"{type_name.upper()}-{region.upper()}-ACE-HEAT",
                            f"{type_name}_{year}_{region}_ACE_Map.png")
    img = await asyncio.get_event_loop().run_in_executor(thread_pool, load_image_as_base64, img_path)
    await send_message(ws, msg_type, target_id, [{"type": "image", "data": {"file": img}}])

# CHIPS
async def chips_processor(ws, msg_type, target_id, raw_msg, func_name):
    match = re.match(r'\*chips(\d*)', raw_msg.strip().lower())
    num = match.group(1) or "1"
    if not num.isdigit():
        await send_message(ws, msg_type, target_id, [{"type": "text", "data": {"text": "无效编号"}}])
        return
    config_manager.update_last_used(target_id, msg_type, func_name)
    await send_message(ws, msg_type, target_id, [{"type": "image", "data": {"file": f"https://wind.mit.edu/~emanuel/temp{num}.png"}}])

# RANDOM
async def random_processor(ws, msg_type, target_id, raw_msg, func_name):
    mapping = {"*CMA搞笑合集": "CMA搞笑合集", "*BHH": "BHH", "*随机吧务语录": "随机吧务语录",
               "*随机理可表情包": "随机理可表情包", "*随机气旋美图": "随机气旋美图"}
    folder = next((v for k, v in mapping.items() if raw_msg.startswith(k)), None)
    if not folder:
        return
    sub_dir = RANDOM_SUB_DIRS.get(folder)
    if not sub_dir:
        await send_message(ws, msg_type, target_id, [{"type": "text", "data": {"text": "文件夹映射错误"}}])
        return
    full_path = os.path.join(RANDOM_ROOT_DIR, sub_dir.lstrip("\\"))
    if not os.path.exists(full_path):
        await send_message(ws, msg_type, target_id, [{"type": "text", "data": {"text": "文件夹不存在"}}])
        return
    images = [f for f in os.listdir(full_path) if f.lower().endswith(('.jpg','.jpeg','.png','.gif','.bmp','.webp'))]
    if not images:
        await send_message(ws, msg_type, target_id, [{"type": "text", "data": {"text": "无图片"}}])
        return
    img_path = os.path.join(full_path, random.choice(images))
    config_manager.update_last_used(target_id, msg_type, func_name)
    img = await asyncio.get_event_loop().run_in_executor(thread_pool, load_image_as_base64, img_path)
    await send_message(ws, msg_type, target_id, [{"type": "image", "data": {"file": img}}])

# ACTIVE
async def active_processor(ws, msg_type, target_id, raw_msg, func_name):
    if generate_active_map is None:
        await send_message(ws, msg_type, target_id, [{"type": "text", "data": {"text": "功能不可用"}}])
        return
    clean = raw_msg.upper().replace("*ACTIVE", "").replace("*ACT", "").strip()
    parts = clean.split()
    if len(parts) == 1:
        region, time_str = "WPAC", parts[0]
    elif len(parts) == 2:
        region, time_str = parts[0], parts[1]
    else:
        await send_message(ws, msg_type, target_id, [{"type": "text", "data": {"text": "格式：*ACTIVE [REGION] YYYYMMDDHH"}}])
        return
    if not re.match(r'^\d{10}$', time_str) or time_str[8:10] not in ['00','06','12','18']:
        await send_message(ws, msg_type, target_id, [{"type": "text", "data": {"text": "时间格式错误或小时无效"}}])
        return
    config_manager.update_last_used(target_id, msg_type, func_name)
    output, img_path = await asyncio.get_event_loop().run_in_executor(
        thread_pool, generate_active_map, f"{region} {time_str}",
        ACTIVE_DATA_FOLDER, ACTIVE_ICON_FOLDER, ACTIVE_NAME_CSV_PATH)
    if img_path and os.path.exists(img_path):
        img = await asyncio.get_event_loop().run_in_executor(thread_pool, load_image_as_base64, img_path)
        await send_message(ws, msg_type, target_id, [{"type": "text", "data": {"text": output}}, {"type": "image", "data": {"file": img}}])
        os.remove(img_path)
    else:
        await send_message(ws, msg_type, target_id, [{"type": "text", "data": {"text": output}}])

# AI 助手处理器
async def ai_processor(ws, msg_type, target_id, raw_msg, func_name):
    if ai_query is None:
        await send_message(ws, msg_type, target_id, [{"type": "text", "data": {"text": "AI 助手功能不可用，请检查模块导入。"}}])
        return
    
    # 提取问题（去掉指令前缀）
    question = re.sub(r'^\*AI\s*', '', raw_msg, flags=re.IGNORECASE).strip()
    if not question:
        question = re.sub(r'^\*问\s*', '', raw_msg, flags=re.IGNORECASE).strip()
    
    if not question:
        await send_message(ws, msg_type, target_id, [{"type": "text", "data": {"text": "请输入您的气象问题。\n格式：*AI 你的问题 或 *问 你的问题"}}])
        return
    
    config_manager.update_last_used(target_id, msg_type, func_name)
    
    # 发送"思考中"提示
    await send_message(ws, msg_type, target_id, [{"type": "text", "data": {"text": "🤔 正在思考中，请稍候..."}}])
    
    # 在线程池中调用 AI
    target_id_str = str(target_id)
    reply = await asyncio.get_event_loop().run_in_executor(thread_pool, ai_query, target_id_str, question)
    
    # 发送回复（如果太长分段发送）
    if len(reply) > 4000:
        chunks = [reply[i:i+4000] for i in range(0, len(reply), 4000)]
        for chunk in chunks:
            await send_message(ws, msg_type, target_id, [{"type": "text", "data": {"text": chunk}}])
    else:
        await send_message(ws, msg_type, target_id, [{"type": "text", "data": {"text": reply}}])

# AI 清除历史处理器
async def ai_clear_processor(ws, msg_type, target_id, raw_msg, func_name):
    if ai_clear is None:
        await send_message(ws, msg_type, target_id, [{"type": "text", "data": {"text": "AI 功能不可用"}}])
        return
    target_id_str = str(target_id)
    result = await asyncio.get_event_loop().run_in_executor(thread_pool, ai_clear, target_id_str)
    await send_message(ws, msg_type, target_id, [{"type": "text", "data": {"text": result}}])

# AI 状态查询处理器
async def ai_status_processor(ws, msg_type, target_id, raw_msg, func_name):
    if ai_status is None:
        await send_message(ws, msg_type, target_id, [{"type": "text", "data": {"text": "AI 功能不可用"}}])
        return
    status = await asyncio.get_event_loop().run_in_executor(thread_pool, ai_status)
    status_text = f"""🤖【AI 助手状态】
状态: {'✅ 开启' if status['enabled'] else '❌ 关闭'}
模型: {status['model']}
活跃会话: {status['active_sessions']} 个
历史长度: {status['max_history']} 轮"""
    await send_message(ws, msg_type, target_id, [{"type": "text", "data": {"text": status_text}}])

# ======================== 指令路由表 ========================
COMMAND_HANDLERS = [
    (r'^\*测试', lambda ws, msg: base_handler(ws, msg, "TEST", lambda *a: send_message(ws, a[1], a[2], [{"type":"text","data":{"text":"喵"}}]))),
    (r'^\*223\s+', lambda ws, msg: base_handler(ws, msg, "223", lambda *a: simple_image_text_processor(ROOT_223_DIR, r'\*223\s+(.+)', *a))),
    (r'^\*eku\s+', lambda ws, msg: base_handler(ws, msg, "EKU", lambda *a: simple_image_text_processor(ROOT_EKU_DIR, r'\*eku\s+(.+)', *a))),
    (r'^\*CHP6', lambda ws, msg: base_handler(ws, msg, "CHP6", lambda *a: simple_image_text_processor(IMAGE_ROOT_DIR, r'\*CHP6\s*[\(\（]?\s*([A-Za-z]{2}\d{2}\d{4})\s*[\)\）]?', *a))),
    (r'^\*PDO', lambda ws, msg: base_handler(ws, msg, "PDO", lambda *a: climate_index_processor(query_pdo, *a))),
    (r'^\*PMM', lambda ws, msg: base_handler(ws, msg, "PMM", lambda *a: climate_index_processor(query_pmm, *a))),
    (r'^\*IOD', lambda ws, msg: base_handler(ws, msg, "IOD", lambda *a: climate_index_processor(query_iod, *a))),
    (r'^\*AMM', lambda ws, msg: base_handler(ws, msg, "AMM", lambda *a: climate_index_processor(query_amm, *a))),
    (r'^\*MJO', lambda ws, msg: base_handler(ws, msg, "MJO", lambda *a: climate_index_processor(query_mjo, *a))),
    (r'^\*拼好季', lambda ws, msg: base_handler(ws, msg, "SEASONAL", seasonal_processor)),
    (r'^\*G\d+M\d+', lambda ws, msg: base_handler(ws, msg, "GOESM", goesm_processor)),
    (r'^\*H[89]T', lambda ws, msg: base_handler(ws, msg, "HIMT", himt_processor)),
    (r'^\*ADT', lambda ws, msg: base_handler(ws, msg, "ADT", adt_processor)),
    (r'^\*heat', lambda ws, msg: base_handler(ws, msg, "HEAT", heat_processor)),
    (r'^\*chips\d*', lambda ws, msg: base_handler(ws, msg, "CHIPS", chips_processor)),
    (r'^\*ACT(IVE)?', lambda ws, msg: base_handler(ws, msg, "ACTIVE", active_processor)),
    (r'^\*CMA搞笑合集|^\*BHH|^\*随机吧务语录|^\*随机理可表情包|^\*随机气旋美图', lambda ws, msg: base_handler(ws, msg, "RANDOM", random_processor)),
    (r'^\*AI\s+', lambda ws, msg: base_handler(ws, msg, "AI", ai_processor)),
    (r'^\*问\s+', lambda ws, msg: base_handler(ws, msg, "AI", ai_processor)),
    (r'^\*清除AI', lambda ws, msg: base_handler(ws, msg, "AI", ai_clear_processor)),
]

# ======================== 管理员指令 ========================
async def handle_admin(ws, msg_data, raw_msg):
    msg_type = msg_data.get('message_type', '')
    user_id = str(msg_data.get('user_id', 0))
    group_id = msg_data.get('group_id', 0)
    if user_id not in ADMIN_QQ or msg_type != 'group':
        return False

    parts = raw_msg.strip().split()
    cmd = parts[0]
    
    if cmd == "*状态":
        cfg = config_manager.get_group_config(group_id)
        status = f"🕛【{datetime.now():%Y-%m-%d %H:%M:%S}】\n\n📊【群聊 {group_id} 状态】\n"
        ch_names = {"CHP6":"CHP6预报","SEASONAL":"拼好季","GOESM":"GOESM","HIMT":"HIMT","ADT":"ADT","HEAT":"HEAT",
                    "CHIPS":"CHIPS","RANDOM":"随机总集","ACTIVE":"活跃地图","PDO":"PDO","223":"223","EKU":"EKU",
                    "PMM":"PMM","IOD":"IOD","AMM":"AMM","MJO":"MJO","AI":"AI助手"}
        for f in COOLDOWN_CONFIG:
            status += f"{ch_names.get(f, f)}: {'✅' if cfg.get(f,{}).get('enabled',True) else '❌'}\n"
        status += f"\n私信: {'✅' if PRIVATE_MESSAGE_ENABLED else '❌'}"
        await send_message(ws, 'group', group_id, [{"type":"text","data":{"text":status}}])
        return True
    
    elif cmd == "*群聊" and len(parts)>=3:
        func, action = parts[1].upper(), parts[2]
        if func not in COOLDOWN_CONFIG:
            await send_message(ws, 'group', group_id, [{"type":"text","data":{"text":"未知功能"}}])
            return True
        enabled = action == "开启"
        config_manager.set_function_status(group_id, func, enabled)
        await send_message(ws, 'group', group_id, [{"type":"text","data":{"text":f"✅ {func}已{action}"}}])
        return True
    
    elif cmd == "*AI切换":
        # 切换 AI 开关
        if ai_toggle is None:
            await send_message(ws, 'group', group_id, [{"type":"text","data":{"text":"AI 模块未加载"}}])
            return True
        action = parts[1] if len(parts) > 1 else "切换"
        if action == "开启":
            result = await asyncio.get_event_loop().run_in_executor(thread_pool, ai_toggle, True)
        elif action == "关闭":
            result = await asyncio.get_event_loop().run_in_executor(thread_pool, ai_toggle, False)
        else:
            result = await asyncio.get_event_loop().run_in_executor(thread_pool, ai_toggle, None)
        await send_message(ws, 'group', group_id, [{"type":"text","data":{"text":result}}])
        return True
    
    elif cmd == "*AI状态":
        # 显示 AI 状态
        if ai_status is None:
            await send_message(ws, 'group', group_id, [{"type":"text","data":{"text":"AI 模块未加载"}}])
            return True
        status = await asyncio.get_event_loop().run_in_executor(thread_pool, ai_status)
        status_text = f"""🤖【AI 助手状态】
状态: {'✅ 开启' if status['enabled'] else '❌ 关闭'}
模型: {status['model']}
活跃会话: {status['active_sessions']} 个
历史长度: {status['max_history']} 轮"""
        await send_message(ws, 'group', group_id, [{"type":"text","data":{"text":status_text}}])
        return True
    
    return False

# ======================== 主消息处理 ========================
async def handle_message(ws, raw_msg):
    try:
        data = json.loads(raw_msg)
        if data.get('post_type') != 'message':
            return
        raw_text = data.get('raw_message', '').strip()
        if await handle_admin(ws, data, raw_text):
            return
        for pattern, handler in COMMAND_HANDLERS:
            if re.match(pattern, raw_text, re.IGNORECASE):
                await handler(ws, data)
                return
    except Exception as e:
        print(f"消息处理异常: {e}")

# ======================== 主连接循环 ========================
async def main_loop():
    # 确保必要目录存在
    for d in [RANDOM_ROOT_DIR, IMAGE_ROOT_DIR, HEAT_ROOT_DIR, ROOT_223_DIR, ROOT_EKU_DIR, 'goes_data', 'temp']:
        os.makedirs(d, exist_ok=True)

    print(f"Tokei V6.1 启动 {datetime.now():%Y-%m-%d %H:%M:%S}")
    print(f"功能列表: {', '.join(COOLDOWN_CONFIG.keys())}")
    print(f"管理员: {', '.join(ADMIN_QQ)}")
    print(f"私信功能: {'✅ 开启' if PRIVATE_MESSAGE_ENABLED else '❌ 关闭'}")
    
    while True:
        try:
            async with websockets.connect(NAPCAT_WS_URL, extra_headers={"Authorization": f"Bearer {WS_TOKEN}"},
                                          ping_interval=30, ping_timeout=10) as ws:
                print(f"已连接 {NAPCAT_WS_URL}")
                async for msg in ws:
                    await handle_message(ws, msg)
        except websockets.exceptions.InvalidStatusCode as e:
            print(f"连接失败 {e.status_code}，5秒后重试")
        except Exception as e:
            print(f"连接异常: {e}，5秒后重试")
        await asyncio.sleep(5)

if __name__ == "__main__":
    print("=" * 60)
    print("Tokei V6.1 - 多功能气象机器人")
    print(f"启动时间：{datetime.now():%Y-%m-%d %H:%M:%S}")
    print(f"初始化线程池，线程数: {THREAD_POOL_SIZE}")
    print("=" * 60)
    
    try:
        asyncio.run(main_loop())
    except KeyboardInterrupt:
        print(f"\n[{datetime.now():%H:%M:%S}] 机器人已手动停止")
        print("关闭线程池...")
        thread_pool.shutdown(wait=True)
        print("线程池已关闭")
    except Exception as e:
        print(f"\n机器人启动失败：{str(e)}")
        print("关闭线程池...")
        thread_pool.shutdown(wait=True)
        input("按回车键退出...")
