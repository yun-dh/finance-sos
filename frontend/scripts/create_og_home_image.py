"""Generate the social preview image from the Finance SOS home-screen design."""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


WIDTH, HEIGHT = 1200, 630
ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "public" / "og-home.png"
FONT_PATH = "/System/Library/Fonts/Supplemental/AppleGothic.ttf"

BLUE = "#1B4FD8"
BLUE_SOFT = "#EEF3FF"
INK = "#0F1923"
SLATE = "#475569"
MUTED = "#94A3B8"
LINE = "#E2E8F0"
BG = "#F7F9FC"
WHITE = "#FFFFFF"


def font(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONT_PATH, size)


def rounded(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], radius: int, fill: str, outline: str | None = None, width: int = 1) -> None:
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def build() -> Path:
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    image = Image.new("RGB", (WIDTH, HEIGHT), BG)
    draw = ImageDraw.Draw(image)

    draw.rectangle((0, 0, WIDTH, 72), fill=WHITE)
    draw.line((0, 71, WIDTH, 71), fill=LINE, width=1)
    draw.text((72, 22), "금융 SOS", fill=BLUE, font=font(26))

    # The home screen's core message and primary action.
    rounded(draw, (282, 121, 918, 551), 26, WHITE, LINE, 2)
    rounded(draw, (338, 170, 568, 206), 18, BLUE_SOFT)
    draw.text((358, 179), "금융사기 대응 안내 서비스", fill=BLUE, font=font(16))

    draw.text((338, 248), "지금 상황을 차분히 정리하고,", fill=INK, font=font(36))
    draw.text((338, 297), "먼저 해야 할 일을 안내해드려요.", fill=INK, font=font(36))
    draw.text((338, 365), "복잡한 금융 용어 없이 현재 상황에 맞는", fill=SLATE, font=font(18))
    draw.text((338, 393), "대응 방법을 순서대로 알려드립니다.", fill=SLATE, font=font(18))

    rounded(draw, (338, 446, 862, 517), 15, BLUE)
    draw.text((368, 462), "금융 SOS 시작하기", fill=WHITE, font=font(23))
    draw.text((368, 491), "현재 상황을 확인하고 필요한 대응을 안내받으세요", fill="#DCE8FF", font=font(14))
    draw.text((815, 465), "›", fill=WHITE, font=font(38))

    image.save(OUTPUT, "PNG", optimize=True)
    return OUTPUT


if __name__ == "__main__":
    print(build())
