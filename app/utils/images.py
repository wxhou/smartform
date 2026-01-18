import base64
import string
import random
from io import BytesIO
from qrcode import QRCode
from qrcode.constants import ERROR_CORRECT_H
from PIL import Image, ImageDraw


def make_qr_code(text: str, size: int=100):
    qr = QRCode(
        version=5,
        box_size=10,
        error_correction=ERROR_CORRECT_H,
        border=3
    )
    qr.add_data(text)
    img = qr.make_image()
    binary_data = BytesIO()
    img.save(binary_data, format="PNG")
    binary_data = binary_data.getvalue()
    binary_str = b"data:image/png;base64," + base64.b64encode(binary_data)
    return binary_str.decode(encoding='utf-8')


def get_captcha_str(length=4):
    characters = string.digits
    captcha = ''.join(random.choices(characters, k=length))
    return captcha


def get_captcha_image(char_str, fmt='png'):
    """生成验证码图片"""
    width, height = 120, 40
    img = Image.new('RGB', (width, height), color='white')
    draw = ImageDraw.Draw(img)

    for i, char in enumerate(char_str):
        x = 20 + i * 25
        y = 10
        draw.text((x, y), char, fill='black')

    for _ in range(50):
        x = random.randint(0, width)
        y = random.randint(0, height)
        draw.point((x, y), fill='gray')

    binary_data = BytesIO()
    img.save(binary_data, format=fmt.upper())
    binary_data = binary_data.getvalue()
    img_str = b"data:image/png;base64," + base64.b64encode(binary_data)
    return img_str.decode(encoding='utf-8')


if __name__ == '__main__':
    _str = get_captcha_str()
    print(get_captcha_image(_str))