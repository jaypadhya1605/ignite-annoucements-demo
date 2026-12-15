"""Build the portable PowerPoint from the browser sources and the presenter guide."""

import base64
import io
import json
import re
import subprocess
import tempfile
import uuid
import wave
from array import array
from datetime import datetime, timezone
from html import escape
from pathlib import Path

from lxml import etree, html
from PIL import Image
from pptx import Presentation
from pptx.opc.constants import RELATIONSHIP_TYPE as RT
from pptx.opc.package import Part
from pptx.opc.packuri import PackURI
from pptx.util import Pt

from present import DECK, SECTIONS, read_blocks

ROOT = Path(__file__).resolve().parent
SAMPLES = ROOT / "samples"
# IDs 1-13 stay aligned with the browser exercises and the guide.
DECK_ORDER = (1, 2, 3, 4, 14, 5, 6, 7, 15, 8, 16, 9, 17, 10, 11, 12, 13)
ICONS = {
    "foundry": "M4 17L12 3l8 14M7 12h10M5 21h14",
    "models": "M3 7l9-5 9 5-9 5zM3 12l9 5 9-5M3 17l9 5 9-5",
    "iq": "M3 4h7l2 2 2-2h7v15h-7l-2 2-2-2H3zM12 6v15",
    "insights": "M3 3v18h18M7 16v-4M12 16V6M17 16V9",
}


def icon(path):
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">'
           f'<path d="{path}" fill="none" stroke="#4938bb" stroke-width="2" '
           'stroke-linejoin="round" stroke-linecap="round"/></svg>')
    data = base64.b64encode(svg.encode()).decode()
    return f'<img class="product-icon" alt="" src="data:image/svg+xml;base64,{data}">'


def waveform():
    # The first turn in the conversation is the member recording on slide 7.
    with wave.open(str(SAMPLES / "conversation.wav"), "rb") as clip:
        samples = array("h", clip.readframes(round(clip.getframerate() * 6.37)))
    levels = []
    for i in range(84):
        chunk = samples[i * len(samples) // 84:(i + 1) * len(samples) // 84]
        levels.append((sum(x * x for x in chunk) / len(chunk)) ** .35)
    return "".join(f'<span style="height:{6 + round(85 * v / max(levels))}%"></span>' for v in levels)


def pages():
    def source(name):
        return (ROOT / "slides" / name).read_text(encoding="utf-8")

    replay = json.loads((SAMPLES / "replay.json").read_bytes())
    values = {name: icon(path) for name, path in ICONS.items()}
    values.update(clip=base64.b64encode((SAMPLES / "call.mp3").read_bytes()).decode(),
                  call=escape(replay["audio"]["text"]), wave=waveform(),
                  status='<span class="tag mode" role="status"></span>')
    result = [source(section + ".html") for section in SECTIONS[:4]]
    template = result[3]
    css = template.split("<style>")[1].split("</style>")[0] + source("experience.css")
    values["fit"] = "const fit = " + template.split("const fit = ")[1].split("})();")[0]
    parts = re.split(r"^// -- ([a-z]+)\s*\n", source("actions.js"), flags=re.M)
    scripts = dict(zip(parts[1::2], parts[2::2]))
    blocks = re.split(r"^<!-- (\d+) (\w+)(?: (\w+))? -->\s*\n",
                      source("blocks.html").rstrip() + "\n" + source("inserts.html"), flags=re.M)
    for number, section, label, block in zip(blocks[1::4], blocks[2::4], blocks[3::4], blocks[4::4]):
        if int(number) != len(result) + 1 or bool(label) != (len(result) >= len(SECTIONS)):
            raise ValueError(f"Unexpected section {section} on slide {number}")
        if not label and section != SECTIONS[len(result)]:
            raise ValueError(f"Unexpected browser exercise {section} on slide {number}")
        head, body = block.split("</header>")
        topic, title, lead = re.findall(r"<(?:div|h2|p)>(.*?)</(?:div|h2|p)>", head)
        plain = re.sub("<[^>]+>", "", title.replace("<br>", " "))
        if label:
            script = scripts["choices"]
        else:
            label = f"{int(number)-1:02d}"
            records = {key: replay[key] for key in re.findall('data-run="([^"]+)"', body)}
            script = parts[0] + scripts[section] + scripts["shared"]
            script = script.replace("{{records}}", json.dumps(records).replace("<", r"\u003c"))
        result.append(f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{plain}</title><style>{css}</style></head><body><div class="slide-frame">
<section class="scene entering" id="{section}" data-title="{topic}" aria-labelledby="{section}-title">
<div class="scene-head"><div class="eyebrow">{label} / {topic}</div>
<h2 id="{section}-title" tabindex="-1">{title}</h2><p class="lead" role="status">{lead}</p></div>
{body}</section></div><script>{script}</script></body></html>""")
    if sorted(DECK_ORDER) != list(range(1, len(result) + 1)):
        raise ValueError("Incomplete slide sources")
    return [re.sub(r"\{\{(\w+)\}\}", lambda m: values[m[1]], page) for page in result]


def preview(folder, number):
    first = folder / f"{number}.png"
    alternate = sorted(folder.glob(f"{number}-*.png"))
    if not alternate:
        return first
    frames = [Image.open(p).convert("RGB").quantize(colors=256) for p in [first, *alternate]]
    gif = first.with_suffix(".gif")
    frames[0].save(gif, save_all=True, append_images=frames[1:], duration=5000, loop=0, disposal=2)
    return gif


def embed(slide, page, number, folder):
    # Office reads the web extension; other viewers can display its native picture.
    package = slide.part.package
    we = "http://schemas.microsoft.com/office/webextensions/webextension/2010/11"
    ext = Part(PackURI(f"/ppt/webextensions/webextension{number}.xml"),
               "application/vnd.ms-office.webextension+xml", package)
    png = package.get_or_add_image_part(str(folder / f"{number}.png"))
    snapshot = ext.relate_to(png, RT.IMAGE)
    node = etree.fromstring(f"""
    <we:webextension xmlns:we="{we}" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"
                     id="{{{str(uuid.uuid4()).upper()}}}">
      <we:reference id="fa000000210" version="1.0.0.0" store="en-US" storeType="sdxcatalog"/>
      <we:alternateReferences/><we:properties><we:property name="contentBlockHtml"/></we:properties>
      <we:bindings/><we:snapshot r:embed="{snapshot}"/>
    </we:webextension>""")
    node.find(".//{*}property").set("value", json.dumps(page))
    ext.blob = etree.tostring(node, encoding="UTF-8", xml_declaration=True)
    rid = slide.part.relate_to(ext, "http://schemas.microsoft.com/office/2011/relationships/webextension")
    pic = slide.shapes.add_picture(str(preview(folder, number)), 0, 0, 12192000, 6858000)
    pic.name = "Recorded example"
    alt = etree.fromstring(f"""
    <mc:AlternateContent xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006"
      xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"
      xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"
      xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"
      xmlns:pca="http://schemas.microsoft.com/office/powerpoint/2013/contentapp" xmlns:we="{we}">
      <mc:Choice Requires="we pca"><p:graphicFrame>
        <p:nvGraphicFramePr><p:cNvPr id="{pic.shape_id}" name="Interactive demo"/>
          <p:cNvGraphicFramePr/><p:nvPr/></p:nvGraphicFramePr>
        <p:xfrm><a:off x="0" y="0"/><a:ext cx="12192000" cy="6858000"/></p:xfrm>
        <a:graphic><a:graphicData uri="{we}"><we:webextensionref r:id="{rid}"/></a:graphicData></a:graphic>
      </p:graphicFrame></mc:Choice><mc:Fallback/>
    </mc:AlternateContent>""")
    pic.element.addprevious(alt)
    alt.find("{*}Fallback").append(pic.element)


def build(folder):
    content = pages()
    for number, page in enumerate(content, 1):
        (folder / f"{number}.html").write_text(page, encoding="utf-8")
    subprocess.run(["node", str(ROOT / "render.cjs"), str(folder), str(len(content))], check=True)
    guide = html.fromstring((ROOT / "Demo Guide.html").read_text(encoding="utf-8"))
    deck = Presentation()
    deck.slide_width, deck.slide_height = 12192000, 6858000
    deck.core_properties.title = "Ignite 2026 | Foundry member services demo"
    deck.core_properties.author = deck.core_properties.last_modified_by = "Demo team"
    deck.core_properties.created = deck.core_properties.modified = datetime.now(timezone.utc)
    package = deck.part.package
    app = package.part_related_by(RT.EXTENDED_PROPERTIES)
    props = etree.fromstring(app.blob)
    titles = props.find("{*}TitlesOfParts")[0]
    for number in DECK_ORDER:
        page = content[number - 1]
        title = html.fromstring(page).findtext("head/title")
        etree.SubElement(titles, titles[0].tag).text = title
        slide = deck.slides.add_slide(deck.slide_layouts[5])
        slide.shapes.title.text = title
        slide.shapes.title.element.find(".//{*}cNvPr").set("hidden", "1")
        notes = slide.notes_slide.notes_text_frame
        article = guide.get_element_by_id(f"note-{number}")
        for i, line in enumerate(article.findall("p")):
            p = notes.add_paragraph() if i else notes.paragraphs[0]
            p.text = line.text_content()
            p.space_after = Pt(5)
            p.runs[0].font.size = Pt(10 if line.get("class") == "reference" else 14)
            p.runs[0].font.bold = line.get("class") == "cue"
        links = article.findall("div/a")
        if links:
            p = notes.add_paragraph()
            p.font.size = Pt(10)
            p.text = "[Sources]"
            for link in links:
                p.add_run().text = "   "
                run = p.add_run()
                run.text = link.text_content()
                run.hyperlink.address = link.get("href")
        embed(slide, page, number, folder)
    titles.set("size", str(len(titles)))
    props.find("{*}HeadingPairs")[0][-1][0].text = str(len(content))
    props.find("{*}PresentationFormat").text = "Widescreen"
    props.find("{*}Application").text = "python-pptx"
    for field in ("Slides", "Notes"):
        props.find("{*}" + field).text = str(len(content))
    app.blob = etree.tostring(props, encoding="UTF-8", xml_declaration=True)
    thumbnail = io.BytesIO()
    Image.open(folder / "1.png").convert("RGB").resize((400, 225)).save(thumbnail, "JPEG")
    package.part_related_by(RT.THUMBNAIL).blob = thumbnail.getvalue()
    output = folder / DECK.name
    deck.save(output)
    read_blocks(output)
    return output.read_bytes()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        DECK.write_bytes(build(Path(tmp)))
    print(f"Built {DECK.name} with {len(DECK_ORDER)} interactive slides.")
