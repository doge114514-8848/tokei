import netCDF4 as nc
import cmap
import sys
import matplotlib
matplotlib.use('Agg')  
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import LinearSegmentedColormap
import cartopy.crs as ccrs
from datetime import datetime
import requests
import re
import os

def generate_goes_mesoscale(user_input):
    """
    生成GOES Mesoscale云图
    :param user_input: 用户输入字符串，格式: *G19M1 IR BD 202510281414 或 *G19M1 VIS 202510281414
    :return: 生成的PNG图片路径
    """
    # 解析输入字符串
    if user_input.startswith('*'):
        parts = user_input.split()
        
        # 解析卫星和mesoscale
        sat_meso = parts[0][1:]  # 去掉开头的*
        sat = int(sat_meso[1:3])  # 提取卫星编号
        meso = int(sat_meso[4:])  # 提取mesoscale编号
        
        # 解析方法
        method = parts[1].upper()
        
        # 解析时间和可能的色阶
        if method == 'IR':
            # 检查是否有色阶参数
            if len(parts) == 4:  # 有色阶
                color = parts[2].upper()
                time_str = parts[3]
            else:  # 没有色阶，使用默认
                color = 'BD'  # 默认色阶
                time_str = parts[2]
        else:  # VIS方法
            color = 'VIS'  # VIS不需要色阶，但给一个默认值
            time_str = parts[2]
        
        # 解析时间
        year = int(time_str[0:4])
        month = int(time_str[4:6])
        day = int(time_str[6:8])
        hour = int(time_str[8:10])
        mins = int(time_str[10:12])
        
        print(f"GOESM解析结果: 卫星GOES-{sat}, Mesoscale-{meso}, 方法{method}, 色阶{color}, 时间{year}-{month:02d}-{day:02d} {hour:02d}:{mins:02d}")
    else:
        print("GOESM输入格式错误，请以*开头")
        return None

    script_dir = os.path.dirname(os.path.abspath(__file__))
    download_dir = os.path.join(script_dir, 'goes_data')
    out_file = os.path.join(script_dir, 'goes_data')
    
    try:
        color_data = getattr(__import__('cmap'), color.lower())
    except AttributeError:
        print(f"警告：未找到色阶 '{color}'，使用默认色阶 'bd'")
        color_data = getattr(__import__('cmap'), 'bd')

    plt.rcParams['font.sans-serif'] = 'Arial'

    def download_goes_data(band, sat, meso, year, month, day, hour, mins, download_dir):
        """
        下载NOAA GOES卫星数据
        """
        import os
        # 计算年积日
        date_obj = datetime(year, month, day)
        ndays = date_obj.timetuple().tm_yday
        print(f"GOESM日期: {year}-{month:02d}-{day:02d} (年积日: {ndays})")
        
        # 生成文件前缀用于快速过滤
        file_prefix = f"OR_ABI-L1b-RadM{meso}-M6C{band}_G{sat}_s{year}{ndays:03d}{hour:02d}{mins:02d}"
        
        # 编译正则表达式
        pattern = re.compile(f'{file_prefix}.*\\.nc$')
        
        os.makedirs(download_dir, exist_ok=True)
        base_url = f'https://noaa-goes{sat}.s3.amazonaws.com/'
        
        try:
            # 分页获取文件列表
            continuation_token = None
            target_file = None
            
            while target_file is None:
                params = {
                    'list-type': '2',
                    'prefix': f'ABI-L1b-RadM/{year}/{ndays:03d}/{hour:02d}/'
                }
                if continuation_token:
                    params['continuation-token'] = continuation_token
                
                response = requests.get(base_url, params=params, timeout=30)
                response.raise_for_status()
                
                # 快速匹配文件
                for match in re.finditer(r'<Key>(.*?)</Key>', response.text):
                    filename = match.group(1).split('/')[-1]
                    if filename.startswith(file_prefix) and pattern.match(filename):
                        target_file = match.group(1)
                        break
                
                # 检查是否有下一页
                next_match = re.search(r'<NextContinuationToken>(.*?)</NextContinuationToken>', response.text)
                if next_match and target_file is None:
                    continuation_token = next_match.group(1)
                else:
                    break
            
            if not target_file:
                print("GOESM未找到匹配的文件")
                return None
            
            filename = target_file.split('/')[-1]
            local_path = os.path.join(download_dir, filename)
            
            if os.path.exists(local_path):
                print(f"GOESM文件已存在: {filename}")
                return local_path
            
            # 下载文件
            print(f"GOESM下载: {filename}")
            download_url = f'{base_url}{target_file}'
            
            with requests.get(download_url, stream=True, timeout=60) as response:
                response.raise_for_status()
                
                total_size = int(response.headers.get('content-length', 0))
                downloaded = 0
                
                with open(local_path, 'wb') as f:
                    for chunk in response.iter_content(chunk_size=8192):
                        if chunk:
                            f.write(chunk)
                            downloaded += len(chunk)
                            if total_size > 0:
                                print(f"\rGOESM进度: {downloaded/total_size:.1%}", end='')
            
            print(f"\nGOESM保存到: {local_path}")
            return local_path
            
        except:
            print("GOESM数据下载错误")
            return None
        
    def calculate_degrees(file_id):
        
        # Read in GOES ABI fixed grid projection variables and constants
        x_coordinate_1d = file_id.variables['x'][:]  # E/W scanning angle in radians
        y_coordinate_1d = file_id.variables['y'][:]  # N/S elevation angle in radians
        projection_info = file_id.variables['goes_imager_projection']
        lon_origin = projection_info.longitude_of_projection_origin
        H = projection_info.perspective_point_height+projection_info.semi_major_axis
        r_eq = projection_info.semi_major_axis
        r_pol = projection_info.semi_minor_axis
        
        # Create 2D coordinate matrices from 1D coordinate vectors
        x_coordinate_2d, y_coordinate_2d = np.meshgrid(x_coordinate_1d, y_coordinate_1d)
        
        # Equations to calculate latitude and longitude
        lambda_0 = (lon_origin*np.pi)/180.0  
        a_var = np.power(np.sin(x_coordinate_2d),2.0) + (np.power(np.cos(x_coordinate_2d),2.0)*(np.power(np.cos(y_coordinate_2d),2.0)+(((r_eq*r_eq)/(r_pol*r_pol))*np.power(np.sin(y_coordinate_2d),2.0))))
        b_var = -2.0*H*np.cos(x_coordinate_2d)*np.cos(y_coordinate_2d)
        c_var = (H**2.0)-(r_eq**2.0)
        r_s = (-1.0*b_var - np.sqrt((b_var**2)-(4.0*a_var*c_var)))/(2.0*a_var)
        s_x = r_s*np.cos(x_coordinate_2d)*np.cos(y_coordinate_2d)
        s_y = - r_s*np.sin(x_coordinate_2d)
        s_z = r_s*np.cos(x_coordinate_2d)*np.sin(y_coordinate_2d)
        
        # Ignore numpy errors for sqrt of negative number; occurs for GOES-16 ABI CONUS sector data
        np.seterr(all='ignore')
        
        abi_lat = (180.0/np.pi)*(np.arctan(((r_eq*r_eq)/(r_pol*r_pol))*((s_z/np.sqrt(((H-s_x)*(H-s_x))+(s_y*s_y))))))
        abi_lon = (lambda_0 - np.arctan(s_y/(H-s_x)))*(180.0/np.pi)
        
        return np.array(abi_lon),np.array(abi_lat)

    if method.upper() == 'IR':
        band='14'
    if method.upper() == 'VIS':
        band='02'

    file_path = download_goes_data(band, sat, meso, year, month, day, hour, mins, download_dir)
    
    if file_path is None:
        return None
    
    data = nc.Dataset(file_path)
    
    count = (np.array(data['Rad'])[:])
    
    # 根据方法处理数据
    if method == 'IR':
        fk1 = np.array(data['planck_fk1'][:])
        fk2 = np.array(data['planck_fk2'][:])
        bc1 = np.array(data['planck_bc1'][:])
        bc2 = np.array(data['planck_bc2'][:])
        offset = np.array(data['Rad'].add_offset)
        factor = np.array(data['Rad'].scale_factor)
        IR = (fk2/np.log((fk1/count)+1)-bc1)/bc2-273.15
        lon, lat = calculate_degrees(data)
        
        fig = plt.figure(figsize=(10,10))
        ax = fig.add_subplot(111, projection=ccrs.PlateCarree())   
        ax.coastlines(resolution='10m', lw=0.75, color='y')
        plt.pcolormesh(lon, lat, IR, vmin=-100, vmax=50, cmap=LinearSegmentedColormap('color', color_data))
        text_content = f'{year}-{month:02d}-{day:02d} {hour:02d}:{mins:02d}Z GOES-{sat} MESO{meso} BAND{band}-{color.upper()}'
    
    if method == 'VIS':
        VIS = (np.array(data['Rad'])[:])*0.01
        lon, lat = calculate_degrees(data)
        
        fig = plt.figure(figsize=(10,10))
        ax = fig.add_subplot(111, projection=ccrs.PlateCarree())   
        ax.coastlines(resolution='10m', lw=0.75, color='y')
        plt.pcolormesh(lon, lat, VIS, cmap='gist_yarg_r')
        text_content = f'{year}-{month:02d}-{day:02d} {hour:02d}:{mins:02d}Z GOES-{sat} MESO{meso} BAND{band}-VIS'
    
    plt.text(0.5, 0.00, text_content, 
             transform=ax.transAxes, 
             fontsize=12, 
             color='black',
             ha='center', 
             va='bottom',
             bbox=dict(boxstyle='square,pad=0.4', color='white', alpha=0.75))

    plt.tight_layout()
    plt.axis("off")
    
    # 生成输出文件名
    output_filename = f"{method}_{color.upper()}_{year}{month:02d}{day:02d}{hour:02d}{mins:02d}.png"
    output_path = os.path.join(out_file, output_filename)
    plt.savefig(output_path, bbox_inches='tight', transparent=True, pad_inches=0, dpi=200)
    plt.close(fig)
    
    data.close()
    
    # 清理下载的数据文件
    try:
        if os.path.exists(file_path):
            print(f"GOESM正在删除数据文件: {file_path}")
            os.remove(file_path)
            print("GOESM数据文件已删除")
    except Exception as e:
        print(f"GOESM删除文件时出错: {e}")
    
    print(f"GOESM云图已生成: {output_path}")
    return output_path

# 保留命令行调用方式（用于测试）
if __name__ == "__main__":
    user_input = input("请输入数据请求(格式: *G19M1 IR BD 202510281414 或 *G19M1 VIS 202510281414): ").strip()
    result = generate_goes_mesoscale(user_input)
    if result:
        print(f"生成成功，图片路径: {result}")
    else:
        print("生成失败")