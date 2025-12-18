"""
画像ビューア＆EXIF情報表示アプリ
FastAPI + htmx + Tailwind CSS
"""

import base64
import io
from datetime import datetime
from typing import Any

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
    
    # デバッグ: 利用可能なメソッドを確認
    print("=" * 50)
    print(f"[DEBUG] Image format: {image.format}")
    print(f"[DEBUG] Image mode: {image.mode}")
    
    try:
        exif = image.getexif()
        print(f"[DEBUG] getexif() len: {len(exif) if exif else 0}")
    except Exception as e:
        print(f"[DEBUG] getexif() error: {e}")
        exif = None
    
    if exif is None or len(exif) == 0:
        print("[DEBUG] No EXIF data found")
        print("=" * 50)
        return exif_data
    
    # 基本的なEXIFタグを処理
    for tag_id, value in exif.items():
        tag_name = TAGS.get(tag_id, tag_id)
        
        # GPSInfo, ExifOffset などのIFDポインタはスキップ（後で処理）
        if tag_name in ("GPSInfo", "ExifOffset", "MakerNote"):
            print(f"[DEBUG] Skipping IFD pointer: {tag_name} = {value}")
            continue
        
        print(f"[DEBUG] Tag: {tag_id} -> {tag_name}, value type: {type(value)}")
        exif_data[tag_name] = format_exif_value(value)
    
    # ExifIFD (詳細なカメラ情報) を取得
    IFD_EXIF = 0x8769
    try:
        exif_ifd = exif.get_ifd(IFD_EXIF)
        if exif_ifd:
            print(f"[DEBUG] ExifIFD found: {len(exif_ifd)} tags")
            for tag_id, value in exif_ifd.items():
                tag_name = TAGS.get(tag_id, tag_id)
                if tag_name != "MakerNote":  # MakerNoteは巨大なのでスキップ
                    exif_data[tag_name] = format_exif_value(value)
                    print(f"[DEBUG]   ExifIFD: {tag_name} = {format_exif_value(value)[:50]}...")
    except Exception as e:
        print(f"[DEBUG] ExifIFD error: {e}")
    
    # GPSInfo IFD を取得
    IFD_GPS = 0x8825
    try:
        gps_ifd = exif.get_ifd(IFD_GPS)
        if gps_ifd:
            print(f"[DEBUG] GPS IFD found: {len(gps_ifd)} tags")
            gps_data = {}
            for gps_tag_id, gps_value in gps_ifd.items():
                gps_tag_name = GPSTAGS.get(gps_tag_id, gps_tag_id)
                gps_data[gps_tag_name] = format_exif_value(gps_value)
                print(f"[DEBUG]   GPS: {gps_tag_name} = {gps_value}")
            if gps_data:
                exif_data["GPSInfo"] = gps_data
    except Exception as e:
        print(f"[DEBUG] GPS IFD error: {e}")
    
    # XMPデータを確認
    if "xmp" in image.info:
        xmp_data = image.info["xmp"]
        print(f"[DEBUG] XMP data exists, len: {len(xmp_data)}")
        # XMPはXMLなので、位置情報関連のキーワードを検索
        if isinstance(xmp_data, bytes):
            xmp_str = xmp_data.decode("utf-8", errors="ignore")
        else:
            xmp_str = str(xmp_data)
        
        # 位置情報関連のキーワード
        keywords = ["GPSLatitude", "GPSLongitude", "Location", "gps", "latitude", "longitude", "exif:GPS"]
        for kw in keywords:
            if kw.lower() in xmp_str.lower():
                # キーワード周辺を抽出
                idx = xmp_str.lower().find(kw.lower())
                snippet = xmp_str[max(0, idx-20):idx+100]
                print(f"[DEBUG] XMP contains '{kw}': ...{snippet}...")
        
        # XMP全体を出力（長い場合は省略）
        if len(xmp_str) < 3000:
            print(f"[DEBUG] XMP full content:\n{xmp_str}")
        else:
            print(f"[DEBUG] XMP content (first 2000 chars):\n{xmp_str[:2000]}...")
    
    print(f"[DEBUG] Final exif_data keys: {list(exif_data.keys())}")
    print("=" * 50)
    
    return exif_data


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


def get_request_info(request: Request) -> dict[str, str]:
    """リクエスト情報を取得"""
    headers = dict(request.headers)
    
    return {
        "method": request.method,
        "url": str(request.url),
        "client_host": request.client.host if request.client else "Unknown",
        "client_port": str(request.client.port) if request.client else "Unknown",
        "user_agent": headers.get("user-agent", "Unknown"),
        "accept_language": headers.get("accept-language", "Unknown"),
        "accept_encoding": headers.get("accept-encoding", "Unknown"),
        "connection": headers.get("connection", "Unknown"),
        "host": headers.get("host", "Unknown"),
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }


@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    """メインページ"""
    request_info = get_request_info(request)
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
        }
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
