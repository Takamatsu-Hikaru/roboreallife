"""Assemble the Filament product photographs and their matching Chinese catalogue entries."""

from pathlib import Path

from PIL import Image, ImageDraw
import yaml

from cartons import font
from common import ASSETS, LIBRARY


def contact_sheet(output):
    cards=sorted(LIBRARY.glob("med_*/thumbnail.png"))
    if len(cards)!=12:
        raise ValueError(f"expected 12 accepted thumbnails, found {len(cards)}")
    page=Image.new("RGB",(1520,1052),"#f5f3ea")
    d=ImageDraw.Draw(page)
    d.text((38,27),"药店包装样本",fill="#142f2d",font=font(42,True),anchor="lt")
    d.text((1225,41),"PHARMACY   /   12 SKU",fill="#4a615a",font=font(19,True),anchor="lt")
    d.line((38,91,1482,91),fill="#9aa9a1",width=2)
    for i,p in enumerate(cards):
        x=38+(i%4)*366
        y=112+(i//4)*308
        item=yaml.safe_load((p.parent/"meta.yaml").read_bytes())
        image=Image.open(p).convert("RGB").resize((344,244),Image.Resampling.LANCZOS)
        page.paste(image,(x,y))
        d.text((x,y+254),item["product"]+"   "+item["pack"],fill="#142f2d",font=font(21,True),anchor="lt")
        d.text((x,y+283),item["brand"]+"  ·  "+item["id"].upper(),fill="#5b6b61",font=font(15),anchor="lt")
    output.parent.mkdir(parents=True,exist_ok=True)
    page.save(output)


if __name__=="__main__":
    contact_sheet(ASSETS.parent/"out/S1b/review/cartons.png")
