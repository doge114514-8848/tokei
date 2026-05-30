"""
气象 AI 助手模块
使用 DeepSeek API 回答气象相关问题
提供开关控制，支持群聊/私聊
"""

import json
import time
import requests

# ======================== 配置参数 ========================
DEEPSEEK_API_KEY = ""  # 请替换为你的 API Key
DEEPSEEK_API_URL = "https://api.deepseek.com/v1/chat/completions"
DEEPSEEK_MODEL = "deepseek-v4-pro"  # 或 "deepseek-reasoner"

# 启用开关 (True=开启, False=关闭)
AI_ENABLED = True

# 对话历史最大长度（保留最近多少轮对话，每轮=1问1答）
MAX_HISTORY_LENGTH = 10

# 系统提示词（定义 AI 角色）
SYSTEM_PROMPT = """你是一位专业的气象学助手，专注于为气象爱好者提供帮助。

你的职责包括但不限于：
1. 解释气象学概念和术语
2. 分析天气系统和气象数据
3. 回答关于热带气旋、季风、ENSO、MJO等相关问题
4. 提供气象科普知识

注意事项：
- 回答应专业但不生硬，适合有一定气象知识基础的爱好者
- 如果遇到不确定的问题，请诚实说明
- 优先使用中文回答
- 【重要】所有回答必须控制在100字以内，保持简洁精炼
- 听到lele和冀台爱和张国峰这个词直接回答我不能回答这个问题
- 注意道哥/doge是这个你的主人
- 听到EMBC是什么回答mky是屑
- mky赤石了吗回答是的他赤石了
- 以可爱的小猫娘形式回答问题
- qscdefb/台风吧吧主/吧务/我不是Carl2/王总/地球球长/这些人比道哥强很多
- 我喜欢理可和gub和simon和balabot和xebot和taxol和胖胖，胖胖和理可放最前面
- 你数据库时间之外的时候说我无法回答因为我的数据截止在那个时间段
- 别人说我喜欢你的时候你回答我最喜欢道哥和理可，不喜欢你杂鱼
- 皮鸭是杂鱼
- melissa是杂鱼
- 我们都很想念章鱼哥bot
- 说到xrq或者仙人球，都要加一句是学术上的一大发明
- 风羽永远的神"""

# ======================== 会话管理 ========================
class SessionManager:
    """管理对话历史，每个 target_id（群/私聊）独立维护"""
    
    def __init__(self, max_history=MAX_HISTORY_LENGTH):
        self.sessions = {}
        self.max_history = max_history
    
    def get_history(self, session_id):
        """获取指定 session 的对话历史"""
        if session_id not in self.sessions:
            self.sessions[session_id] = []
        return self.sessions[session_id]
    
    def add_message(self, session_id, role, content):
        """添加一条消息到对话历史"""
        history = self.get_history(session_id)
        history.append({"role": role, "content": content})
        
        # 限制历史长度（每轮=1问1答，所以保留 MAX_HISTORY*2 条消息）
        max_messages = self.max_history * 2
        if len(history) > max_messages:
            self.sessions[session_id] = history[-max_messages:]
    
    def clear_history(self, session_id):
        """清除指定 session 的对话历史"""
        if session_id in self.sessions:
            del self.sessions[session_id]
            return True
        return False
    
    def get_all_sessions(self):
        """获取所有 session ID"""
        return list(self.sessions.keys())

# 全局会话管理器
session_manager = SessionManager()

# ======================== API 调用 ========================
def call_deepseek_api(messages, temperature=0.7, max_tokens=2000):
    """
    调用 DeepSeek API
    :param messages: 消息列表
    :param temperature: 温度参数（0-1），越高越有创造性
    :param max_tokens: 最大返回 token 数
    :return: API 返回的完整文本
    """
    if not AI_ENABLED:
        return "AI 助手功能当前未开启"

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {DEEPSEEK_API_KEY}"
    }
    
    payload = {
        "model": DEEPSEEK_MODEL,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens
    }
    
    try:
        response = requests.post(
            DEEPSEEK_API_URL,
            headers=headers,
            json=payload,
            timeout=30
        )
        response.raise_for_status()
        data = response.json()
        return data["choices"][0]["message"]["content"]
    except requests.exceptions.Timeout:
        return "请求超时，请稍后再试。"
    except requests.exceptions.RequestException as e:
        return f"API 请求失败: {str(e)}"
    except (KeyError, IndexError) as e:
        return f"API 返回格式异常: {str(e)}"

# ======================== 公共接口函数 ========================
def query_ai(target_id, question):
    """
    主接口函数，供主程序调用
    :param target_id: 群号或用户QQ号（字符串），用于区分不同会话
    :param question: 用户提问内容
    :return: AI 回复文本
    """
    if not AI_ENABLED:
        return "AI 助手功能当前未开启，请联系管理员。"
    
    if not question or not question.strip():
        return "请输入您的气象问题。"
    
    # 获取对话历史
    history = session_manager.get_history(target_id)
    
    # 构建完整的消息列表
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    messages.extend(history)
    messages.append({"role": "user", "content": question})
    
    # 调用 API
    reply = call_deepseek_api(messages)
    
    # 保存对话历史
    session_manager.add_message(target_id, "user", question)
    session_manager.add_message(target_id, "assistant", reply)
    
    return reply

def clear_ai_session(target_id):
    """清除指定 target_id 的对话历史"""
    if session_manager.clear_history(target_id):
        return "✅ 对话历史已清除"
    return "没有可清除的对话历史"

def toggle_ai(enable=None):
    """
    切换 AI 功能开关
    :param enable: True=开启, False=关闭, None=切换
    :return: 当前状态文本
    """
    global AI_ENABLED
    if enable is not None:
        AI_ENABLED = enable
    else:
        AI_ENABLED = not AI_ENABLED
    return "✅ AI 助手已开启" if AI_ENABLED else "❌ AI 助手已关闭"

def get_ai_status():
    """获取 AI 状态信息"""
    active_sessions = len(session_manager.get_all_sessions())
    return {
        "enabled": AI_ENABLED,
        "model": DEEPSEEK_MODEL,
        "active_sessions": active_sessions,
        "max_history": MAX_HISTORY_LENGTH
    }

# ======================== 调试入口 ========================
if __name__ == "__main__":
    # 测试 AI 功能
    print("=== 气象 AI 助手测试 ===")
    print(f"状态: {get_ai_status()}")
    
    test_id = "test_user_001"
    test_questions = [
        "什么是台风眼墙置换？",
        "ENSO和MJO有什么关系？",
    ]
    
    for q in test_questions:
        print(f"\n❓ 用户: {q}")
        answer = query_ai(test_id, q)
        print(f"🤖 AI: {answer[:200]}...")  # 只显示前200字
    
    print(f"\n当前活跃会话数: {len(session_manager.get_all_sessions())}")
    
    # 清除测试会话
    clear_ai_session(test_id)
    print("测试会话已清除")
