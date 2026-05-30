# Himawari_Target_module.py
import cmap
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import LinearSegmentedColormap
import cartopy.crs as ccrs
from datetime import datetime, timedelta
import matplotlib
matplotlib.use('Agg')  
import requests
import ftplib
import os
import traceback

def generate_himawari_target(input_str):
    """
    生成Himawari卫星云图
    :param input_str: 指令字符串，如 "H8T IR BD 202109080300"
    :return: 生成的图片路径
    """
    try:
        # 去除开头的星号（如果有）
        if input_str.startswith('*'):
            input_str = input_str[1:]
        
        # 解析输入字符串
        parts = input_str.strip().split()
        if len(parts) == 4:
            # 格式: 卫星 通道 色阶 时间
            sat_code, method, color, time_str = parts
        elif len(parts) == 3:
            # 格式: 卫星 通道 时间 (色阶使用默认值)
            sat_code, method, time_str = parts
            color = 'bd'  # 默认色阶
        else:
            return None, "输入格式错误，应为 '*H8T IR BD 202109080300' 或 '*H8T IR 202109080300'"
        
        # 解析卫星标识
        sat_code = sat_code.upper()
        if sat_code == 'H8T':
            S = '8'
        elif sat_code == 'H9T':
            S = '9'
        else:
            return None, f"未知的卫星标识: {sat_code}"
        
        if len(time_str) != 12:
            return None, f"时间格式错误，应为12位数字 (YYYYMMDDHHMM)，实际: {time_str}"
        
        y = time_str[0:4]    # 年
        m = time_str[4:6]    # 月
        d = time_str[6:8]    # 日
        h = time_str[8:10]   # 时
        M = time_str[10:12]  # 分
        
        N = '1'  # 默认数据不修改
        
        # 获取当前脚本所在目录
        script_dir = os.path.dirname(os.path.abspath(__file__))
        add_file = os.path.join(script_dir, 'hsd_data')
        out_file = os.path.join(script_dir, 'hsd_data')
        
        print(f"HIMT功能: 卫星Himawari-{S}, 通道{method}, 色阶{color}, 时间{y}{m}{d}{h}{M}")
        
        # 设置字体
        plt.rcParams['font.sans-serif'] = 'Arial'
        
        # 下载文件函数
        def download_file(S, y, m, d, h, M, N, BAND):
            BANDR = int(BAND)
            if BANDR >= 5:
                resolution = '20'
            else:
                resolution = '05'
            
            os.makedirs(add_file, exist_ok=True)
            filename = f'HS_H0{S}_{y}{m}{d}_{h}{M}_B{BAND}_R30{N}_R{resolution}_S0101.DAT.bz2'
            file_path = os.path.join(add_file, filename)
            
            if os.path.exists(file_path):
                print(f"文件已存在: {file_path}")
                return file_path
            
            sources = [
                f'https://noaa-himawari{S}.s3.amazonaws.com/AHI-L1b-Target/{y}/{m}/{d}/{h}{M}/{filename}',
                f'ftp://hmwr829hs.cr.chiba-u.ac.jp/pub/HIMAWARI-{S}/HISD/Hsr3/{y}{m}/{d}/{y}{m}{d}{h}00/{M}/B{BAND}/{filename}'
            ]
            
            for i, url in enumerate(sources):
                try:
                    print(f"尝试从源 {i+1} 下载: {filename}")
                    
                    if url.startswith('https'):
                        response = requests.get(url, stream=True, timeout=30)
                        response.raise_for_status()
                        
                        total_size = int(response.headers.get('content-length', 0))
                        
                        with open(file_path, 'wb') as f:
                            downloaded = 0
                            
                            if total_size:
                                for chunk in response.iter_content(chunk_size=8192):
                                    if chunk:
                                        f.write(chunk)
                                        downloaded += len(chunk)
                                        progress = (downloaded / total_size) * 100
                                        print(f"\r进度: {progress:.1f}%", end='')
                            else:
                                for chunk in response.iter_content(chunk_size=8192):
                                    if chunk:
                                        f.write(chunk)
                                        downloaded += len(chunk)
                                        print(f"\r已下载: {downloaded} bytes", end='')
                        
                        print()
                        print(f"HTTPS 下载成功: {filename}")
                        return file_path
                        
                    elif url.startswith('ftp'):
                        from urllib.parse import urlparse
                        
                        parsed_url = urlparse(url)
                        host = parsed_url.hostname
                        port = parsed_url.port or 21
                        path = parsed_url.path
                        
                        print(f"连接到 FTP 服务器: {host}:{port}")
                        
                        ftp = ftplib.FTP()
                        ftp.connect(host, port, timeout=30)
                        ftp.login()
                        
                        dir_path = os.path.dirname(path)
                        if dir_path:
                            ftp.cwd(dir_path)
                        
                        try:
                            file_size = ftp.size(os.path.basename(path))
                            if file_size:
                                print(f"文件大小: {file_size} bytes")
                        except:
                            file_size = None
                        
                        print('下载中...')
                        with open(file_path, 'wb') as f:
                            def callback(data):
                                f.write(data)
                                nonlocal downloaded
                                downloaded += len(data)
                                if file_size:
                                    progress = (downloaded / file_size) * 100
                                    print(f"\r进度: {progress:.1f}%", end='')
                                else:
                                    print(f"\r已下载: {downloaded} bytes", end='')
                            
                            downloaded = 0
                            ftp.retrbinary(f'RETR {os.path.basename(path)}', callback, blocksize=8192)
                        
                        ftp.quit()
                        print()
                        print(f"FTP 下载成功: {filename}")
                        return file_path
                        
                except Exception as e:
                    print()
                    print(f"源 {i+1} 下载失败: {e}")
                    if os.path.exists(file_path):
                        os.remove(file_path)
            
            raise Exception("数据下载错误")
        
        # 确定波段
        if method.upper() == 'IR':
            BAND = '14'
        elif method.upper() == 'VIS':
            BAND = '03'
        else:
            return None, f"未知的通道: {method}"
        
        # 下载文件
        inputfile = download_file(S, y, m, d, h, M, N, BAND)
        form1 = str(inputfile[-40:-32])
        form2 = str(inputfile[-31:-27])
        sat = str(inputfile[-42:-41])
        
        htime = datetime.strptime(form1+form2, '%Y%m%d%H%M')
        
        n_value = int(N)  
        time_adjustment = timedelta(minutes=(n_value-1)*2.5)
        adjusted_time = htime + time_adjustment
        utc_time = str(adjusted_time)
        
        # 色阶数据
        color_data = getattr(__import__('cmap'), color.lower())
        
        # 数据格式定义
        _BLOCK_01 = np.dtype([('HeaderBlockNumber', 'u1'),
                             ('BlockLength', 'u2'),
                             ('TotalNumberOfHeaderBlocks', 'u2'),
                             ('ByteOrder', 'u1'),
                             ('SatelliteName', 'a16'),
                             ('ProcessingCenterName', 'a16'),
                             ('ObservationArea', 'a4'),
                             ('OtherObservationInformation', 'a2'),
                             ('ObservationTimeline', 'u2'),
                             ('ObservationStartTime', 'f8'),
                             ('ObservationEndTime', 'f8'),
                             ('FileCreationTime', 'f8'),
                             ('TotalHeaderLength', 'u4'),
                             ('TotalDataLength', 'u4'),
                             ('QualityFlag1', 'u1'),
                             ('QualityFlag2', 'u1'),
                             ('QualityFlag3', 'u1'),
                             ('QualityFlag4', 'u1'),
                             ('FileFormatVersion', 'a32'),
                             ('FileName', 'a128'),
                             ('Spare', 'a40')])
        
        _BLOCK_02 = np.dtype([('HeaderBlockNumber', 'u1'),
                             ('BlockLength', 'u2'),
                             ('NumberOfBitsPerPixel', 'u2'),
                             ('NumberOfColumns', 'u2'),
                             ('NumberOfLines', 'u2'),
                             ('CompressionFlag', 'u1'),
                             ('Spare', 'a40')])
        
        _BLOCK_03 = np.dtype([('HeaderBlockNumber', 'u1'),
                             ('BlockLength', 'u2'),
                             ('SubLon', 'f8'),
                             ('CFAC', 'u4'),
                             ('LFAC', 'u4'),
                             ('COFF', 'f4'),
                             ('LOFF', 'f4'),
                             ('Distance', 'f8'),
                             ('EarthEquatorialRadius', 'f8'),
                             ('EarthPolarRadius', 'f8'),
                             ('EarthConst1', 'f8'),
                             ('EarthConst2', 'f8'),
                             ('EarthConst3', 'f8'),
                             ('EarthConstStd', 'f8'),
                             ('ResamplingTypes', 'u2'),
                             ('ResamplingSize', 'u2'),
                             ('Spare', 'a40')])
        
        _BLOCK_05 = np.dtype([('HeaderBlockNumber', 'u1'),
                             ('BlockLength', 'u2'),
                             ('BandNumber', 'u2'),
                             ('CentralWaveLength', 'f8'),
                             ('ValidNumberOfBitsPerPixel', 'u2'),
                             ('CountValueOfErrorPixels', 'u2'),
                             ('CountValueOfPixelsOutsideScanArea', 'u2'),
                             ('Gain', 'f8'),
                             ('Constant', 'f8')])
        
        _InfraredBand = np.dtype([('c0', 'f8'),
                                 ('c1', 'f8'),
                                 ('c2', 'f8'),
                                 ('C0', 'f8'),
                                 ('C1', 'f8'),
                                 ('C2', 'f8'),
                                 ('c', 'f8'),
                                 ('h', 'f8'),
                                 ('k', 'f8'),
                                 ('Spare', 'a40')])
        
        _VisibleBand = np.dtype([('c*', 'f8'),
                                ('Spare', 'a104')])
        
        _BLOCK_07 = np.dtype([('HeaderBlockNumber', 'u1'),
                             ('BlockLength', 'u2'),
                             ('TotalNumberOfSegments', 'u1'),
                             ('SegmentSequenceNumber', 'u1'),
                             ('FirstLineNumber', 'u2'),
                             ('Spare', 'a40')])
        
        _Header = np.dtype([('HeaderBlockNumber', 'u1'),
                        ('BlockLength', 'u2')])
        
        def _LeapBlock(f, n):
            for i in range(n):
                tmparr = np.fromstring(f.read(3), dtype=_Header)
                f.seek(tmparr['BlockLength'].item()-3, 1)
            del tmparr
        
        def HSDReader(fname, corner=None):
            import bz2
            HSD = {}
            if not os.path.isfile(fname):
                raise IOError('Require ' + fname)
            if fname.endswith('.bz2'):
                f = bz2.open(fname, mode='rb')
            else:
                f = open(fname, 'rb')
            HSD['BLOCK_01'] = np.frombuffer(f.read(282), dtype=_BLOCK_01)
            HSD['BLOCK_02'] = np.frombuffer(f.read(50), dtype=_BLOCK_02)
            HSD['BLOCK_03'] = np.frombuffer(f.read(127), dtype=_BLOCK_03)
            _LeapBlock(f, 1)
            HSD['BLOCK_05'] = np.frombuffer(f.read(35), dtype=_BLOCK_05)
            if HSD['BLOCK_05']['BandNumber'] <= 6:
                HSD['VisibleBand'] = np.frombuffer(f.read(112), dtype=_VisibleBand)
            else:
                HSD['InfraredBand'] = np.frombuffer(f.read(112), dtype=_InfraredBand)
            _LeapBlock(f, 1)
            HSD['BLOCK_07'] = np.frombuffer(f.read(47), dtype=_BLOCK_07)
            _LeapBlock(f, 4)
            
            lines = int(HSD['BLOCK_02']['NumberOfLines'])
            columns = int(HSD['BLOCK_02']['NumberOfColumns'])
            
            data = f.read()
            f.close()
            
            raw_data = np.frombuffer(data, dtype='uint16')
            raw = np.ma.masked_greater(raw_data.reshape((lines, columns)), 65530)
            
            if corner:
                column_west = int(raw.shape[1] * corner[0])
                column_east = int(raw.shape[1] * corner[1])
            else:
                column_west = 0
                column_east = raw.shape[1] - 1
            HSD['ColumnBoundary'] = (column_west, column_east)
            
            return HSD, raw
        
        def IRCalibration(HSD, raw):
            lam = HSD['BLOCK_05']['CentralWaveLength'] * 1e-6
            gain = HSD['BLOCK_05']['Gain']
            const = HSD['BLOCK_05']['Constant']
            c = HSD['InfraredBand']['c']
            k = HSD['InfraredBand']['k']
            h = HSD['InfraredBand']['h']
            c0 = HSD['InfraredBand']['c0']
            c1 = HSD['InfraredBand']['c1']
            c2 = HSD['InfraredBand']['c2']
            const1 = h * c / (k * lam)
            const2 = 2 * h * np.power(c, 2) * np.power(lam, -5)
            I = (gain * raw + const) * 1e6
            EBT = const1 / np.log1p(const2 / I)
            return c0 + c1 * EBT + c2 * np.power(EBT, 2)
        
        def VISCalibration(HSD, raw):
            gain = HSD['BLOCK_05']['Gain']
            const = HSD['BLOCK_05']['Constant']
            c = HSD['VisibleBand']['c*']
            return c * gain * raw + c * const
        
        def GetLonLat(HSD):
            DEGTORAD = np.pi / 180.
            RADTODEG = 180. / np.pi
            SCLUNIT = np.power(2., -16)
            DIS = HSD['BLOCK_03']['Distance']
            CON = HSD['BLOCK_03']['EarthConst3']
            
            lines = np.arange(HSD['BLOCK_07']['FirstLineNumber'], HSD['BLOCK_07']['FirstLineNumber'] + HSD['BLOCK_02']['NumberOfLines'])
            columns = np.arange(*HSD['ColumnBoundary'])
            xx, yy = np.meshgrid(columns, lines)
            del lines, columns
            x = DEGTORAD * (xx - HSD['BLOCK_03']['COFF']) / (SCLUNIT * HSD['BLOCK_03']['CFAC'])
            y = DEGTORAD * (yy - HSD['BLOCK_03']['LOFF']) / (SCLUNIT * HSD['BLOCK_03']['LFAC'])
            del xx, yy
            Sd = np.sqrt(np.square(DIS * np.cos(x) * np.cos(y)) - (np.square(np.cos(y)) + CON * np.square(np.sin(y))) * HSD['BLOCK_03']['EarthConstStd'])
            Sn = (DIS * np.cos(x) * np.cos(y) - Sd) / (np.square(np.cos(y)) + CON * np.square(np.sin(y)))
            S1 = DIS - Sn * np.cos(x) * np.cos(y)
            S2 = Sn * np.sin(x) * np.cos(y)
            S3 = -Sn * np.sin(y)
            Sxy = np.sqrt(np.square(S1) + np.square(S2))
            del x, y, Sd, Sn
            lons = RADTODEG * np.arctan2(S2, S1) + HSD['BLOCK_03']['SubLon']
            lats = np.ma.masked_outside(RADTODEG * np.arctan(CON * S3 / Sxy), -90., 90.)
            return np.ma.masked_invalid(lons), np.ma.masked_invalid(lats)
        
        # 读取数据
        HSD, RAW = HSDReader(inputfile)
        lon, lat = GetLonLat(HSD)
        lon = np.array(lon)
        lat = np.array(lat)
        
        # 创建图形
        fig = plt.figure(figsize=(10, 10))
        ax = fig.add_subplot(111, projection=ccrs.PlateCarree(central_longitude=180))
        ax.coastlines(resolution='10m', lw=0.75, color='y')
        
        # 根据通道处理数据
        if method.upper() == 'IR':
            BT = IRCalibration(HSD, RAW)
            BT = np.array(BT[:, 1:]) - 273.15
            lon = lon - 180
            result = plt.pcolormesh(lon, lat, BT, vmin=-100, vmax=50, cmap=LinearSegmentedColormap('color', color_data))
            text_content = f'{form1[0:4]}-{form1[4:6]}-{form1[6:8]} {form2[0:2]}:{form2[2:4]}Z HIMAWARI-{sat} TARGET BAND{BAND}-{color.upper()}'
        elif method.upper() == 'VIS':
            BT = VISCalibration(HSD, RAW)
            BT = np.array(BT[:, 1:])
            lon = lon - 180
            result = plt.pcolormesh(lon, lat, BT, cmap='gist_yarg_r')
            text_content = f'{form1[0:4]}-{form1[4:6]}-{form1[6:8]} {form2[0:2]}:{form2[2:4]}Z HIMAWARI-{sat} TARGET BAND{BAND}-VIS'
        else:
            return None, f"未知的通道: {method}"
        
        # 添加文本
        plt.text(0.5, 0.00, text_content, 
                 transform=ax.transAxes, 
                 fontsize=12, 
                 color='black',
                 ha='center', 
                 va='bottom',
                 bbox=dict(boxstyle='square,pad=0.4', color='white', alpha=0.75))
        
        plt.tight_layout()
        plt.axis("off")
        
        # 保存图片
        output_filename = f'{method}_{color.upper()}_{form1+form2}.png'
        output_path = os.path.join(out_file, output_filename)
        plt.savefig(output_path, bbox_inches='tight', transparent=True, pad_inches=0, dpi=200)
        plt.close(fig)
        
        # 清理数据文件
        try:
            if os.path.exists(inputfile):
                print(f"正在删除数据文件: {inputfile}")
                os.remove(inputfile)
                print("数据文件已删除")
        except Exception as e:
            print(f"删除文件时出错: {e}")
        
        return output_path, None
        
    except Exception as e:
        error_msg = f"生成Himawari云图时出错: {str(e)}"
        print(error_msg)
        traceback.print_exc()
        return None, error_msg

# 测试代码
if __name__ == "__main__":
    # 测试指令
    test_input = "H9T IR ep3 202605291300"
    result, error = generate_himawari_target(test_input)
    if result:
        print(f"图片生成成功: {result}")
    else:
        print(f"生成失败: {error}")
