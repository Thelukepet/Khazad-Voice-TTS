"""Static calibration: the user draws a box around the quest text and chooses a read key."""

# > Standard Library
import time

# > Third-party Libraries
import cv2
import numpy as np
from PIL import ImageGrab

from khazad.settings.config import DEFAULT_READ_KEY, ConfigManager
from khazad.triggers.keys import ask_read_key, chosen_keys, label


def draw_instructions(img: np.ndarray, text: str) -> None:
    """
    Draws a UI overlay on the image with instructions.

    Parameters
    ----------
    img : np.ndarray
        The screenshot image (BGR format) to draw upon.
    text : str
        The instruction text to display in the banner.
    """
    h, w = img.shape[:2]

    # 1. Draw a dark banner at the top
    banner_height = 160
    overlay = img.copy()
    cv2.rectangle(overlay, (0, 0), (w, banner_height), (0, 0, 0), -1)
    alpha = 0.85
    cv2.addWeighted(overlay, alpha, img, 1 - alpha, 0, img)

    # 2. Draw Text
    font = cv2.FONT_HERSHEY_SIMPLEX
    cv2.putText(img, text, (30, 60), font, 1.2, (255, 255, 255), 2, cv2.LINE_AA)
    cv2.putText(
        img,
        "Click & Drag to draw box. Press SPACE to confirm. Press C to retry.",
        (30, 110),
        font,
        0.7,
        (200, 200, 200),
        1,
        cv2.LINE_AA,
    )


def select_roi(img: np.ndarray, title: str, instruction: str) -> tuple:
    """
    Opens the visual selection window using OpenCV's selectROI.

    Parameters
    ----------
    img : np.ndarray
        The screenshot image (BGR).
    title : str
        The window title for the ROI selector.
    instruction : str
        The text instruction to display to the user.

    Returns
    -------
    tuple or None
        (x, y, w, h) of the selected region, or None if selection was invalid/cancelled.
    """
    display_img = img.copy()
    draw_instructions(display_img, instruction)

    window_name = "Khazad-Voice: Static Quest Window Calibration"
    cv2.namedWindow(window_name, cv2.WINDOW_NORMAL)
    cv2.setWindowProperty(window_name, cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)
    cv2.setWindowProperty(window_name, cv2.WND_PROP_TOPMOST, 1)

    bbox = cv2.selectROI(window_name, display_img, fromCenter=False, showCrosshair=True)
    cv2.destroyWindow(window_name)

    if bbox[2] == 0 or bbox[3] == 0:
        return None

    return bbox


def update_config(box: tuple, read_key: str = DEFAULT_READ_KEY):
    """Save the box, as (x, y, w, h), and the read key of static mode."""
    x, y, w, h = box
    cfg = ConfigManager()
    cfg.change(
        "TTSSettings",
        {
            "quest_window_box_x": x,
            "quest_window_box_y": y,
            "quest_window_width": w,
            "quest_window_height": h,
        },
    )
    cfg.change("Keys", {"static_read_key": read_key})


def main():
    print("=================================================")
    print("   Khazad-Voice: Static Quest Window Calibration")
    print("=================================================")
    print("\nThis tool lets you manually define the quest window bounding box.")
    print("Use this if automatic template matching doesn't work on your setup.")
    print("\n1. Open LOTRO with a quest window visible.")
    print("2. Make sure the quest TEXT body is fully visible (not the title bar).")
    print("3. Switch to the game NOW.")

    print("\nTaking screenshot in 10 seconds...")
    for i in range(10, 0, -1):
        print(f"{i}...")
        time.sleep(1)

    print("📸 SNAP! Screen captured.")

    try:
        screenshot = ImageGrab.grab()
    except OSError:
        print("❌ Error: Could not grab screen. Run as Admin?")
        return

    img_bgr = cv2.cvtColor(np.array(screenshot), cv2.COLOR_RGB2BGR)

    # Select the quest text body area
    print("\n📏 Draw a box around the QUEST TEXT BODY area (the main text content).")
    print("   Do NOT include the title bar or borders.")

    box = select_roi(
        img_bgr,
        "Select Quest Text Body",
        "Draw box around the quest text body (main content area)",
    )

    if not box:
        print("\n❌ No valid selection made. Please run again.")
        return

    x, y, w, h = box
    print(f"\n✅ Selected box: x={x}, y={y}, w={w}, h={h}")

    read_key = ask_read_key("static")
    update_config(box, read_key)

    print("\n=================================================")
    print("✅ CALIBRATION SUCCESS!")
    print(f"   Quest text box: [{x}, {y}, {w}, {h}]")
    print(f"   Read key      : {label(read_key)}")
    print("=================================================")
    print("\n🎮 HOW TO USE:")
    print("   1. Start Khazad in STATIC mode")
    print(f"   2. Press {label(read_key)} whenever you want to hear the quest text")
    print(f"   3. Press {label(chosen_keys('static').stop)} to stop the voice")
    print("\n📝 Retail mode does not use the box: it finds the quest window itself.")
