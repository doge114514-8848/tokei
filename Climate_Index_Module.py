"""
气候指数查询模块
包含 PDO（太平洋年代际振荡）和 PMM（太平洋经向模）的查询功能
"""

import pandas as pd
import matplotlib.pyplot as plt
import re
import os
import numpy as np
import matplotlib
import matplotlib.dates as mdates
from matplotlib.collections import LineCollection
from matplotlib.lines import Line2D
matplotlib.use('Agg')  # 无GUI后端，用于服务器环境

# --------------------- 数据路径配置 ---------------------
PDO_DATA_PATH = 'F:/tokei/pdo.timeseries.ersstv5.csv'
PMM_DATA_PATH = 'pmm.csv'  # 与模块同目录或调整路径

# --------------------- PDO 部分 ---------------------
def load_pdo_data():
    """加载 PDO 数据"""
    df = pd.read_csv(PDO_DATA_PATH, skiprows=1, header=None,
                     names=['Date', 'PDO'])
    df['Date'] = pd.to_datetime(df['Date'])
    df['Year'] = df['Date'].dt.year
    df['Month'] = df['Date'].dt.month
    return df

_df_pdo = load_pdo_data()

def query_pdo(input_str):
    """
    处理 *PDO 指令
    输入：*PDO YYYY 或 *PDO YYYYMM
    返回：年份时生成图片并返回保存路径提示；年月时返回文本（值+排名）
    """
    if not input_str.strip().startswith('*'):
        return "格式错误。请使用: *PDO YYYY 或 *PDO YYYYMM"

    cmd = input_str.upper().strip()
    match = re.search(r'\d+', cmd)
    if not match:
        return "格式错误。请使用: *PDO YYYY 或 *PDO YYYYMM"

    num = match.group()
    df = _df_pdo

    if len(num) == 4:
        year = int(num)
        year_data = df[df['Year'] == year]
        if year_data.empty:
            return f"{year}年无数据"

        plt.figure(figsize=(9, 6))
        months = range(1, 13)
        values = []
        for m in months:
            val = year_data[year_data['Month'] == m]['PDO']
            values.append(val.iloc[0] if len(val) > 0 else float('nan'))
        values = np.array(values)
        year_mean = np.nanmean(values)

        plt.fill_between(months, 0, values, where=values >= 0,
                         color='red', alpha=0.15, label='Positive Phase')
        plt.fill_between(months, 0, values, where=values < 0,
                         color='blue', alpha=0.15, label='Negative Phase')
        plt.hlines(y=year_mean, xmin=1, xmax=12, color='green', linestyle='--',
                   linewidth=2, alpha=0.5, label=f'Year Average ({year_mean:.3f})')
        plt.plot(months, values, '-', color='black', linewidth=2, label='PDO Index')
        plt.plot(months, values, 'o', color='black', markerfacecolor='white',
                 markeredgecolor='black', markersize=6, linewidth=0)
        plt.axhline(y=0, color='black', linestyle='-', linewidth=1, alpha=0.75)
        plt.title(f'NOAA PSL Pacific Decadal Oscillation (PDO) - {year}')
        plt.xlabel('Month')
        plt.ylabel('PDO Index Value')
        plt.xticks(months, ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun',
                            'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'])
        ax = plt.gca()
        ymin, ymax = ax.get_ylim()
        y_range = ymax - ymin
        ax.set_ylim(ymin, ymax + y_range * 0.2)
        plt.grid(True, linestyle='--', alpha=0.3)
        plt.legend(loc='upper left')
        plt.tight_layout()

        temp_dir = 'temp'
        os.makedirs(temp_dir, exist_ok=True)
        img_path = os.path.join(temp_dir, f'PDO_{year}.png')
        plt.savefig(img_path, dpi=200)
        plt.close()

        return f"已显示{year}年PDO图表，图片已保存至: {img_path}"

    elif len(num) == 6:
        year = int(num[:4])
        month = int(num[4:])
        val_series = df[(df['Year'] == year) & (df['Month'] == month)]['PDO']
        if len(val_series) == 0:
            return f"{year}年{month}月无数据"

        pdo_value = val_series.iloc[0]
        total_count = len(df)
        rank = (df['PDO'] > pdo_value).sum() + 1
        return f"TIME:{year}-{month:02d}\nPDO value: {pdo_value:.3f}\nRank: {rank}/{total_count}"

    return "格式错误。请使用: *PDO YYYY 或 *PDO YYYYMM"


# --------------------- PMM 部分 ---------------------
def load_pmm_data():
    """加载 PMM 数据"""
    df = pd.read_csv(PMM_DATA_PATH, skiprows=1, header=None,
                     names=['Date', 'PMM'])
    df['Date'] = df['Date'].str.strip()
    df['Date'] = pd.to_datetime(df['Date'])
    df = df[df['PMM'] > -9000]  # 剔除无效值
    df['Year'] = df['Date'].dt.year
    df['Month'] = df['Date'].dt.month
    return df

_df_pmm = load_pmm_data()

def query_pmm(input_str):
    """
    处理 *PMM 指令
    输入：*PMM YYYY 或 *PMM YYYYMM
    返回：年份时生成图片并返回保存路径提示；年月时返回文本（值+排名）
    """
    if not input_str.strip().startswith('*'):
        return "格式错误。请使用: *PMM YYYY 或 *PMM YYYYMM"

    cmd = input_str.upper().strip()
    match = re.search(r'\d+', cmd)
    if not match:
        return "格式错误。请使用: *PMM YYYY 或 *PMM YYYYMM"

    num = match.group()
    df = _df_pmm

    if len(num) == 4:
        year = int(num)
        year_data = df[df['Year'] == year]
        if year_data.empty:
            return f"{year}年无数据"

        plt.figure(figsize=(9, 6))
        months = range(1, 13)
        values = []
        for m in months:
            val = year_data[year_data['Month'] == m]['PMM']
            values.append(val.iloc[0] if len(val) > 0 else float('nan'))
        values = np.array(values)
        year_mean = np.nanmean(values)

        plt.fill_between(months, 0, values, where=values >= 0,
                         color='red', alpha=0.15, label='Positive Phase')
        plt.fill_between(months, 0, values, where=values < 0,
                         color='blue', alpha=0.15, label='Negative Phase')
        plt.hlines(y=year_mean, xmin=1, xmax=12, color='green', linestyle='--',
                   linewidth=2, alpha=0.5, label=f'Year Average ({year_mean:.3f})')
        plt.plot(months, values, '-', color='black', linewidth=2, label='PMM Index')
        plt.plot(months, values, 'o', color='black', markerfacecolor='white',
                 markeredgecolor='black', markersize=6, linewidth=0)
        plt.axhline(y=0, color='black', linestyle='-', linewidth=1, alpha=0.75)
        plt.title(f'Pacific Meridional Mode (PMM) Index - {year}')
        plt.xlabel('Month')
        plt.ylabel('PMM Index Value')
        plt.xticks(months, ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun',
                            'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'])
        ax = plt.gca()
        ymin, ymax = ax.get_ylim()
        y_range = ymax - ymin
        ax.set_ylim(ymin, ymax + y_range * 0.2)
        plt.grid(True, linestyle='--', alpha=0.3)
        plt.legend(loc='upper left')
        plt.tight_layout()

        temp_dir = 'temp'
        os.makedirs(temp_dir, exist_ok=True)
        img_path = os.path.join(temp_dir, f'PMM_{year}.png')
        plt.savefig(img_path, dpi=200)
        plt.close()

        return f"已显示{year}年PMM图表，图片已保存至: {img_path}"

    elif len(num) == 6:
        year = int(num[:4])
        month = int(num[4:])
        val_series = df[(df['Year'] == year) & (df['Month'] == month)]['PMM']
        if len(val_series) == 0:
            return f"{year}年{month}月无数据"

        pmm_value = val_series.iloc[0]
        total_count = len(df)
        rank = (df['PMM'] > pmm_value).sum() + 1
        return f"TIME:{year}-{month:02d}\nPMM value: {pmm_value:.3f}\nRank: {rank}/{total_count}"

    return "格式错误。请使用: *PMM YYYY 或 *PMM YYYYMM"
# --------------------- IOD 部分 ---------------------
IOD_DATA_PATH = 'iod_1.txt'  # 请根据实际路径调整

def load_iod_data():
    """加载 IOD 周数据，并转换为月平均数据（按起始日期归属月份）"""
    df = pd.read_csv(IOD_DATA_PATH, header=None, names=['Start', 'End', 'IOD'])
    # 将起始日期转为 datetime
    df['Date'] = pd.to_datetime(df['Start'].astype(str), format='%Y%m%d')
    df['Year'] = df['Date'].dt.year
    df['Month'] = df['Date'].dt.month
    # 过滤可能的异常值（如有需要）
    # 按月分组计算平均值
    monthly = df.groupby(['Year', 'Month'])['IOD'].mean().reset_index()
    # 构造一个包含所有年份月份的连续序列用于排名（避免缺失月份影响排名）
    all_months = pd.DataFrame([(y, m) for y in range(df['Year'].min(), df['Year'].max()+1) for m in range(1,13)],
                              columns=['Year', 'Month'])
    monthly = all_months.merge(monthly, on=['Year', 'Month'], how='left')
    return monthly

_df_iod = load_iod_data()

def query_iod(input_str):
    """
    处理 *IOD 指令
    输入：*IOD YYYY 或 *IOD YYYYMM
    返回：年份时生成图片并返回保存路径提示；年月时返回文本（值+排名）
    """
    if not input_str.strip().startswith('*'):
        return "格式错误。请使用: *IOD YYYY 或 *IOD YYYYMM"

    cmd = input_str.upper().strip()
    match = re.search(r'\d+', cmd)
    if not match:
        return "格式错误。请使用: *IOD YYYY 或 *IOD YYYYMM"

    num = match.group()
    df = _df_iod

    if len(num) == 4:
        year = int(num)
        year_data = df[df['Year'] == year]
        if year_data.empty or year_data['IOD'].isna().all():
            return f"{year}年无数据"

        plt.figure(figsize=(9, 6))
        months = range(1, 13)
        values = []
        for m in months:
            val = year_data[year_data['Month'] == m]['IOD']
            values.append(val.iloc[0] if len(val) > 0 else float('nan'))
        values = np.array(values)
        year_mean = np.nanmean(values)

        plt.fill_between(months, 0, values, where=values >= 0,
                         color='red', alpha=0.15, label='Positive Phase')
        plt.fill_between(months, 0, values, where=values < 0,
                         color='blue', alpha=0.15, label='Negative Phase')
        plt.hlines(y=year_mean, xmin=1, xmax=12, color='green', linestyle='--',
                   linewidth=2, alpha=0.5, label=f'Year Average ({year_mean:.3f})')
        plt.plot(months, values, '-', color='black', linewidth=2, label='IOD Index')
        plt.plot(months, values, 'o', color='black', markerfacecolor='white',
                 markeredgecolor='black', markersize=6, linewidth=0)
        plt.axhline(y=0, color='black', linestyle='-', linewidth=1, alpha=0.75)
        plt.title(f'Indian Ocean Dipole (IOD) Index - {year}')
        plt.xlabel('Month')
        plt.ylabel('IOD Index Value')
        plt.xticks(months, ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun',
                            'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'])
        ax = plt.gca()
        ymin, ymax = ax.get_ylim()
        y_range = ymax - ymin
        ax.set_ylim(ymin, ymax + y_range * 0.2)
        plt.grid(True, linestyle='--', alpha=0.3)
        plt.legend(loc='upper left')
        plt.tight_layout()

        temp_dir = 'temp'
        os.makedirs(temp_dir, exist_ok=True)
        img_path = os.path.join(temp_dir, f'IOD_{year}.png')
        plt.savefig(img_path, dpi=200)
        plt.close()

        return f"已显示{year}年IOD图表，图片已保存至: {img_path}"

    elif len(num) == 6:
        year = int(num[:4])
        month = int(num[4:])
        val_series = df[(df['Year'] == year) & (df['Month'] == month)]['IOD']
        if len(val_series) == 0 or pd.isna(val_series.iloc[0]):
            return f"{year}年{month}月无数据"

        iod_value = val_series.iloc[0]
        # 计算在所有非空月份中的排名（从高到低）
        valid_df = df.dropna(subset=['IOD'])
        total_count = len(valid_df)
        rank = (valid_df['IOD'] > iod_value).sum() + 1
        return f"TIME:{year}-{month:02d}\nIOD value: {iod_value:.3f}\nRank: {rank}/{total_count}"

    return "格式错误。请使用: *IOD YYYY 或 *IOD YYYYMM"
# --------------------- AMM 部分 ---------------------
AMM_DATA_PATH = 'amm.csv'  # 请根据实际路径调整

def load_amm_data():
    """加载 AMM 月数据"""
    df = pd.read_csv(AMM_DATA_PATH, skiprows=1, header=None,
                     names=['Date', 'AMM'])
    # 去除可能的空格
    df['Date'] = df['Date'].str.strip()
    df['Date'] = pd.to_datetime(df['Date'])
    # 剔除无效值（-9999 或 -99）
    df = df[df['AMM'] > -9000]
    df['Year'] = df['Date'].dt.year
    df['Month'] = df['Date'].dt.month
    return df

_df_amm = load_amm_data()

def query_amm(input_str):
    """
    处理 *AMM 指令
    输入：*AMM YYYY 或 *AMM YYYYMM
    返回：年份时生成图片并返回保存路径提示；年月时返回文本（值+排名）
    """
    if not input_str.strip().startswith('*'):
        return "格式错误。请使用: *AMM YYYY 或 *AMM YYYYMM"

    cmd = input_str.upper().strip()
    match = re.search(r'\d+', cmd)
    if not match:
        return "格式错误。请使用: *AMM YYYY 或 *AMM YYYYMM"

    num = match.group()
    df = _df_amm

    if len(num) == 4:
        year = int(num)
        year_data = df[df['Year'] == year]
        if year_data.empty:
            return f"{year}年无数据"

        plt.figure(figsize=(9, 6))
        months = range(1, 13)
        values = []
        for m in months:
            val = year_data[year_data['Month'] == m]['AMM']
            values.append(val.iloc[0] if len(val) > 0 else float('nan'))
        values = np.array(values)
        year_mean = np.nanmean(values)

        plt.fill_between(months, 0, values, where=values >= 0,
                         color='red', alpha=0.15, label='Positive Phase')
        plt.fill_between(months, 0, values, where=values < 0,
                         color='blue', alpha=0.15, label='Negative Phase')
        plt.hlines(y=year_mean, xmin=1, xmax=12, color='green', linestyle='--',
                   linewidth=2, alpha=0.5, label=f'Year Average ({year_mean:.3f})')
        plt.plot(months, values, '-', color='black', linewidth=2, label='AMM Index')
        plt.plot(months, values, 'o', color='black', markerfacecolor='white',
                 markeredgecolor='black', markersize=6, linewidth=0)
        plt.axhline(y=0, color='black', linestyle='-', linewidth=1, alpha=0.75)
        plt.title(f'Atlantic Meridional Mode (AMM) Index - {year}')
        plt.xlabel('Month')
        plt.ylabel('AMM Index Value')
        plt.xticks(months, ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun',
                            'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'])
        ax = plt.gca()
        ymin, ymax = ax.get_ylim()
        y_range = ymax - ymin
        ax.set_ylim(ymin, ymax + y_range * 0.2)
        plt.grid(True, linestyle='--', alpha=0.3)
        plt.legend(loc='upper left')
        plt.tight_layout()

        temp_dir = 'temp'
        os.makedirs(temp_dir, exist_ok=True)
        img_path = os.path.join(temp_dir, f'AMM_{year}.png')
        plt.savefig(img_path, dpi=200)
        plt.close()

        return f"已显示{year}年AMM图表，图片已保存至: {img_path}"

    elif len(num) == 6:
        year = int(num[:4])
        month = int(num[4:])
        val_series = df[(df['Year'] == year) & (df['Month'] == month)]['AMM']
        if len(val_series) == 0:
            return f"{year}年{month}月无数据"

        amm_value = val_series.iloc[0]
        total_count = len(df)
        rank = (df['AMM'] > amm_value).sum() + 1
        return f"TIME:{year}-{month:02d}\nAMM value: {amm_value:.3f}\nRank: {rank}/{total_count}"

    return "格式错误。请使用: *AMM YYYY 或 *AMM YYYYMM"
# --------------------- MJO 部分 ---------------------
MJO_DATA_PATH = 'rmm.74toRealtime.txt'  # 请根据实际路径调整

def load_mjo_data():
    """加载 MJO RMM 数据"""
    df = pd.read_csv(MJO_DATA_PATH, skiprows=2, sep='\s+',
                     names=['year', 'month', 'day', 'RMM1', 'RMM2', 'phase', 'amplitude', 'note'],
                     na_values=['1.E36', '999'])
    df = df.dropna(subset=['RMM1', 'RMM2'])
    df['Date'] = pd.to_datetime(df[['year', 'month', 'day']])
    return df

_df_mjo = load_mjo_data()

def query_mjo(input_str):
    """
    处理 *MJO 指令
    输入格式：*MJO YYYY-MM-DD YYYY-MM-DD
    返回：生成 MJO 轨迹图并返回图片保存路径提示
    """
    if not input_str.strip().startswith('*'):
        return "格式错误。请使用: *MJO YYYY-MM-DD YYYY-MM-DD"

    cmd = input_str.strip()
    parts = cmd.split()
    if len(parts) != 3:
        return "格式错误。请使用: *MJO YYYY-MM-DD YYYY-MM-DD"

    date1_str, date2_str = parts[1], parts[2]
    try:
        start_date = pd.to_datetime(date1_str).date()
        end_date = pd.to_datetime(date2_str).date()
    except:
        return "日期格式无效，请使用 YYYY-MM-DD 格式"

    if start_date > end_date:
        start_date, end_date = end_date, start_date  # 自动调换顺序

    df = _df_mjo
    mask = (df['Date'] >= pd.Timestamp(start_date)) & (df['Date'] <= pd.Timestamp(end_date))
    plot_df = df.loc[mask].sort_values('Date').copy()

    if len(plot_df) == 0:
        return f"{start_date} 至 {end_date} 之间没有 MJO 数据"

    # 开始绘图
    fig, ax = plt.subplots(figsize=(10, 10))
    # 背景圆和坐标轴
    ax.add_patch(plt.Circle((0, 0), 1, color='gray', fill=False, linestyle='--', linewidth=1.2))
    ax.axhline(0, color='gray', linewidth=0.8)
    ax.axvline(0, color='gray', linewidth=0.8)

    # 8条位相射线
    for i in range(8):
        angle = np.pi/4 * i
        ax.plot([0, 3.0 * np.cos(angle)], [0, 3.0 * np.sin(angle)],
                color='lightgray', linewidth=0.5, linestyle=':')
    # 位相编号
    for i in range(8):
        angle = np.pi/4 * i - np.pi/8
        x, y = 0.8 * np.cos(angle), 0.8 * np.sin(angle)
        ax.text(x, y, str(i+1), ha='center', va='center', fontsize=12, fontweight='bold', color='dimgray')

    # 四个方向的地理标签
    labels = [
        (0.5, 0.98, 'Western Pacific', 0, 'center', 'bottom'),
        (0.5, 0.02, 'Indian Ocean', 0, 'center', 'top'),
        (0.02, 0.5, 'West. Hem. and Africa', 90, 'center', 'bottom'),
        (0.98, 0.5, 'Maritime Continent', -90, 'center', 'bottom')
    ]
    for x, y, text, rotation, ha, va in labels:
        ax.text(x, y, text, transform=ax.transAxes,
                fontsize=12, fontweight='bold',
                ha=ha, va=va, rotation=rotation,
                bbox=dict(boxstyle='round,pad=0.4', facecolor='white', alpha=0.5, edgecolor='none'))

    # 轨迹线（渐变颜色表示时间）
    time_numeric = mdates.date2num(plot_df['Date'].values)
    norm = plt.Normalize(time_numeric.min(), time_numeric.max())
    cmap = plt.cm.plasma
    points = plot_df[['RMM1', 'RMM2']].values

    segments = np.array([points[:-1], points[1:]]).transpose(1, 0, 2)
    lc = LineCollection(segments, cmap=cmap, norm=norm, linewidths=2, alpha=0.8)
    lc.set_array(time_numeric[:-1])
    ax.add_collection(lc)

    sc = ax.scatter(points[:, 0], points[:, 1], c=time_numeric, cmap=cmap, norm=norm,
                    s=15, alpha=0.8, edgecolors='white', linewidth=0.3)

    # 起点和终点
    ax.scatter(points[0, 0], points[0, 1], color='green', s=150, edgecolor='white', linewidth=1.5, zorder=10)
    ax.scatter(points[-1, 0], points[-1, 1], color='red', s=150, edgecolor='white', linewidth=1.5, zorder=10)

    # 颜色条
    cbar = plt.colorbar(sc, ax=ax, shrink=0.7, pad=0.02)
    cbar.set_label('Date', fontsize=12)
    cbar.ax.yaxis.set_major_formatter(mdates.DateFormatter('%Y-%m-%d'))
    cbar.ax.tick_params(labelsize=9)

    ax.set_xlabel('RMM1', fontsize=14)
    ax.set_ylabel('RMM2', fontsize=14)
    ax.set_xlim(-3.2, 3.2)
    ax.set_ylim(-3.2, 3.2)
    ax.set_aspect('equal')
    ax.set_title(f'MJO Daily Trajectory\n{start_date} to {end_date}', fontsize=14)

    legend_elements = [
        Line2D([0], [0], color='green', marker='o', linestyle='None', markersize=8, label='Start'),
        Line2D([0], [0], color='red', marker='o', linestyle='None', markersize=8, label='End'),
        Line2D([0], [0], color='gray', linestyle='--', label='Amplitude = 1')
    ]
    ax.legend(handles=legend_elements, loc='upper right', fontsize=10)

    plt.tight_layout()

    # 保存图片
    temp_dir = 'temp'
    os.makedirs(temp_dir, exist_ok=True)
    img_path = os.path.join(temp_dir, f'MJO_{start_date}_{end_date}.png'.replace('-', ''))
    plt.savefig(img_path, dpi=200)
    plt.close()

    return f"已生成 MJO 轨迹图 ({start_date} 至 {end_date})，图片已保存至: {img_path}"
# --------------------- 调试入口 ---------------------
if __name__ == "__main__":
    # 测试 PDO
    print("=== PDO 测试 ===")
    print(query_pdo("*PDO 2024"))
    print(query_pdo("*PDO 202501"))
     # 测试 PMM
    print("\n=== PMM 测试 ===")
    print(query_pmm("*PMM 2024"))
    print(query_pmm("*PMM 202501"))
    # 测试 IOD
    print("\n=== IOD 测试 ===")
    print(query_iod("*IOD 2024"))
    print(query_iod("*IOD 202501"))
     # 测试 AMM
    print("\n=== AMM 测试 ===")
    print(query_amm("*AMM 2024"))
    print(query_amm("*AMM 202501"))
