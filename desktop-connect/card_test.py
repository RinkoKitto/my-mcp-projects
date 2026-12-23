"""Use only a locally generated synthetic image. No window or screenshot API."""
import base64, io, secrets
from PIL import Image, ImageDraw, ImageFont

def card():
    digits=str(secrets.randbelow(900000)+100000)
    im=Image.new("RGB",(620,200),"white")
    draw=ImageDraw.Draw(im)
    draw.text((310,100),digits,font=ImageFont.truetype("arial.ttf",98),anchor="mm",fill="#133646")
    buf=io.BytesIO()
    im.save(buf,format="PNG")
    return digits,base64.b64encode(buf.getvalue()).decode("ascii")

def probe(config):
    from vision import describe, VisionError
    digits,data=card()
    try:
        report=describe(config,data,"image/png",test_card=True)
        return "测试成功，模型读对了数字卡。" if digits in report.replace(" ","") else "收到了文本，未正确读出测试数字。"
    except VisionError as exc:
        return str(exc)

