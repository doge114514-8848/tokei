import matplotlib
matplotlib.use('Agg')
import cartopy.crs as ccrs
import cartopy.feature as cfeature
import warnings
warnings.filterwarnings('ignore')
import matplotlib.pyplot as plt
import matplotlib.transforms as mtransforms
import matplotlib.dates as mdates
from matplotlib.ticker import FuncFormatter
import numpy as np
import shapely.geometry as sgeom
import os
import random
import glob
import tempfile  # 添加tempfile模块
from datetime import datetime, timedelta
import pandas as pd

def run_seasonal_lottery(method, data_wpac, csv_wpac, data_natl, csv_natl, save_path=None):
    """
    运行随机季节生成器
    :param method: 方法，'wpac' 或 'natl'
    :param data_wpac: WPAC数据文件夹路径
    :param csv_wpac: WPAC ACE CSV文件路径
    :param data_natl: NATL数据文件夹路径
    :param csv_natl: NATL ACE CSV文件路径
    :param save_path: 图片保存路径，如果为None则使用临时目录
    :return: (统计文本, 地图图片路径, ACE图表路径)
    """

    if save_path is None:
        temp_dir = tempfile.gettempdir()
        # 在临时目录中创建专门的子文件夹
        save_path = os.path.join(temp_dir, "seasonal_lottery_image")
        print(f"使用临时目录: {save_path}")

    Method = method.lower()
    if Method == 'wpac':  # WPAC@XRQ
        # 文件路径配置
        DATA_FOLDER = data_wpac
        CSV_PATH = csv_wpac
        
        # 地图显示范围
        MAP_LAT_MIN = 5.0
        MAP_LAT_MAX = 45.0
        MAP_LON_MIN = 100.0
        MAP_LON_MAX = 180.0
        
        # ACE计算过滤范围
        FILTER_LAT_MIN = 0
        FILTER_LAT_MAX = 50
        FILTER_LON_MIN = 100
        FILTER_LON_MAX = 180
        
        # 其他参数
        RANDOM_SELECT_MIN = 13  # 最少文件数
        RANDOM_SELECT_MAX = 47  # 最多文件数
        
    elif Method == 'natl':  # NATL@BST
        # 文件路径配置
        DATA_FOLDER = data_natl
        CSV_PATH = csv_natl
        
        # 地图显示范围
        MAP_LAT_MIN = 5.0
        MAP_LAT_MAX = 50.0
        MAP_LON_MIN = 270.0
        MAP_LON_MAX = 350.0
        
        # ACE计算过滤范围
        FILTER_LAT_MIN = -90
        FILTER_LAT_MAX = 90
        FILTER_LON_MIN = 180
        FILTER_LON_MAX = 360
        
        # 其他参数
        RANDOM_SELECT_MIN = 1  # 最少文件数
        RANDOM_SELECT_MAX = 35  # 最多文件数
    else:
        raise ValueError(f"未知的方法: {method}")
    
    DPI = 250  # 输出图片DPI
    FIG_WIDTH = 12.0  # 地图宽度
    FIG_HEIGHT = 8.0  # 地图高度
    MARKER_SIZE = 5.0  # 标记大小
    RANGE_VALUE = 5.0  # 地图范围扩展值
    
    # ==================== 基础工具函数 ====================
    
    plt.rcParams['font.sans-serif'] = 'Arial'
    plt.rcParams['axes.unicode_minus'] = False
    
    def load_ace_statistics(csv_path):
        """
        读取CSV (Date, ACE)，计算每日累积ACE的统计分布
        返回用于绘图的每日统计序列（Min, Max, P10, P25, Median, P75, P90）
        """
        if not os.path.exists(csv_path):
            print(f"警告: CSV文件不存在: {csv_path}")
            return None
        
        try:
            # 1. 读取数据
            df = pd.read_csv(csv_path)
            df['Date'] = pd.to_datetime(df['Date'], format='%Y%m%d')
            
            # 2. 确保日期覆盖完整，填补缺失日期为0
            # 获取数据的年份范围
            min_year = df['Date'].dt.year.min()
            max_year = df['Date'].dt.year.max()
            
            # 创建一个覆盖所有年份每一天的完整日期索引
            full_idx = pd.date_range(start=f'{min_year}-01-01', end=f'{max_year}-12-31', freq='D')
            
            # 设置索引并重新采样，缺失值填0
            df = df.set_index('Date')
            df = df.reindex(full_idx, fill_value=0)
            df['Year'] = df.index.year
            df['MM-DD'] = df.index.strftime('%m-%d')
            
            # 3. 计算每一年的【每日累积ACE】
            # Pivot表：行=MM-DD，列=Year，值=当日ACE
            daily_ace = df.pivot_table(index='MM-DD', columns='Year', values='ACE', aggfunc='sum')
            
            # 处理闰年问题：如果某年没有02-29，该处为NaN，应当填补为0（当日无产出）
            daily_ace = daily_ace.fillna(0)
            cumsum_ace = daily_ace.cumsum()
            
            # 4. 计算行统计量 (跨年份的统计)
            stats = {
                'min': cumsum_ace.min(axis=1),
                'max': cumsum_ace.max(axis=1),
                'p10': cumsum_ace.quantile(0.10, axis=1),
                'p25': cumsum_ace.quantile(0.25, axis=1),
                'median': cumsum_ace.median(axis=1),
                'p75': cumsum_ace.quantile(0.75, axis=1),
                'p90': cumsum_ace.quantile(0.90, axis=1),
                'mean': cumsum_ace.mean(axis=1),
                'yearly_totals': cumsum_ace.iloc[-1].values, # 每一年的最终总ACE
                'index_date_str': cumsum_ace.index.tolist() # ['01-01', ... '12-31']
            }
            
            return stats
            
        except Exception as e:
            print(f"读取或处理CSV文件时出错: {e}")
            import traceback
            traceback.print_exc()
            return None
    
    def category(wind):
        """根据风速返回SSHS级别"""
        if wind >= 137: return 'CAT5'
        elif wind >= 113: return 'CAT4'
        elif wind >= 96: return 'CAT3'
        elif wind >= 83: return 'CAT2'
        elif wind >= 64: return 'CAT1'
        elif wind >= 34: return 'TS'
        else: return 'TD'
    
    def bestscale(latmax, latmin, lonmax, lonmin):
        """计算最佳显示范围，宽长比固定为0.618"""
        latmid = (latmax + latmin) / 2
        lonmid = (lonmax + lonmin) / 2
        deltalat = latmax - latmin
        deltalon = lonmax - lonmin
        
        if deltalon == 0:
            deltalon = 1
        
        if deltalat / deltalon > 0.618:
            deltalon = deltalat / 0.618
            lonmax = lonmid + deltalon / 2
            lonmin = lonmid - deltalon / 2
        else:
            deltalat = deltalon * 0.618
            latmax = latmid + deltalat / 2
            latmin = latmid - deltalat / 2
        
        return latmax, latmin, lonmax, lonmin
    
    def old_fitcolor(cat):
        """根据级别返回旧版颜色"""
        colors = {
            'CAT5': '#ff5e5e', 'CAT4': '#ff8f1d', 'CAT3': '#ffbe49',
            'CAT2': '#ffe473', 'CAT1': '#ffffc7', 'TS': '#03f8f9', 'TD': '#59bbff'
        }
        return colors.get(cat, '#59bbff')
    
    def fitmarker(level):
        """根据级别返回标记形状"""
        if level in ['TD', 'TS', 'TY', 'ST', 'HU','MH']: return 'o'
        elif level in ['SS', 'SD']: return 's'
        elif level in ['DB','LO','WV','MD','EX','ET']: return '^'
        else: return 'o'
    
    def format_lon(x, pos):
        """格式化经度标签 (0-360转换回-180~180)"""
        lon = (x + 180) % 360 - 180
        if abs(lon) < 1e-6: return "0°"
        if abs(abs(lon) - 180) < 1e-6: return "180°"
        
        suffix = 'E' if lon > 0 else 'W'
        return f"{abs(lon):g}°{suffix}"
    
    # ==================== 地图边界处理 ====================
    def get_map_boundary(ax):
        """获取地图边界"""
        spine = ax.spines['geo']
        path = spine.get_path()
        return sgeom.LineString(path.vertices)
    
    def find_side(ls, side):
        """找到地图边界的指定边"""
        minx, miny, maxx, maxy = ls.bounds
        points = {
            'left': [(minx, miny), (minx, maxy)],
            'right': [(maxx, miny), (maxx, maxy)],
            'bottom': [(minx, miny), (maxx, miny)],
            'top': [(minx, maxy), (maxx, maxy)]
        }
        return sgeom.LineString(points[side])
    
    # ==================== 标签绘制 ====================
    def lambert_xticks(ax, ticks, fig):
        """绘制x轴刻度标签"""
        te = lambda xy: (xy[0][0], xy[1][0])
        lc = lambda t, n, b: np.vstack((np.zeros(n) + t, np.linspace(b[2] - 1, b[3] + 1, n))).T
        
        xticks, xticklabels = _lambert_ticks(ax, ticks, 'bottom', lc, te)
        
        ax.xaxis.set_ticks([])
        formatter = ax.xaxis.get_major_formatter()
        
        offset_points = 5
        offset = mtransforms.ScaledTranslation(0, offset_points/72., fig.dpi_scale_trans)
        trans = ax.transData + offset
        
        for tick, label in zip(xticks, xticklabels):
            txt = formatter(label)
            ax.text(tick[0], tick[1], txt,
                    transform=trans,
                    fontsize=8, color='white', rotation=0, alpha=0.8,
                    ha='center', va='bottom', weight=600,
                    zorder=30)
    
    def lambert_yticks(ax, ticks, fig):
        """绘制y轴刻度标签"""
        te = lambda xy: (xy[0][0], xy[1][0])
        lc = lambda t, n, b: np.vstack((np.linspace(b[0] - 1, b[1] + 1, n), np.zeros(n) + t)).T
        
        yticks, yticklabels = _lambert_ticks(ax, ticks, 'left', lc, te)
        
        ax.yaxis.set_ticks([])
        formatter = ax.yaxis.get_major_formatter()
        
        offset_points = 5
        offset = mtransforms.ScaledTranslation(offset_points/72., 0, fig.dpi_scale_trans)
        trans = ax.transData + offset
        
        for tick, label in zip(yticks, yticklabels):
            txt = formatter(label)
            ax.text(tick[0], tick[1], txt,
                    transform=trans,
                    fontsize=8, color='white', rotation=0, alpha=0.8,
                    ha='left', va='center', weight=600,
                    zorder=30)
            
    def _lambert_ticks(ax, ticks, tick_location, line_constructor, tick_extractor):
        """生成兰伯特投影下的刻度位置"""
        outline_patch = get_map_boundary(ax)
        axis = find_side(outline_patch, tick_location)
        n_steps = 30
        extent = ax.get_extent(ccrs.PlateCarree())
        _ticks = []
        valid_indices = []
        MIN_DISTANCE = 20
        
        for i, t in enumerate(ticks):
            xy = line_constructor(t, n_steps, extent)
            try:
                proj_xyz = ax.projection.transform_points(ccrs.Geodetic(), xy[:, 0], xy[:, 1])
                xyt = proj_xyz[..., :2]
            except Exception:
                continue

            if not np.all(np.isfinite(xyt)):
                mask = np.all(np.isfinite(xyt), axis=1)
                xyt = xyt[mask]
            
            if len(xyt) < 2:
                continue
            ls = sgeom.LineString(xyt.tolist())
            try:
                locs = axis.intersection(ls)
            except Exception:
                continue
            
            if not locs or locs.is_empty:
                continue
            
            if isinstance(locs, sgeom.Point):
                loc_points = [locs]
            else:
                loc_points = list(locs.geoms) if hasattr(locs, 'geoms') else [locs]
            
            for loc in loc_points:
                try:
                    tick = tick_extractor(loc.xy)
                    too_close = False
                    for existing_tick in _ticks:
                        dist = np.sqrt((tick[0]-existing_tick[0])**2 + (tick[1]-existing_tick[1])**2)
                        if dist < MIN_DISTANCE:
                            too_close = True
                            break
                    if not too_close:
                        _ticks.append(tick)
                        valid_indices.append(i)
                except Exception:
                    continue
        
        unique_indices = sorted(list(set(valid_indices)))
        ticklabels = [ticks[i] for i in unique_indices]
        return _ticks, ticklabels
    
    def parse_bst_file(filepath):
        """解析BST文件"""
        data = {'lat': [], 'lon': [], 'wind': [], 'level': [], 'hour': [], 'datetime_str': [], 'cat': [], 'marker': []}
        with open(filepath, 'r') as f:
            for line in f:
                parts = [p.strip() for p in line.split(',')]
                if len(parts) < 9:
                    continue
                try:
                    lat_str = parts[6].strip() if len(parts) > 6 else ""
                    if not lat_str: continue
                    lat_val = float(lat_str[:-1]) / 10.0
                    if lat_str.endswith('S'): lat_val = -lat_val
                    elif lat_str.endswith('N'): lat_val = abs(lat_val)
                    
                    lon_str = parts[7].strip() if len(parts) > 7 else ""
                    if not lon_str: continue
                    lon_val = float(lon_str[:-1]) / 10.0
                    if lon_str.endswith('W'): lon_val = 360 - lon_val if lon_val != 0 else 0.0
                    elif lon_str.endswith('E'): lon_val = abs(lon_val)
                    
                    wind_str = parts[8].strip() if len(parts) > 8 else ""
                    if not wind_str: continue
                    wind = int(wind_str)
                    
                    level = ""
                    if len(parts) > 10: level = parts[10].strip()
                    elif len(parts) > 9: level = parts[9].strip()
                    if not level:
                        if wind >= 34: level = "TS"
                        else: level = "TD"
                    
                    datetime_str = parts[2].strip() if len(parts) > 2 else ""
                    hour = 0
                    if datetime_str and len(datetime_str) >= 10:
                        hour = int(datetime_str[-2:])
                    elif datetime_str and len(datetime_str) >= 6:
                        hour = int(datetime_str[-2:])
                    
                    cat = category(wind)
                    marker = fitmarker(level)
                    
                    data['lat'].append(lat_val)
                    data['lon'].append(lon_val)
                    data['wind'].append(wind)
                    data['level'].append(level)
                    data['hour'].append(hour)
                    data['datetime_str'].append(datetime_str)
                    data['cat'].append(cat)
                    data['marker'].append(marker)
                    
                except (ValueError, IndexError, AttributeError):
                    continue
        return data
    
    def is_tropical(level):
        """判断是否为热带性质"""
        if not level: return True
        tropical_codes = ['TD', 'TS', 'STS', 'TY', 'STY', 'ST', 'HU','MH']
        return level in tropical_codes
    
    def calculate_ace_and_stats_filtered(all_data, filenames):
        """
        计算总ACE和各强度等级数量（带地理范围过滤）
        同时返回每日累积ACE用于绘制折线图
        """
        total_ace = 0.0
        cat5_count = 0
        cat3_count = 0
        cat1_count = 0
        typhoon_count = 0
        
        storm_max_winds_in_box = {} 
        
        strongest_wind_in_box = 0
        strongest_storm_name = ""
        
        # 初始化全年字典
        daily_ace_map = {}  # 每日ACE
        daily_ace_cum_map = {}  # 累积ACE
        # 使用闰年2024作为基准，确保包含02-29
        base_date = datetime(2024, 1, 1)
        for i in range(366):
            d = base_date + timedelta(days=i)
            key = d.strftime("%m-%d")
            daily_ace_map[key] = 0.0
            daily_ace_cum_map[key] = 0.0

        for idx, data in enumerate(all_data):
            storm_name = filenames[idx] if idx < len(filenames) else f"Storm_{idx+1}"
            storm_max_winds_in_box[storm_name] = 0
            
            hourly_records = {}
            for i in range(len(data['hour'])):
                key_dt = data['datetime_str'][i] # YYYYMMDDHH
                if key_dt not in hourly_records:
                    hourly_records[key_dt] = {
                        'hour': data['hour'][i], 
                        'wind': data['wind'][i],
                        'level': data['level'][i],
                        'lat': data['lat'][i],
                        'lon': data['lon'][i],
                        'dt_obj': None
                    }
                    try:
                        if len(key_dt) == 10:
                            hourly_records[key_dt]['dt_obj'] = datetime.strptime(key_dt, "%Y%m%d%H")
                    except:
                        pass
                else:
                    if data['wind'][i] > hourly_records[key_dt]['wind']:
                        hourly_records[key_dt]['wind'] = data['wind'][i]
                        hourly_records[key_dt]['level'] = data['level'][i]
                        hourly_records[key_dt]['lat'] = data['lat'][i]
                        hourly_records[key_dt]['lon'] = data['lon'][i]
            
            has_entered_box = False
            
            for rec in hourly_records.values():
                lat = rec['lat']
                lon = rec['lon']
                wind = rec['wind']
                
                # 使用自定义的过滤范围
                in_box = (FILTER_LAT_MIN <= lat <= FILTER_LAT_MAX) and (FILTER_LON_MIN <= lon <= FILTER_LON_MAX)
                
                if in_box:
                    has_entered_box = True
                    if wind > storm_max_winds_in_box[storm_name]:
                        storm_max_winds_in_box[storm_name] = wind
                    
                    if wind >= 35 and is_tropical(rec['level']) and rec['hour'] in [0, 6, 12, 18]:
                        ace_val = (wind ** 2) / 10000.0
                        total_ace += ace_val
                        
                        if rec['dt_obj']:
                            day_key = rec['dt_obj'].strftime("%m-%d")
                            if day_key in daily_ace_map:
                                daily_ace_map[day_key] += ace_val

            if not has_entered_box:
                storm_max_winds_in_box[storm_name] = 0

        valid_storms_count = 0
        for name, max_w in storm_max_winds_in_box.items():
            if max_w > 0:
                valid_storms_count += 1
                if max_w > strongest_wind_in_box:
                    strongest_wind_in_box = max_w
                    strongest_storm_name = name
                
                if max_w > 137: cat5_count += 1
                if max_w > 96: cat3_count += 1
                if max_w > 64: 
                    cat1_count += 1
                    typhoon_count += 1
        
        # 计算累积ACE
        sorted_days = sorted(daily_ace_map.keys())
        current_acc = 0.0
        for day in sorted_days:
            current_acc += daily_ace_map[day]
            daily_ace_cum_map[day] = current_acc
        
        ts_data = {
            'days': sorted_days,
            'ace_daily': [daily_ace_map[d] for d in sorted_days],  # 每日ACE
            'ace_accum': [daily_ace_cum_map[d] for d in sorted_days]  # 累积ACE
        }

        return (total_ace, valid_storms_count, typhoon_count, cat3_count, cat5_count, 
                strongest_wind_in_box, strongest_storm_name, ts_data)
    
    def plot_ace_chart_with_hist(ts_data, save_path, dpi, seed_info, total_ace, ace_stats=None):
        """
        绘制包含累积ACE折线图和每日ACE柱状图的完整图表
        完全复刻参考例图样式
        """
        days = ts_data['days']
        ace_daily = ts_data['ace_daily']  # 每日ACE
        ace_accum = ts_data['ace_accum']  # 累积ACE
        
        # 使用闰年作为x轴基准（覆盖02-29）
        dates = [datetime.strptime(f"2024-{d}", "%Y-%m-%d") for d in days]
        
        # 创建包含两个子图的图表
        fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10, 8), dpi=dpi, 
                                       gridspec_kw={'height_ratios': [5, 1], 'hspace': 0},
                                       sharex=True)  # 共享x轴
        
        # 定义颜色方案
        COLOR_MIN_MAX = '#E0F2F1'  # 极浅
        COLOR_P10_P90 = '#B2DFDB'  # 浅
        COLOR_P25_P75 = '#80CBC4'  # 中等
        COLOR_MEDIAN  = '#00897B'  # 深色中位线 
        COLOR_DAILY_BAR = '#00A3A3'  # ACE柱状图颜色
        
        # -------------------- 子图1: 累积ACE折线图 --------------------
        rank_text = ""
        if ace_stats is not None:
            # 对齐历史数据到当前的日期序列
            hist_min = [ace_stats['min'].get(d, 0) for d in days]
            hist_max = [ace_stats['max'].get(d, 0) for d in days]
            hist_p10 = [ace_stats['p10'].get(d, 0) for d in days]
            hist_p90 = [ace_stats['p90'].get(d, 0) for d in days]
            hist_p25 = [ace_stats['p25'].get(d, 0) for d in days]
            hist_p75 = [ace_stats['p75'].get(d, 0) for d in days]
            hist_median = [ace_stats['median'].get(d, 0) for d in days]
            hist_mean = [ace_stats['mean'].get(d, 0) for d in days]
            
            # 1. 绘制 Min - Max 范围 (最底层)
            # 2. 绘制 P10 - P90 范围
            # 3. 绘制 P25 - P75 范围 (IQR)
            ax1.fill_between(dates, hist_min, hist_max, color=COLOR_MIN_MAX, alpha=1.0, label='Min - Max', zorder=1)
            ax1.fill_between(dates, hist_p10, hist_p90, color=COLOR_P10_P90, alpha=1.0, label='P10 - P90', zorder=2)
            ax1.fill_between(dates, hist_p25, hist_p75, color=COLOR_P25_P75, alpha=1.0, label='P25 - P75', zorder=3)
            # 4. 绘制中位线 (实线，深色)
            final_median = hist_median[-1]
            final_mean = hist_mean[-1]
            ax1.plot(dates, hist_median, color=COLOR_MEDIAN, linewidth=2, 
                    label=f'Median ({final_median:.4f})', zorder=4, linestyle='solid')
            
            # 计算排名
            yearly_values = ace_stats['yearly_totals']
            rank = np.sum(yearly_values > total_ace) + 1
            total_years = len(yearly_values) + 1
            rank_text = f"Rank {rank}/{total_years}"
        
        # 5. 绘制当前季节的 ACE 曲线 (双色描边风格：黑线白描边)
        # 底层白色粗线 (Outline)
        ax1.plot(dates, ace_accum, color='white', linewidth=4.5, zorder=10)
        # 上层黑色细线 (Core)
        ax1.plot(dates, ace_accum, color='black', linewidth=2.5, zorder=12, label=f'Current ({total_ace:.4f})')
        
        # 累积ACE折线图设置
        ax1.grid(True, alpha=0.3, linestyle='--', linewidth=0.5, zorder=15)
        
        # 移除上子图的底部边框和x轴刻度，使其与下子图无缝连接
        ax1.spines['bottom'].set_visible(False)
        ax1.tick_params(axis='x', which='both', length=0, labelbottom=False)
        
        ax1.set_ylim(0, total_ace * 1.25)
        ax1.yaxis.tick_right()
        
        # -------------------- 子图2: 每日ACE柱状图 --------------------
        # 绘制每日ACE柱状图
        ax2.bar(dates, ace_daily, width=1, color=COLOR_DAILY_BAR, linewidth=0.5, zorder=10)
        
        # 每日ACE柱状图设置
        ax2.grid(True, alpha=0.3, linestyle='--', linewidth=0.5, zorder=5)
        ax2.set_ylim(0, max(ace_daily) * 1.15 if max(ace_daily) > 0 else 5)
        
        # Y轴刻度在右侧
        ax2.yaxis.tick_left()
        
        # -------------------- 共享设置 --------------------
        # X轴设置: 显示月份 01-01, 02-01 ...
        ax2.xaxis.set_major_locator(mdates.MonthLocator())
        ax2.xaxis.set_major_formatter(mdates.DateFormatter('%m-%d'))
        
        # 设置两个子图的X轴范围相同
        ax1.set_xlim(dates[0], dates[-1])
        ax2.set_xlim(dates[0], dates[-1])
        
        # 边框设置
        for ax in [ax1, ax2]:
            for spine_name, spine in ax.spines.items():
                spine.set_linewidth(1.5)
                spine.set_color('black')
                spine.set_zorder(12)
            
            ax.tick_params(axis='both', which='major', length=6, width=1.5, labelsize=8, direction='out')
        
        # 设置标题和统计信息
        ace_diff = total_ace - final_mean if ace_stats else 0
        
        if Method == 'wpac': 
            ax1.set_title("@XRQ WPAC Random Season ACE Chart ", loc='left', fontsize=10)
        elif Method == 'natl': 
            ax1.set_title("@BST NATL Random Season ACE Chart ", loc='left', fontsize=10)
            
        ax1.set_title(f"Total ACE = {total_ace:.4f} ({ace_diff:+.2f}) | {rank_text}", loc='right', fontsize=10)
        # 图例（仅放在折线图）
        ax1.legend(loc='upper left', fontsize=8, labelspacing=0.5, handletextpad=0.5, frameon=False)
        bar_legend = plt.Rectangle((0, 0), 1, 1, fc=COLOR_DAILY_BAR)
        ax2.legend([bar_legend], ['Daily ACE'], loc='upper left', 
              fontsize=8, labelspacing=0.5, handletextpad=0.5, frameon=False)
        
        # 自动调整日期标签旋转，防止重叠
        fig.autofmt_xdate(rotation=0, ha='center')
        
        ace_filename = f"ACE_Chart_Style{seed_info}.png"
        ace_full_path = os.path.join(save_path, ace_filename)
        plt.savefig(ace_full_path, dpi=dpi, bbox_inches='tight')
        plt.close(fig)
        
        return ace_full_path
    
    # ==================== 主绘图函数 ====================
    def plot_selected_files(filepaths, folder_path, ace_stats=None):
        """绘制选定的文件"""
        if not filepaths:
            print("未选择文件")
            return None
        
        print(f'选择了 {len(filepaths)} 个文件')
        
        all_data = []  
        latmax, latmin = MAP_LAT_MAX, MAP_LAT_MIN
        lonmax, lonmin = MAP_LON_MAX, MAP_LON_MIN
        filenames = []
        
        for filepath in filepaths:
            filename = os.path.basename(filepath)
            name_without_ext = os.path.splitext(filename)[0]
            filenames.append(name_without_ext)
            
            data = parse_bst_file(filepath)
            if not data['lat']: continue
            all_data.append(data)
        
        if not all_data:
            print("未读取到有效数据")
            return None
        
        # 计算统计数据 (带范围限制)
        (total_ace, all_storms_count, typhoon_count, cat3_count, cat5_count, 
         strongest_wind, strongest_storm_name, ts_data) = calculate_ace_and_stats_filtered(all_data, filenames)
        
        # 固定设置
        if not os.path.exists(save_path):
            os.makedirs(save_path)
        
        # --- 绘制地图 ---
        if latmax > 0 and latmin > 0: cutoff = -80
        elif latmax < 0 and latmin < 0: cutoff = 80
        else: cutoff = 0
        
        latmax, latmin, lonmax, lonmin = bestscale(
            MAP_LAT_MAX + RANGE_VALUE, MAP_LAT_MIN - RANGE_VALUE, 
            MAP_LON_MAX + RANGE_VALUE, MAP_LON_MIN - RANGE_VALUE
        )
        center_lon, center_lat = (lonmax + lonmin) / 2, (latmax + latmin) / 2
        
        proj = ccrs.LambertConformal(
            central_longitude=center_lon, central_latitude=center_lat,
            standard_parallels=(latmin, latmax), cutoff=cutoff
        )
        
        fig = plt.figure(figsize=[FIG_WIDTH, FIG_HEIGHT])
        ax = fig.add_axes([0, 0, 1, 1], projection=proj)
        ax.set_extent([lonmin, lonmax, latmin, latmax], crs=ccrs.PlateCarree())
        
        ax.add_feature(cfeature.OCEAN.with_scale('50m'), color='#002244', alpha=1)
        ax.add_feature(cfeature.LAND.with_scale('50m'), color='#307050', alpha=1)
        ax.add_feature(cfeature.COASTLINE.with_scale('50m'), color='#307050', alpha=1)

        for i, data in enumerate(all_data):
            ax.plot(data['lon'], data['lat'], color='w', linewidth=1.5, 
                    transform=ccrs.Geodetic(), zorder=5+i)
            for j in range(len(data['lon'])):
                ax.plot(data['lon'][j], data['lat'][j],
                        color=old_fitcolor(data['cat'][j]), marker=data['marker'][j],
                        markersize=MARKER_SIZE, transform=ccrs.PlateCarree(),
                        zorder=10+i*len(data['lon'])+j)
        
        # 绘制网格和标签
        lon_step, lat_step = 10, 10
        lon_margin, lat_margin = 20, 20
        lon_ticks = np.arange(np.floor((lonmin-lon_margin)/lon_step)*lon_step, np.ceil((lonmax+lon_margin)/lon_step)*lon_step+0.1, lon_step)
        lat_ticks = np.arange(np.floor((latmin-lat_margin)/lat_step)*lat_step, np.ceil((latmax+lat_margin)/lat_step)*lat_step+0.1, lat_step)
        grid_lon_ticks = (lon_ticks + 180) % 360 - 180
        ax.gridlines(xlocs=grid_lon_ticks, ylocs=lat_ticks, linestyle='--', lw=0.7, color='#66CC99', alpha=0.7, zorder=1)
        
        ax.xaxis.set_major_formatter(FuncFormatter(format_lon))
        ax.yaxis.set_major_formatter(FuncFormatter(lambda x, pos: f"{abs(x):g}°{'N' if x >= 0 else 'S'}" if x != 0 else "0°"))
        
        fig.canvas.draw()
        
        lambert_xticks(ax, lon_ticks, fig)
        lambert_yticks(ax, lat_ticks, fig)
        
        if Method == 'wpac':
            sea_region='Western Pacific'
            tc='Typhoons'
        elif Method == 'natl':
            sea_region='North Atlantic'
            tc='Hurricanes'
                
        # 统计信息
        stats_lines = [
            f"{sea_region}",
            "Random season",
            f"ACE = {total_ace:.4f}",
            "",
            f"Total storms:    {all_storms_count}",
            f"{tc}:    {typhoon_count}",
            f"Category 3+:    {cat3_count}",
            f"Category 5+:    {cat5_count}",
            "",
            f"Strongest storms ({strongest_wind}kt):",
            f"    {strongest_storm_name[-8:].upper()}" if strongest_storm_name else "    N/A"
        ]
        
        stats_text = "\n".join(stats_lines)
        
        plt.axis('off')
        plt.tight_layout(pad=0)
        
        seed_info = f"_seed_{random.randint(1000, 9999)}"
        save_filename = f"Random_Season_Map{seed_info}.png"
        save_full_path = os.path.join(save_path, save_filename)
        
        print('正在绘制地图...')
        plt.savefig(save_full_path, dpi=DPI, pad_inches=0, bbox_inches='tight', transparent=True)
        plt.close(fig)
        
        # --- 绘制ACE图表（包含折线图和柱状图）---
        print('正在绘制ACE图表...')
        ace_chart_path = plot_ace_chart_with_hist(ts_data, save_path, DPI, seed_info, total_ace, ace_stats)
        
        return len(filepaths), stats_text, save_full_path, ace_chart_path
    
    # ==================== 主程序逻辑 ====================
    print("拼好季 - 随机季节生成器")
    
    # 检查文件夹路径
    if not os.path.exists(DATA_FOLDER):
        print(f"错误: 数据文件夹不存在: {DATA_FOLDER}")
        raise FileNotFoundError(f"数据文件夹不存在: {DATA_FOLDER}")
    
    # 创建保存路径（已在上面的保存路径处理中处理）
    if not os.path.exists(save_path):
        os.makedirs(save_path)
    
    # 加载ACE统计数据
    ace_stats = None
    if CSV_PATH and os.path.exists(CSV_PATH):
        ace_stats = load_ace_statistics(CSV_PATH)
        if ace_stats is None:
            print("无法加载ACE统计数据")
    else:
        print("警告: 未提供ACE统计数据CSV文件，将仅绘制当前季节图表")
    
    # 获取所有数据文件
    data_files = []
    for ext in ['*.dat', '*.txt']:
        data_files.extend(glob.glob(os.path.join(DATA_FOLDER, ext)))
    
    if not data_files:
        print(f"错误: 在文件夹中未找到.dat或.txt文件\n{DATA_FOLDER}")
        raise FileNotFoundError(f"在文件夹中未找到数据文件: {DATA_FOLDER}")
    
    total_files = len(data_files)
    print(f"一共 {total_files} 个数据文件")
    
    # 随机选择文件
    num_to_select = random.randint(RANDOM_SELECT_MIN, RANDOM_SELECT_MAX)
    if num_to_select > total_files: 
        num_to_select = total_files
    
    selected_files = random.sample(data_files, num_to_select)
    for i, file_path in enumerate(selected_files, 1):
        file_name = os.path.basename(file_path)
        print(f"  {i}. {file_name[-12:-4].upper()}")
    
    # 绘制图表
    result = plot_selected_files(selected_files, DATA_FOLDER, ace_stats)
    
    if result:
        num_selected, stats_text, map_path, ace_path = result
        print(f"\n选择了 {num_selected} 个文件")
        print(f"地图已保存到: {map_path}")
        print(f"ACE图表已保存到: {ace_path}")
        return num_selected, stats_text, map_path, ace_path
    else:
        raise RuntimeError("图表生成失败")

# 使用示例
if __name__ == "__main__":
    # 测试调用 - 使用临时目录
    try:
        # 假设你有一些测试数据路径
        test_data_wpac = "./test_data/wpac"
        test_csv_wpac = "./test_data/wpac_ace.csv"
        test_data_natl = "./test_data/natl"
        test_csv_natl = "./test_data/natl_ace.csv"
        
        # 调用函数，不传递save_path参数，将使用临时目录
        result = run_seasonal_lottery(
            method='wpac',
            data_wpac=test_data_wpac,
            csv_wpac=test_csv_wpac,
            data_natl=test_data_natl,
            csv_natl=test_csv_natl,
            save_path=None  # 使用临时目录
        )
        
        if result:
            num_selected, stats_text, map_path, ace_path = result
            print(f"\n统计信息:")
            print(stats_text)
            print(f"\n文件路径:")
            print(f"地图: {map_path}")
            print(f"ACE图表: {ace_path}")
            
    except Exception as e:
        print(f"运行出错: {e}")
