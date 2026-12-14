# /// script
# requires-python = ">=3.9"
# dependencies = ["pymupdf>=1.24.4"]
# ///
"""Assemble a summary and ordered student reports, preserving the original pages."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

import pymupdf as pdf


def pandoc_path(explicit):
    if explicit:
        return explicit
    binary = shutil.which("pandoc")
    if binary:
        return binary
    try:
        import pypandoc
    except ImportError as error:
        raise ValueError("Markdown 转换需要 Pandoc 或 pypandoc-binary") from error
    return pypandoc.get_pandoc_path()


def renderer_env(folder):
    # The headless macOS build may see only its Latin fonts in a clean profile.
    env = os.environ.copy()
    if sys.platform == "darwin" and "FONTCONFIG_FILE" not in env:
        config = folder / "fonts.conf"
        config.write_text("""<fontconfig>
  <dir>/System/Library/Fonts</dir>
  <dir>/Library/Fonts</dir>
  <dir>~/Library/Fonts</dir>
  <cachedir prefix="xdg">fontconfig</cachedir>
  <alias binding="strong"><family>SimSun</family><prefer><family>Songti SC</family></prefer></alias>
  <alias binding="strong"><family>方正粗黑宋简体</family><prefer><family>Songti SC</family></prefer></alias>
</fontconfig>""", encoding="utf-8")
        env["FONTCONFIG_FILE"] = str(config)
        env.setdefault("XDG_CACHE_HOME", str(folder.parent / "cache"))
    return env


def convert(source, folder, tools):
    extension = source.suffix.lower()
    if extension == ".pdf":
        return source
    folder.mkdir()
    if extension in (".md", ".markdown"):
        # Resolve figures relative to the student's file, not the installed skill.
        docx = folder / "report.docx"
        subprocess.run(
            [pandoc_path(tools.pandoc), "--fail-if-warnings", "--from=markdown", str(source), "-o", str(docx)],
            cwd=source.parent, check=True,
        )
        source = docx
    elif extension not in (".doc", ".docx"):
        raise ValueError(f"请先将此文件转换为 PDF：{source}")
    subprocess.run(
        [tools.soffice, f"-env:UserInstallation={(folder / 'profile').as_uri()}",
         "--headless", "--convert-to", "pdf", "--outdir", str(folder), str(source)],
        check=True, env=renderer_env(folder),
    )
    result = folder / (source.stem + ".pdf")
    if not result.is_file():
        raise ValueError(f"未能导出 {source.name}，请用 Word 导出 PDF 后再合订")
    return result


def title_strip(name, width):
    """Embed and subset only the new title fonts, keeping Latin spacing natural."""
    cjk = pdf.Font(fontname="cjk")
    latin = pdf.Font(fontname="tiro")
    parts = [("【", cjk), (name, latin if name.isascii() else cjk), ("】", cjk)]
    size = 12
    length = sum(font.text_length(text, fontsize=size) for text, font in parts)
    if length > width - 12:
        size *= (width - 12) / length
        length = width - 12
    if size < 8 or any(not font.has_glyph(ord(ch)) for text, font in parts for ch in text):
        raise ValueError(f"请手动核对附件标题的字体或宽度：{name}")
    strip = pdf.open()
    page = strip.new_page(width=width, height=36)
    writer = pdf.TextWriter(page.rect)
    x = (width - length) / 2
    for text, font in parts:
        writer.append((x, 22), text, font=font, fontsize=size)
        x += font.text_length(text, fontsize=size)
    writer.write_text(page)
    strip.subset_fonts()
    return strip


def add_title(page, name):
    lines = page.get_text("text", sort=True).strip().splitlines()
    title = f"【{name}】"
    if lines and "".join(lines[0].split()) == "".join(title.split()):
        return
    if lines and lines[0].strip().startswith("【") and lines[0].strip().endswith("】"):
        raise ValueError(f"请先核对已有标题 {lines[0]} 与 {title} 的关系")

    # A raster check also catches scans, logos and rules that text extraction misses.
    strip = pdf.Rect(0, 0, page.rect.width, 36)
    top = page.get_pixmap(clip=strip, colorspace=pdf.csGRAY, alpha=False)
    crowded = min(top.samples) < 245
    rotation = page.rotation
    if crowded:
        # Extend the visible top edge. PDF media boxes count up from the bottom,
        # whereas PyMuPDF crop boxes count down from the top of the media box.
        crop = page.cropbox
        media_delta = {0: (0, 0, 0, 36), 90: (-36, 0, 0, 0),
                       180: (0, -36, 0, 0), 270: (0, 0, 36, 0)}
        page.set_mediabox(page.mediabox + media_delta[rotation])
        page.set_cropbox(crop + (media_delta[0] if rotation == 180 else media_delta[rotation]))
    area = strip * page.derotation_matrix
    page.set_rotation(0)
    if crowded:
        page.draw_rect(area, color=None, fill=(1, 1, 1))
    with title_strip(name, strip.width) as heading:
        page.show_pdf_page(area, heading, 0, rotate=rotation)
    page.set_rotation(rotation)


def assemble(args, temp):
    inputs = [(None, args.summary), *args.report]
    sources = set()
    total = 0
    with pdf.open() as output:
        for index, (name, filename) in enumerate(inputs):
            source = Path(filename).resolve(strict=True)
            if source in sources:
                raise ValueError(f"同一文件重复纳入：{source.name}")
            sources.add(source)
            path = convert(source, temp / str(index), args)
            with pdf.open(path) as document:
                if document.needs_pass or not document.page_count:
                    raise ValueError(f"请检查文件是否加密或为空：{source.name}")
                start = total
                output.insert_pdf(document)
                total += document.page_count
                if name is not None:
                    if not name.strip():
                        raise ValueError("请提供已确认的附件姓名")
                    add_title(output[start], name.strip())
                print(f"{name or '总结'}  第 {start + 1}–{total} 页  {source.name}")
        compiled = temp / "compiled.pdf"
        output.save(compiled, garbage=3, deflate=True)
    with pdf.open(compiled) as check:
        if check.page_count != total:
            raise ValueError("合订页数与输入页数之和不符")
    with args.output.open("xb") as stream:
        stream.write(compiled.read_bytes())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("summary", type=Path, help="总结 DOCX 或已导出的 PDF")
    parser.add_argument("output", type=Path, help="新建的合订 PDF 路径")
    parser.add_argument("--report", nargs=2, action="append", default=[],
                        metavar=("NAME", "FILE"), help="按合订顺序重复传入姓名和文件")
    parser.add_argument("--soffice", default="soffice", help="可选的 soffice 绝对路径")
    parser.add_argument("--pandoc", help="可选的 pandoc 绝对路径")
    args = parser.parse_args()
    try:
        with TemporaryDirectory() as folder:
            assemble(args, Path(folder).resolve())
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        parser.error(str(error))
    print(args.output)


if __name__ == "__main__":
    main()
