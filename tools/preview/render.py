"""Render native-size font specimens and a self-contained local comparison page."""
from __future__ import annotations

import hashlib
import html
import json
import os
from pathlib import Path
from urllib.parse import quote

from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont, features

from tools.preview.settings import DEFAULT_TEXTS, _settings

WIDTH, MARGIN = 1280, 24


def _wrap(text: str, font: ImageFont.FreeTypeFont) -> list[str]:
    lines = []
    for paragraph in text.split("\n"):
        line = ""
        for character in paragraph:
            if line and font.getlength(line + character) > WIDTH - 2 * MARGIN:
                space = line.rfind(" ")
                if space > 0:
                    lines.append(line[:space])
                    line = line[space + 1:]
                elif character in "，。！？、；：,.!?;:" and len(line) > 1:
                    lines.append(line[:-1])
                    line = line[-1]
                else:
                    lines.append(line)
                    line = ""
            line += character
        lines.append(line)
    return lines


def _raster(path: Path, output: Path, size: int, texts: list[str], engine) -> None:
    font = ImageFont.truetype(str(path), size, layout_engine=engine)
    ascent, descent = font.getmetrics()
    lines = [line for text in texts for line in _wrap(text, font)]
    operations = []
    cursor = MARGIN
    for line in lines:
        bounds = font.getbbox(line, anchor="ls")
        above, below = max(ascent, -bounds[1]), max(descent, bounds[3])
        baseline = cursor + above
        operations.append((line, baseline))
        cursor = baseline + below + max(10, size // 3)
    image = Image.new("RGB", (WIDTH, cursor + MARGIN), "white")
    draw = ImageDraw.Draw(image)
    for line, baseline in operations:
        draw.line((MARGIN, baseline, WIDTH - MARGIN, baseline), fill="#e6ebf1")
        draw.text((MARGIN, baseline), line, font=font, fill="#18202b", anchor="ls")
    image.save(output)


def render_previews(font_dir: Path, output: Path, settings: dict | None = None) -> Path:
    manifest = json.loads((font_dir / "build.json").read_text(encoding="utf-8"))
    assets = {}
    for label, filename in manifest["fonts"].items():
        if Path(filename).name != filename:
            raise ValueError(f"Preview requires a relative font filename: {filename}")
        assets[label] = (font_dir / filename).resolve()
    return render_assets(assets, output, settings, title=Path(manifest.get("recipe", "Custom")).stem)


def render_comparison(runs: dict[str, Path], output: Path, *, link_dir: Path) -> Path:
    """Compare all candidates with the same default text and sizes."""
    assets = {}
    for name, run in runs.items():
        manifest = json.loads((run / "fonts/build.json").read_text(encoding="utf-8"))
        for label, filename in manifest["fonts"].items():
            if Path(filename).name != filename:
                raise ValueError(f"Invalid font filename: {filename}")
            assets[f"{name} / {label}"] = (run / "fonts" / filename).resolve()
    return render_assets(assets, output, title="配方横向比较（统一样本）", link_dir=link_dir)


def render_assets(assets: dict[str, Path], output: Path, settings: dict | None = None, *,
                  title: str = "Custom", link_dir: Path | None = None) -> Path:
    sizes, texts = _settings(settings)
    groups: dict[Path, list[str]] = {}
    for label, path in assets.items():
        groups.setdefault(path, []).append(label)
    if not groups:
        raise ValueError("No fonts to preview")
    output.mkdir(parents=True, exist_ok=True)
    raqm = features.check_feature("raqm")
    engine = ImageFont.Layout.RAQM if raqm else ImageFont.Layout.BASIC
    renderer = "FreeType + HarfBuzz (RAQM)" if raqm else "FreeType (basic layout)"
    sections = []
    for index, (path, labels) in enumerate(groups.items(), 1):
        samples = texts
        role = labels[0].split(" / ")[-1]
        if (not settings or "texts" not in settings) and role in ("sc", "tc", "jp", "kr", "lgc"):
            samples = DEFAULT_TEXTS[4:]
            if role != "lgc":
                samples = [DEFAULT_TEXTS[("sc", "tc", "jp", "kr").index(role)], *samples]
        sample_points = {ord(c) for text in samples for c in text if not c.isspace()}
        filename = path.name
        font_link = quote(os.path.relpath(path, link_dir or output).replace("\\", "/"))
        with TTFont(path) as font:
            missing = sorted(sample_points - set(font.getBestCmap()))
            upem = font["head"].unitsPerEm
        fingerprint = hashlib.sha256(path.read_bytes()).hexdigest()[:12]
        warning = ("样本文字缺字：" + " ".join(f"{chr(cp)} (U+{cp:04X})" for cp in missing)
                   if missing else "当前样本文字全部覆盖")
        for size in sizes:
            png = f"font-{index:02d}-{size}px.png"
            _raster(path, output / png, size, samples, engine)
            sections.append(
                f'<section class="specimen" data-size="{size}"><header>'
                f'<h2>{html.escape(" / ".join(labels))} <small>{size} px</small></h2>'
                f'<a href="{font_link}">{html.escape(filename)}</a>'
                f'<p>UPM {upem} · SHA-256 {fingerprint}</p>'
                f'<p class="{"missing" if missing else "coverage"}">{html.escape(warning)}</p>'
                f'</header><div class="viewport"><img src="{png}" width="{WIDTH}" '
                f'alt="{html.escape(filename)} at {size}px"></div></section>'
            )
    selected = 16 if 16 in sizes else sizes[0]
    options = "".join(f'<option value="{size}" {"selected" if size == selected else ""}>'
                      f'{size} px</option>' for size in sizes)
    title = html.escape(title)
    page = '''<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>PAGETITLE · 字体样张</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f4f3ef;color:#18202b;font:15px/1.6 system-ui,sans-serif}
main{max-width:1390px;margin:auto;padding:28px}h1{margin:0;font-size:28px}h2{margin:0;font-size:21px}
small{font-weight:400;color:#607082}a{color:#305e94}p{margin:4px 0}.intro{margin:8px 0 20px;color:#536273}
.toolbar{position:sticky;top:0;z-index:1;background:#f4f3eff5;padding:12px 0;display:flex;gap:24px;flex-wrap:wrap}
select{font:inherit;padding:3px 8px;margin-left:8px}.specimen{background:white;border:1px solid #dfe3e8;margin:20px 0;border-radius:8px;overflow:hidden}
header{padding:16px 24px;border-bottom:1px solid #edf0f3}.viewport{overflow:auto}img{display:block;max-width:none}
.missing{color:#9c4a16;overflow-wrap:anywhere}.coverage{color:#3b725c}header p{font-size:13px}
[hidden]{display:none!important}
</style><main><h1>PAGETITLE · 字体样张</h1><p class="intro">地区样文与公共样文、同一像素字号，比较各字体的字形、字面和基线。
100% 为原生像素；放大采用整数倍显示。浅线标记基线。此处为本地字体渲染，不模拟游戏。</p>
<div class="toolbar"><label>字号<select id="size">OPTIONS<option value="all">全部字号</option></select></label>
<label>显示倍率<select id="zoom"><option value="1">100%</option><option value="2">200%</option><option value="3">300%</option></select></label>
<span>RENDERER</span></div>SECTIONS
<script>
const size = document.querySelector('#size'), zoom = document.querySelector('#zoom');
function update(){
  document.querySelectorAll('.specimen').forEach(s => s.hidden = size.value !== 'all' && s.dataset.size !== size.value);
  document.querySelectorAll('img').forEach(i => { i.style.width = (i.naturalWidth || 1280) * Number(zoom.value) + 'px'; i.style.imageRendering = zoom.value === '1' ? 'auto' : 'pixelated'; });
}
size.addEventListener('change', update); zoom.addEventListener('change', update); update();
</script></main></html>'''
    page = (page.replace("OPTIONS", options).replace("RENDERER", renderer)
            .replace("PAGETITLE", title).replace("SECTIONS", "\n".join(sections)))
    index_path = output / "index.html"
    index_path.write_text(page, encoding="utf-8")
    return index_path
