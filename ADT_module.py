import re
import requests

def run_adt(atcfid):
    """运行ADT分析并返回结果字符串"""
    try:
        # 获取HTML内容
        url = f"https://tropic.ssec.wisc.edu/real-time/adt/odt{atcfid}.html"
        response = requests.get(url, timeout=10)
        
        # 检查请求是否成功
        if response.status_code != 200:
            return "未获取到实时ADT数据"
        
        html_content = response.text
        
        # 提取数据
        ci_match = re.search(r'CI# /Pressure/ Vmax\s*\n\s*(\d+\.\d+)\s*/\s*(\d+\.\d+)mb/\s*(\d+\.\d+)kt', html_content)
        t_match = re.search(r'Final T#\s*Adj T#\s*Raw T#\s*\n\s*(\d+\.\d+)\s+(\d+\.\d+)\s+(\d+\.\d+)', html_content)
        
        # 检查是否成功提取到数据
        if not ci_match or not t_match:
            return "未获取到实时ADT数据"
        
        # 构建结果字符串
        result = f"ADT {atcfid}\n"
        result += "-" * 20 + "\n"
        
        if ci_match:
            result += f"CI#: {ci_match.group(1)}\n"
            result += f"Pressure: {ci_match.group(2)} mb\n"
            result += f"Vmax: {ci_match.group(3)} kt\n\n"
        
        if t_match:
            result += f"Final T#: {t_match.group(1)}\n"
            result += f"Adj T#: {t_match.group(2)}\n"
            result += f"Raw T#: {t_match.group(3)}"
        
        return result
        
    except requests.exceptions.Timeout:
        return "请求ADT数据超时，请稍后重试"
    except requests.exceptions.ConnectionError:
        return "网络连接错误，无法获取ADT数据"
    except requests.exceptions.RequestException:
        return "未获取到实时ADT数据"
    except Exception as e:
        return f"获取ADT数据失败: {str(e)}"
