import pandas as pd
import matplotlib.pyplot as plt
import cartopy.crs as ccrs
from datetime import datetime, timedelta
import numpy as np
import cartopy.feature as cfeature
import os
import glob
import matplotlib.ticker as mticker
from PIL import Image
import tempfile
import re
plt.rcParams['font.sans-serif'] = 'Trebuchet MS'

# 区域配置参数
REGION_CONFIG = {
    'WP': {'extent': [97.5, 180, -2.5, 52.5], 'lon_offset': 2.5, 'fixed_lines': {
        '24h': [[127, 34], [127, 22], [119, 18], [119, 11], [113, 4.5], [105, 0]],
        '48h': [[132, 34], [132, 15], [120, 0], [105, 0]],
        'PASGA': [[120, 25], [120, 21], [115, 15], [115, 5], [135, 5], [135, 25], [120, 25]]
    }},
    'AL': {'extent': [-102.5, -7.5, 2.5, 57.5], 'lon_offset': 2.5, 'fixed_lines': {}},
    'NI': {'extent': [37.5, 102.5, -2.5, 37.5], 'lon_offset': 2.5, 'fixed_lines': {}},
    'EP': {'extent': [-177.5, -92.5, 2.5, 52.5], 'lon_offset': -2.5, 'fixed_lines': {}}
}

COLOR_THRESHOLDS = [
    (155, '#FE00FF'), (140, '#FF287F'), (115, '#FF1837'),
    (100, '#FF8920'), (85, '#FFBF17'), (65, '#FFF589'),
    (35, '#00FF4B'), (25, '#047BFF'), (0, 'gray')
]

def parse_input_string(input_str):
    """
    解析输入字符串，提取区域和时间
    
    参数:
        input_str: 格式如 'WP 2025092018' 或 'WPAC 2025092018' 或 '2025092018'
    
    返回:
        (region_code, target_time_str)
    """
    # 去掉空格，分割区域和时间
    parts = input_str.strip().upper().split()
    
    if len(parts) == 1:
        # 只有时间，默认使用WP区域
        time_part = parts[0]
        if re.match(r'^\d{10}$', time_part):
            return 'WP', time_part
        else:
            raise ValueError("时间格式错误，应为YYYYMMDDHH格式")
    
    elif len(parts) == 2:
        region_part, time_part = parts
        
        # 验证时间格式
        if not re.match(r'^\d{10}$', time_part):
            raise ValueError("时间格式错误，应为YYYYMMDDHH格式")
        
        # 映射区域代码
        region_map = {
            'WP': 'WP', 'WPAC': 'WP',
            'AL': 'AL', 'NATL': 'AL',
            'NI': 'NI', 'NIO': 'NI',
            'EP': 'EP', 'EPAC': 'EP'
        }
        
        if region_part in region_map:
            return region_map[region_part], time_part
        else:
            raise ValueError(f"未知的区域代码: {region_part}，目前仅支持北半球")
    
    else:
        raise ValueError("输入格式错误，应为'区域 时间'或仅时间")

def generate_active_map(input_str, data_folder, icon_folder, name_csv_path):
    """
    生成活跃气旋地图的主函数
    返回：(output_text, image_path)
    
    参数:
        input_str: 输入字符串，格式 'WP 2025092018' 或 'WPAC 2025092018' 或 '2025092018'
        data_folder: 数据文件夹路径（包含年份子文件夹）
        icon_folder: 图标文件夹路径
        name_csv_path: 名称CSV文件路径
    """
    try:
        region_code, target_time_str = parse_input_string(input_str)
    except ValueError as e:
        return str(e), None
    
    try:
        target_time = datetime.strptime(target_time_str, '%Y%m%d%H')
    except ValueError:
        return "时间格式错误，请使用YYYYMMDDHH格式，例如: 2023052600", None
    
    # 检查路径是否存在
    if not os.path.exists(data_folder):
        return f"找不到数据文件夹: {data_folder}", None
    
    if not os.path.exists(icon_folder):
        return f"找不到图标文件夹: {icon_folder}", None
    
    if not os.path.exists(name_csv_path):
        return f"找不到名称CSV文件: {name_csv_path}", None
    
    # 获取区域配置
    region_config = REGION_CONFIG.get(region_code, REGION_CONFIG['WP'])
    TARGET_EXTENT = region_config['extent']
    lon_offset = region_config['lon_offset']
    FIXED_LINES = region_config['fixed_lines']
    
    # 获取年份并构建年份子文件夹路径
    year_str = target_time_str[:4]
    year_folder = os.path.join(data_folder, year_str)
    
    if not os.path.exists(year_folder):
        return f"找不到年份子文件夹: {year_folder}", None
    
    name_dict = {}
    try:
        df_names = pd.read_csv(name_csv_path, encoding='utf-8-sig')
        name_dict = {str(row['USA_ATCF_ID']).strip().upper(): str(row['NAME']).strip() 
                    for _, row in df_names.iterrows()}
    except Exception as e:
        print(f"加载名字CSV失败: {e}")

    # 在年份子文件夹中搜索.dat文件
    data_files = glob.glob(os.path.join(year_folder, '*.dat'))
    
    if not data_files:
        return f"在年份文件夹中没有找到任何数据文件: {year_folder}", None
    
    all_tc_data, active_storms = [], []
    
    # 解析TC数据
    def parse_tc_data(filepath, target_time):
        data = []
        atcf_id = os.path.basename(filepath).split('.')[0].upper()
        if atcf_id.startswith('B'): atcf_id = atcf_id[1:]
        
        with open(filepath, 'r') as f:
            for line in f:
                if not line.strip() or not line.strip()[:2].isalpha(): continue
                parts = [p.strip() for p in line.split(',')]
                if len(parts) < 9: continue
                
                timestamp, lat_str, lon_str, wind_speed = parts[2], parts[6], parts[7], parts[8]
                category = parts[10] if len(parts) > 10 and parts[10].strip() else ""
                
                try:
                    dt = datetime.strptime(timestamp, '%Y%m%d%H')
                    if dt > target_time: continue
                    lat_val = float(lat_str[:-1]) / 10.0
                    if lat_str[-1] == 'S': lat_val = -lat_val
                    lon_val = float(lon_str[:-1]) / 10.0
                    if lon_str[-1] == 'W': lon_val = -lon_val
                    wind = float(wind_speed)
                except: continue
                
                data.append({
                    'time': dt, 'latitude': lat_val, 'longitude': lon_val,
                    'wind_speed': wind, 'category': category, 'atcf_id': atcf_id
                })
        
        if not data: return None
        df = pd.DataFrame(data).sort_values('time').drop_duplicates('time', keep='last')
        if df['time'].max() < target_time - timedelta(hours=24): return None
        return df
    
    # 遍历数据文件
    def is_within_extent(lon, lat):
        """检查坐标是否在目标区域内"""
        lon_min, lon_max, lat_min, lat_max = TARGET_EXTENT
        return (lon_min <= lon <= lon_max and lat_min <= lat <= lat_max)

    for file_path in data_files:
        df_tc = parse_tc_data(file_path, target_time)
        if df_tc is not None:
            # 检查目标时间的数据点
            tc_at_target = df_tc[df_tc['time'] == target_time]
            if not tc_at_target.empty:
                atcf_id = tc_at_target.iloc[0]['atcf_id']
                wind_speed = tc_at_target.iloc[0]['wind_speed']
                lon_val = tc_at_target.iloc[0]['longitude']
                lat_val = tc_at_target.iloc[0]['latitude']
                
                # 只有在TARGET_EXTENT范围内的才计入活跃气旋
                if is_within_extent(lon_val, lat_val):
                    active_storms.append({
                        'atcf_id': atcf_id,
                        'name': name_dict.get(atcf_id, "UNNAMED"),
                        'wind_speed': wind_speed,
                        'lon': lon_val,
                        'lat': lat_val
                    })
            
            df_tc['tc_id'] = os.path.basename(file_path).split('.')[0]
            all_tc_data.append(df_tc)
    
    utc_time = datetime.strptime(target_time_str, '%Y%m%d%H')
    utc_time_str = utc_time.strftime('%Y-%m-%d %HZ')
    
    # 信息处理输出
    region_names = {'WP': 'WPAC', 'AL': 'NATL', 'NI': 'NIO', 'EP': 'EPAC'}
    region_name = region_names.get(region_code, '西北太平洋')
    
    output_lines = [
        f"{region_name} ACTIVE STORM",
        f"{utc_time_str}",
        "--"*15
    ]

    if active_storms:
        for storm in active_storms:
            output_lines.append(f"{storm['atcf_id']} ({storm['name']}) {storm['wind_speed']:.0f}KT")
    else:
        output_lines.append("此时刻没有活跃的热带气旋")
    
    output_text = "\n".join(output_lines)

    fig = plt.figure(figsize=(16, 9))
    ax = fig.add_axes([0, 0, 1, 1], projection=ccrs.PlateCarree())
    ax.set_extent(TARGET_EXTENT, crs=ccrs.PlateCarree())
    ax.add_feature(cfeature.OCEAN.with_scale('50m'), color='#002244')
    ax.add_feature(cfeature.LAND.with_scale('50m'), color='#307050')
    
    for name, points in FIXED_LINES.items():
        lons, lats = zip(*points)
        ax.plot(lons, lats, color='red' if name == 'PASGA' else 'yellow', 
                linewidth=1, linestyle='--' if name == '48h' else '-',
                transform=ccrs.PlateCarree(), zorder=3)
    
    # 如果有数据，绘制TC路径
    if all_tc_data:
        # 绘制TC路径
        def get_color_for_strength(wind_speed):
            return next((color for threshold, color in COLOR_THRESHOLDS if wind_speed >= threshold), 'gray')
        
        def adjust_longitudes_for_continuity(lons):
            adjusted = np.array(lons, dtype=float)
            adjusted = np.where(adjusted < 0, adjusted + 360, adjusted)
            for i in range(1, len(adjusted)):
                diff = adjusted[i] - adjusted[i-1]
                if diff > 180: adjusted[i:] -= 360
                elif diff < -180: adjusted[i:] += 360
            return adjusted
        
        def plot_tc_track(df_track, target_time):
            df_track = df_track[df_track['time'] <= target_time].sort_values('time')
            
            lons, lats = df_track['longitude'].values, df_track['latitude'].values
            lons_adjusted = adjust_longitudes_for_continuity(lons)
            
            for i in range(len(df_track)-1):
                point = df_track.iloc[i]
                color = get_color_for_strength(point['wind_speed'])
                style = '--' if point['category'] and point['category'] in ['SS','SD','EX'] else '-'
                ax.plot([lons_adjusted[i], lons_adjusted[i+1]], [lats[i], lats[i+1]], 
                        color=color, linestyle=style, linewidth=3.25, transform=ccrs.PlateCarree(),
                        solid_capstyle='round', solid_joinstyle='round', zorder=20)
            
            last_point = df_track.iloc[-1]
            if last_point['time'] == target_time:
                end_lon = lons_adjusted[-1] % 360
                if end_lon > 180: end_lon -= 360
                
                # 检查该点是否在地图范围内
                lon_min, lon_max, lat_min, lat_max = TARGET_EXTENT
                if (lon_min <= end_lon <= lon_max and lat_min <= lats[-1] <= lat_max):
                    # 只有在范围内才添加名字
                    if last_point['wind_speed'] > 24:
                        atcf_id = last_point['atcf_id']
                        storm_id = atcf_id[:4] if len(atcf_id) > 4 else atcf_id
                        name = name_dict.get(atcf_id, "")
                        if name:
                            label_text = name
                        else:
                            label_text = storm_id
                            
                        clat=lats[-1] + (TARGET_EXTENT[3] - TARGET_EXTENT[2])*1.75/55
                        
                        if (TARGET_EXTENT[1] - end_lon) < 5:
                            clon=end_lon - (TARGET_EXTENT[1] - TARGET_EXTENT[0])*2.5/82.5
                            ax.text(clon, clat, label_text, 
                               transform=ccrs.PlateCarree(), color='white', fontsize=21,
                               ha='right', va='top', weight='bold', zorder=25)
                        else:
                            clon=end_lon + (TARGET_EXTENT[1] - TARGET_EXTENT[0])*2.5/82.5
                            ax.text(clon, clat, label_text, 
                               transform=ccrs.PlateCarree(), color='white', fontsize=21,
                               ha='left', va='top', weight='bold', zorder=25)
                    
                    # 添加图标
                    def get_icon_filename(wind_speed, category):
                        if category == 'EX': return 'NH_EX.png'
                        if category == 'DB': return 'NH_DB.png'
                        if category == 'SS': return 'NH_SS.png'
                        if category == 'SD': return 'NH_SD.png'
                        if category == 'MD': return 'NH_MD.png'
                        if wind_speed >= 137: return 'NH_C5.png'
                        if wind_speed >= 113: return 'NH_C4.png'
                        if wind_speed >= 96: return 'NH_C3.png'
                        if wind_speed >= 83: return 'NH_C2.png'
                        if wind_speed >= 64: return 'NH_C1.png'
                        if wind_speed >= 34: return 'NH_TS.png'
                        if wind_speed >= 24: return 'NH_TD.png'
                        return 'NH_DB.png'
                    
                    icon_path = os.path.join(icon_folder, get_icon_filename(last_point['wind_speed'], last_point['category']))
                    if os.path.exists(icon_path):
                        try:
                            icon_img = Image.open(icon_path)
                            icon_img = icon_img.convert('RGBA') if icon_img.mode != 'RGBA' else icon_img
                            
                            map_width = TARGET_EXTENT[1] - TARGET_EXTENT[0]
                            icon_width_deg = map_width * 0.145
                            icon_height_deg = icon_width_deg / (icon_img.width / icon_img.height)
                            left, right = end_lon - icon_width_deg / 2, end_lon + icon_width_deg / 2
                            bottom, top = lats[-1] - icon_height_deg / 2, lats[-1] + icon_height_deg / 2
                            ax.imshow(icon_img, extent=[left, right, bottom, top], transform=ccrs.PlateCarree(), zorder=30)
                        except Exception as e:
                            print(f"图标加载失败: {icon_path}, 错误: {e}")
        
        df_all = pd.concat(all_tc_data, ignore_index=True)
        for tc_id, group in df_all.groupby('tc_id'):
            plot_tc_track(group, target_time)
    
    # 绘制坐标刻度
    lon_ticks, lat_ticks = np.arange(TARGET_EXTENT[0] + lon_offset, TARGET_EXTENT[1], 10), np.arange(TARGET_EXTENT[2]+2.5, TARGET_EXTENT[3]+2.5, 10)
    for lon in lon_ticks:
        if abs(lon) == 180: continue
        ax.text(lon, TARGET_EXTENT[2] + 1.5, f'{abs(lon):.0f}°W' if lon < 0 else f'{lon:.0f}°E', ha='center', va='top',
                fontsize=10, alpha=0.85, weight='bold', transform=ccrs.PlateCarree(), color='white')
    
    for lat in lat_ticks:
        ax.text(TARGET_EXTENT[0] + 0.75, lat + 0.75, 
                f'{abs(lat):.0f}°S' if lat < 0 else f'{lat:.0f}°N', ha='left', va='center',
                fontsize=10, alpha=0.85, weight='bold', transform=ccrs.PlateCarree(), color='white')
    
    ax.gridlines(crs=ccrs.PlateCarree(), xlocs=mticker.FixedLocator(lon_ticks),
                 ylocs=mticker.FixedLocator(lat_ticks), linewidth=0.75, color='#66CC99',
                 alpha=0.5, linestyle=(0, (5, 5)))
    
    # 绘制日期图标
    def draw_date_icon(target_time):
        from matplotlib.patches import Wedge, Arc
        from datetime import timedelta
        
        lon_min, lon_max, lat_min, lat_max = TARGET_EXTENT
        icon_lon = lon_min + (lon_max - lon_min) * 0.125
        icon_lat = lat_max - (lat_max - lat_min) * 0.175
        radius = min(lon_max - lon_min, lat_max - lat_min) * 0.075
        
        ax.text(icon_lon, icon_lat + radius * 1.25, target_time.strftime('%B'), 
                transform=ccrs.PlateCarree(), color='white', fontsize=28, 
                ha='center', va='bottom', weight='bold', zorder=21)
        
        ax.add_patch(Wedge((icon_lon, icon_lat), radius, 0, 360, width=radius*0.3,
                           transform=ccrs.PlateCarree(), color='white', alpha=0.25, 
                           linewidth=0, zorder=20))
        ax.add_patch(Wedge((icon_lon, icon_lat), radius, 90-(target_time.hour/24)*360, 90, 
                           width=radius*0.3, transform=ccrs.PlateCarree(), 
                           color='white', alpha=0.85, linewidth=0, zorder=21))
        
        def add_progress_arc(progress, radius_factor, zorder_offset=0):
            r = radius * radius_factor
            lw = radius * 0.5
            ax.add_patch(Arc((icon_lon, icon_lat), r*2, r*2, angle=0, theta1=0, theta2=360,
                             transform=ccrs.PlateCarree(), color='white', alpha=0.15, 
                             lw=lw, zorder=20+zorder_offset))
            ax.add_patch(Arc((icon_lon, icon_lat), r*2, r*2, angle=0, 
                             theta1=90-progress*360, theta2=90,
                             transform=ccrs.PlateCarree(), color='white', alpha=0.85, 
                             lw=lw, zorder=21+zorder_offset))
        
        next_month = target_time.replace(day=28) + timedelta(days=4)
        month_days = (next_month.replace(day=1) - target_time.replace(day=1)).days
        
        y = target_time.year
        days_in_year = 366 if (y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)) else 365
        
        add_progress_arc((target_time.day-1)/month_days, 0.6, 0)
        add_progress_arc(target_time.timetuple().tm_yday/days_in_year, 1.1, 1)
        
        ax.text(icon_lon, icon_lat, str(target_time.day), 
                transform=ccrs.PlateCarree(), color='white', fontsize=30, 
                ha='center', va='center', zorder=22)
    
    draw_date_icon(target_time)
    
    # 如果没有活跃气旋，在图片上添加提示文本
    if not active_storms:
        # 在地图中央添加提示
        center_lon = (TARGET_EXTENT[0] + TARGET_EXTENT[1]) / 2 + 2.5
        center_lat = (TARGET_EXTENT[2] + TARGET_EXTENT[3]) / 2 - 2.5
        ax.text(center_lon, center_lat, "NO ACTIVE TROPICAL CYCLONES", 
                transform=ccrs.PlateCarree(), color='white', fontsize=42,
                ha='center', va='center', weight='bold', alpha=0.7,
                zorder=10)
    
    temp_dir = tempfile.gettempdir()
    output_filename = f'tc_activity_{region_code}_{target_time_str}.png'
    output_path = os.path.join(temp_dir, output_filename)
    
    plt.savefig(output_path, dpi=250, pad_inches=0, bbox_inches='tight', transparent=True)
    plt.close(fig)  
    
    return output_text, output_path

def main():
    """独立运行的主函数，保留原有功能"""
    
    # 测试指令
    input_str = "AL 2020091706"

    # 测试路径（无需修改）
    default_data_folder = r'C:/Users/young/Desktop/BOT/Random_seaon/nhem_merged'
    default_icon_folder = r'C:/Users/young/Desktop/BOT/Random_seaon/TC_ICON'
    default_name_csv_path =  r'C:/Users/young/Desktop/BOT/Random_seaon/TC_Names.csv'

    output_text, image_path = generate_active_map(
        input_str,
        default_data_folder,
        default_icon_folder,
        default_name_csv_path
    )
    
    print(output_text)
    
    if image_path and os.path.exists(image_path):
        print(f"\n图片已保存为: {image_path}")
        
    else:
        print("图片生成失败")

if __name__ == "__main__":
    main()