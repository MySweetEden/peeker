"""
画像ビューア＆EXIF情報表示アプリ
FastAPI + htmx + Tailwind CSS
"""

import base64
import io
import math
from datetime import datetime
from typing import Any

import httpx
from fastapi import FastAPI, File, Request, UploadFile
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from PIL import Image
from PIL.ExifTags import TAGS, GPSTAGS

# HEIC対応
try:
    import pillow_heif
    pillow_heif.register_heif_opener()
except ImportError:
    pass

app = FastAPI(title="Image EXIF Viewer")
templates = Jinja2Templates(directory="templates")


def get_exif_data(image: Image.Image) -> dict[str, Any]:
    """画像からEXIF情報を抽出"""
    exif_data: dict[str, Any] = {}
    
    try:
        exif = image.getexif()
    except Exception:
        exif = None
    
    if exif is None or len(exif) == 0:
        return exif_data
    
    # 基本的なEXIFタグを処理
    for tag_id, value in exif.items():
        tag_name = TAGS.get(tag_id, tag_id)
        
        # GPSInfo, ExifOffset などのIFDポインタはスキップ（後で処理）
        if tag_name in ("GPSInfo", "ExifOffset", "MakerNote"):
            continue
        
        exif_data[tag_name] = format_exif_value(value)
    
    # ExifIFD (詳細なカメラ情報) を取得
    IFD_EXIF = 0x8769
    try:
        exif_ifd = exif.get_ifd(IFD_EXIF)
        if exif_ifd:
            for tag_id, value in exif_ifd.items():
                tag_name = TAGS.get(tag_id, tag_id)
                if tag_name != "MakerNote":  # MakerNoteは巨大なのでスキップ
                    exif_data[tag_name] = format_exif_value(value)
    except Exception:
        pass
    
    # GPSInfo IFD を取得
    IFD_GPS = 0x8825
    try:
        gps_ifd = exif.get_ifd(IFD_GPS)
        if gps_ifd:
            gps_data = {}
            for gps_tag_id, gps_value in gps_ifd.items():
                gps_tag_name = GPSTAGS.get(gps_tag_id, gps_tag_id)
                gps_data[gps_tag_name] = format_exif_value(gps_value)
            if gps_data:
                exif_data["GPSInfo"] = gps_data
    except Exception:
        pass
    
    return exif_data


def extract_gps_coordinates(image: Image.Image) -> dict[str, float] | None:
    """画像からGPS座標を抽出（緯度・経度を数値で返す）"""
    try:
        exif = image.getexif()
        if exif is None:
            return None
        
        gps_ifd = exif.get_ifd(0x8825)
        if not gps_ifd:
            return None
        
        # GPS座標を取得
        lat = gps_ifd.get(2)  # GPSLatitude
        lat_ref = gps_ifd.get(1)  # GPSLatitudeRef (N/S)
        lon = gps_ifd.get(4)  # GPSLongitude
        lon_ref = gps_ifd.get(3)  # GPSLongitudeRef (E/W)
        
        if not all([lat, lat_ref, lon, lon_ref]):
            return None
        
        # 度分秒から10進数に変換
        def dms_to_decimal(dms: tuple) -> float:
            if len(dms) != 3:
                return float('nan')
            d, m, s = dms
            # IFDRationalの場合
            if hasattr(d, 'numerator'):
                d = float(d)
            if hasattr(m, 'numerator'):
                m = float(m)
            if hasattr(s, 'numerator'):
                s = float(s)
            return d + m / 60 + s / 3600
        
        latitude = dms_to_decimal(lat)
        longitude = dms_to_decimal(lon)
        
        # NaN チェック
        if math.isnan(latitude) or math.isnan(longitude):
            return None
        
        # 0,0 の場合も無効とみなす
        if latitude == 0 and longitude == 0:
            return None
        
        # 南緯・西経の場合はマイナス
        if lat_ref == 'S':
            latitude = -latitude
        if lon_ref == 'W':
            longitude = -longitude
        
        return {"latitude": latitude, "longitude": longitude}
    except Exception:
        return None


def format_exif_value(value: Any) -> str:
    """EXIF値を表示用に整形"""
    if isinstance(value, bytes):
        try:
            return value.decode("utf-8", errors="ignore")
        except Exception:
            return f"<bytes: {len(value)} bytes>"
    elif isinstance(value, tuple):
        # IFDRational などのタプル
        if len(value) == 2 and all(isinstance(v, (int, float)) for v in value):
            if value[1] != 0:
                return f"{value[0] / value[1]:.6g}"
        return str(value)
    else:
        return str(value)


async def get_geo_location(ip_address: str) -> dict[str, str] | None:
    """IPアドレスから位置情報を取得"""
    # プライベートIPアドレスの場合はスキップ
    if ip_address.startswith(('192.168.', '10.', '172.16.', '172.17.', '172.18.', 
                               '172.19.', '172.20.', '172.21.', '172.22.', '172.23.',
                               '172.24.', '172.25.', '172.26.', '172.27.', '172.28.',
                               '172.29.', '172.30.', '172.31.', '127.', 'localhost')):
        # プライベートIPの場合は、サーバーのグローバルIPを取得
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                response = await client.get("http://ip-api.com/json/?lang=ja&fields=status,country,regionName,city,lat,lon,query")
                if response.status_code == 200:
                    data = response.json()
                    if data.get("status") == "success":
                        return {
                            "ip": data.get("query", "Unknown"),
                            "country": data.get("country", "Unknown"),
                            "region": data.get("regionName", "Unknown"),
                            "city": data.get("city", "Unknown"),
                            "latitude": data.get("lat"),
                            "longitude": data.get("lon"),
                            "note": "サーバーのIPから推定"
                        }
        except Exception:
            pass
        return None
    
    # グローバルIPの場合
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.get(f"http://ip-api.com/json/{ip_address}?lang=ja&fields=status,country,regionName,city,lat,lon")
            if response.status_code == 200:
                data = response.json()
                if data.get("status") == "success":
                    return {
                        "ip": ip_address,
                        "country": data.get("country", "Unknown"),
                        "region": data.get("regionName", "Unknown"),
                        "city": data.get("city", "Unknown"),
                        "latitude": data.get("lat"),
                        "longitude": data.get("lon"),
                        "note": "クライアントIPから推定"
                    }
    except Exception:
        pass
    
    return None


async def get_request_info(request: Request) -> dict[str, Any]:
    """リクエスト情報を取得"""
    headers = dict(request.headers)
    client_ip = request.client.host if request.client else "Unknown"
    
    # 位置情報を取得
    geo_info = await get_geo_location(client_ip)
    
    info = {
        "method": request.method,
        "url": str(request.url),
        "client_host": client_ip,
        "client_port": str(request.client.port) if request.client else "Unknown",
        "user_agent": headers.get("user-agent", "Unknown"),
        "accept_language": headers.get("accept-language", "Unknown"),
        "host": headers.get("host", "Unknown"),
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }
    
    # 位置情報があれば追加
    if geo_info:
        info["geo_location"] = f"{geo_info['country']} / {geo_info['region']} / {geo_info['city']}"
        info["geo_note"] = geo_info.get("note", "")
    
    return info


@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    """メインページ"""
    request_info = await get_request_info(request)
    return templates.TemplateResponse(
        "index.html",
        {"request": request, "request_info": request_info}
    )


@app.post("/upload", response_class=HTMLResponse)
async def upload_image(request: Request, file: UploadFile = File(...)):
    """画像アップロード処理"""
    
    # ファイル読み込み
    contents = await file.read()
    
    # 画像を開く
    try:
        image = Image.open(io.BytesIO(contents))
    except Exception as e:
        return templates.TemplateResponse(
            "partials/error.html",
            {"request": request, "error": f"画像を開けませんでした: {str(e)}"}
        )
    
    # EXIF情報取得
    exif_data = get_exif_data(image)
    
    # GPS座標を抽出
    gps_coords = extract_gps_coordinates(image)
    
    # 基本情報
    image_info = {
        "filename": file.filename,
        "content_type": file.content_type,
        "size": f"{len(contents) / 1024:.1f} KB",
        "dimensions": f"{image.width} x {image.height}",
        "format": image.format or "Unknown",
        "mode": image.mode,
    }
    
    # 画像をBase64エンコード（プレビュー用）
    # RGB/RGBAに変換してJPEG出力
    if image.mode in ("RGBA", "P"):
        image = image.convert("RGB")
    
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=85)
    image_base64 = base64.b64encode(buffer.getvalue()).decode("utf-8")
    
    return templates.TemplateResponse(
        "partials/result.html",
        {
            "request": request,
            "image_info": image_info,
            "exif_data": exif_data,
            "image_base64": image_base64,
            "gps_coords": gps_coords,
        }
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
