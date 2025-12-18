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
    
    try:
        exif = image._getexif()
        if exif is None:
            return exif_data
        
        for tag_id, value in exif.items():
            tag_name = TAGS.get(tag_id, tag_id)
            
            # GPSInfo は特別処理
            if tag_name == "GPSInfo":
                gps_data = {}
                for gps_tag_id, gps_value in value.items():
                    gps_tag_name = GPSTAGS.get(gps_tag_id, gps_tag_id)
                    gps_data[gps_tag_name] = format_exif_value(gps_value)
                exif_data[tag_name] = gps_data
            else:
                exif_data[tag_name] = format_exif_value(value)
    except Exception:
        pass
    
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
