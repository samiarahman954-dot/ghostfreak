from __future__ import annotations

WINDOWS_FONTS = [
    "Arial", "Arial Black", "Arial Narrow", "Bahnschrift", "Calibri",
    "Calibri Light", "Cambria", "Cambria Math", "Candara", "Comic Sans MS",
    "Consolas", "Constantia", "Corbel", "Courier New", "Ebrima",
    "Gabriola", "Gadugi", "Georgia", "Impact", "Ink Free", "Javanese Text",
    "Leelawadee UI", "Lucida Console", "Lucida Sans Unicode", "Malgun Gothic",
    "Marlett", "Microsoft Himalaya", "Microsoft JhengHei", "Microsoft Sans Serif",
    "Microsoft YaHei", "MingLiU-ExtB", "Mongolian Baiti",
    "MS Gothic", "MV Boli", "Myanmar Text", "Nirmala UI", "Palatino Linotype",
    "Segoe MDL2 Assets", "Segoe Print", "Segoe Script", "Segoe UI",
    "Segoe UI Emoji", "Segoe UI Historic", "Segoe UI Symbol", "SimSun",
    "Sitka", "Sylfaen", "Symbol", "Tahoma", "Times New Roman", "Trebuchet MS",
    "Verdana", "Webdings", "Wingdings", "Yu Gothic",
]

MACOS_FONTS = [
    "American Typewriter", "Andale Mono", "Apple Chancery", "Apple Color Emoji",
    "Apple SD Gothic Neo", "Apple Symbols", "AppleGothic", "AppleMyungjo",
    "Arial", "Arial Black", "Arial Hebrew", "Arial Narrow", "Arial Rounded MT Bold",
    "Avenir", "Avenir Next", "Avenir Next Condensed", "Baskerville", "Big Caslon",
    "Bodoni 72", "Bradley Hand", "Chalkboard", "Chalkboard SE", "Chalkduster",
    "Charter", "Cochin", "Comic Sans MS", "Copperplate", "Courier", "Courier New",
    "Didot", "Futura", "Geneva", "Georgia", "Gill Sans",
    "Helvetica", "Helvetica Neue", "Herculanum", "Hiragino Sans",
    "Hoefler Text", "Impact", "Kefa", "Luminari", "Marker Felt", "Menlo",
    "Monaco", "Noteworthy", "Optima", "Palatino", "Papyrus", "Phosphate",
    "Rockwell", "SF Pro", "SF Pro Display", "SF Pro Text",
    "SignPainter", "Skia", "Snell Roundhand", "Symbol", "Tahoma", "Times",
    "Times New Roman", "Trebuchet MS", "Verdana", "Zapfino",
]

ANDROID_FONTS = [
    "Roboto", "Noto Sans", "Noto Serif", "Noto Color Emoji", "Noto Sans CJK",
    "Droid Sans Mono", "Droid Sans", "sans-serif", "sans-serif-condensed",
    "sans-serif-light", "sans-serif-medium", "sans-serif-black", "sans-serif-thin",
    "serif", "monospace",
]

IOS_FONTS = [
    "Academy Engraved LET", "American Typewriter",
    "Apple Color Emoji", "Apple SD Gothic Neo", "Arial", "Arial Hebrew",
    "Arial Rounded MT Bold", "Avenir", "Avenir Next", "Avenir Next Condensed",
    "Baskerville", "Bodoni 72", "Bradley Hand", "Chalkboard SE", "Chalkduster",
    "Cochin", "Copperplate", "Courier", "Courier New", "Didot",
    "Futura", "Georgia", "Gill Sans",
    "Helvetica", "Helvetica Neue", "Hoefler Text",
    "Marker Felt", "Menlo", "Noteworthy", "Optima", "Palatino", "Papyrus",
    "Rockwell", "SF Pro", "SF Pro Display", "SF Pro Text",
    "SignPainter", "Snell Roundhand", "Symbol",
    "Times New Roman", "Trebuchet MS", "Verdana", "Zapfino",
]

OS_FONT_MAP = {
    "windows": WINDOWS_FONTS,
    "macos": MACOS_FONTS,
    "android": ANDROID_FONTS,
    "ios": IOS_FONTS,
}


def sample_fonts(rng, os_family: str) -> list[str]:
    base = OS_FONT_MAP.get(os_family, WINDOWS_FONTS)
    keep_ratio = rng.uniform(0.75, 0.95)
    n_keep = int(len(base) * keep_ratio)
    chosen = sorted(rng.sample(base, n_keep))
    extras = rng.sample(
        ["Open Sans", "Roboto", "Montserrat", "Lato", "Source Sans Pro", "Inter"],
        k=rng.randint(0, 3),
    )
    return sorted(set(chosen) | set(extras))
