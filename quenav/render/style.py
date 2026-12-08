"""Every colour and visual constant in one place."""
from dataclasses import dataclass


@dataclass(frozen=True)
class GlassStyle:
    """A liquid-glass material, in the spirit of Apple's 2025 design language:
    mostly clear, lensing at the rim, lit from above, with a bright edge."""

    tint: tuple            # RGBA laid flat over the backdrop
    sheen: float           # white at the top, fading by mid-height
    shade: float           # black at the bottom, for depth
    rim: tuple             # rim alpha at (top, middle, bottom)
    glint: float           # extra brightness of the rim at the top-left/bottom-right
    inner_rim: float       # soft second edge just inside the rim
    refraction: tuple = ()  # ((band width, displacement) px, ...) widest band first
    specular: float = 0.0  # cursor-following highlight on the crest


@dataclass(frozen=True)
class ShadowStyle:
    blur: float
    offset_y: float
    alpha: float


DOCK_GLASS = GlassStyle(
    tint=(1.0, 1.0, 1.0, 0.07),
    sheen=0.16,
    shade=0.14,
    rim=(0.75, 0.16, 0.36),
    glint=0.6,
    inner_rim=0.14,
    refraction=((14, 2.0), (8, 4.5), (3, 8.0)),
    specular=0.22,
)

TOOLTIP_GLASS = GlassStyle(
    tint=(0.07, 0.07, 0.09, 0.62),
    sheen=0.10,
    shade=0.0,
    rim=(0.45, 0.10, 0.20),
    glint=0.3,
    inner_rim=0.06,
    refraction=((5, 2.5),),
)

MENU_GLASS = GlassStyle(
    tint=(0.09, 0.09, 0.11, 0.78),
    sheen=0.08,
    shade=0.06,
    rim=(0.50, 0.10, 0.22),
    glint=0.35,
    inner_rim=0.06,
    refraction=((8, 3.0), (3, 6.0)),
)

DOCK_SHADOW = ShadowStyle(blur=24, offset_y=8, alpha=0.24)

TOOLTIP_FONT_PX = 12
TOOLTIP_PADDING = (5, 10)   # vertical, horizontal
TOOLTIP_RADIUS = 9
TOOLTIP_GAP = 8             # between tooltip and icon

MENU_FONT_PX = 13
MENU_RADIUS = 14
MENU_DANGER_RGB = (1.0, 0x8A / 255, 0x8A / 255)
MENU_HOVER_RGBA = (1.0, 1.0, 1.0, 0.10)

HOVER_BRIGHTNESS = 0.18     # brightness(1.18)
INDICATOR = {"height": 3, "gap": 4, "rest": 6, "hover": 16}
FALLBACK_ACCENT = (0.6, 0.65, 0.75)
