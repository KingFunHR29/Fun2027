
import os
import random
import urllib.request
from PIL import Image, ImageDraw, ImageFont

# Fixed page settings
W, H = 1240, 1754
FONT_FILE = "Kalam-Regular.ttf"

INK = (35, 58, 125)
PAPER = (255, 255, 250)
RULE = (190, 210, 235)
MARGIN = (215, 100, 100)


def get_font():
    """Download handwriting font if it does not exist."""
    if not os.path.exists(FONT_FILE):
        url = (
            "https://raw.githubusercontent.com/"
            "google/fonts/main/ofl/kalam/Kalam-Regular.ttf"
        )
        urllib.request.urlretrieve(url, FONT_FILE)

    return FONT_FILE


def draw_word(image, word, x, y, font):
    bbox = font.getbbox(word)

    width = max(1, bbox[2] - bbox[0] + 20)
    height = max(1, bbox[3] - bbox[1] + 20)

    layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)

    draw.text(
        (10 - bbox[0], 10 - bbox[1]),
        word,
        font=font,
        fill=INK + (random.randint(220, 255),)
    )

    angle = random.uniform(-2.0, 2.0)

    layer = layer.rotate(
        angle,
        resample=Image.Resampling.BICUBIC,
        expand=True
    )

    y_variation = random.randint(-3, 3)

    image.paste(
        layer,
        (int(x), int(y + y_variation)),
        layer
    )

    return layer.width


def wrap_text(text, font_path):
    font = ImageFont.truetype(font_path, 35)

    dummy = Image.new("RGB", (10, 10))
    draw = ImageDraw.Draw(dummy)

    lines = []

    for paragraph in text.splitlines():

        if not paragraph.strip():
            lines.append("")
            continue

        words = paragraph.split()
        current = ""

        for word in words:
            test = current + " " + word if current else word

            if draw.textbbox((0, 0), test, font=font)[2] < 1020:
                current = test
            else:
                if current:
                    lines.append(current)
                current = word

        if current:
            lines.append(current)

    return lines


def create_page(lines, page_number, font_path):
    image = Image.new("RGB", (W, H), PAPER)
    draw = ImageDraw.Draw(image)

    font = ImageFont.truetype(font_path, 35)

    # Notebook lines
    for y in range(110, H - 60, 55):
        draw.line((50, y, W - 50, y), fill=RULE, width=2)

    # Red margin
    draw.line((150, 50, 150, H - 60), fill=MARGIN, width=3)

    y = 135

    for line in lines:
        if not line.strip():
            y += 55
            continue

        x = 180

        for word in line.split():
            word_width = draw_word(image, word, x, y, font)
            x += word_width + random.randint(5, 12)

        y += random.randint(51, 57)

    small_font = ImageFont.truetype(font_path, 20)

    draw.text(
        (W - 100, H - 55),
        str(page_number),
        font=small_font,
        fill=INK
    )

    return image


def generate_note(text, output_dir="uploads/handwritten_notes"):
    """
    Generate handwritten JPG pages.

    Returns:
        str: Absolute path of the generated JPG image.
    """

    if not text or not text.strip():
        raise ValueError("Note text cannot be empty.")

    os.makedirs(output_dir, exist_ok=True)

    font_path = get_font()
    lines = wrap_text(text, font_path)

    # This function returns one JPG path.
    # Keep the generated content on one page.
    if len(lines) > 25:
        raise ValueError(
            "Text exceeds one handwritten page. "
            "Split the content before generating the image."
        )

    image = create_page(lines, 1, font_path)

    filename = f"handwritten_{random.randrange(100000, 999999)}.jpg"
    file_path = os.path.abspath(os.path.join(output_dir, filename))

    image.save(file_path, format="JPEG", quality=95)

    return file_path
