import cv2

# 编码为 PNG 二进制
def encode_png(img):
    """将 OpenCV 图像编码为 PNG 字节串。"""
    _, encoded_img = cv2.imencode(".png", img)
    return encoded_img.tobytes()

def crop(img, x1, y1, x2, y2):
    """裁剪图片区域 (x1,y1)左上 (x2,y2)右下"""
    return img[y1:y2, x1:x2]
