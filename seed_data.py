"""Seed demo Lost & Found items with PIL placeholder thumbnails into SQLite."""

from __future__ import annotations

import os
from datetime import datetime, timedelta
from typing import Any

from PIL import Image, ImageDraw, ImageFont

import ai_utils
import db
import matching

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
_IS_VERCEL = bool(os.getenv("VERCEL") or os.getenv("VERCEL_ENV"))
UPLOADS_DIR = "/tmp/uploads" if _IS_VERCEL else os.path.join(BASE_DIR, "uploads")

_COLOR_PALETTE: dict[str, tuple[int, int, int]] = {
    "black": (42, 46, 54),
    "blue": (43, 108, 176),
    "silver": (160, 174, 192),
    "red": (197, 48, 48),
    "green": (47, 133, 90),
    "white": (226, 232, 240),
    "brown": (139, 90, 43),
}


def _create_placeholder_image(
    filename: str,
    label: str,
    item_type: str,
    color_name: str,
) -> str:
    os.makedirs(UPLOADS_DIR, exist_ok=True)
    path = os.path.join(UPLOADS_DIR, filename)

    bg = _COLOR_PALETTE.get(color_name.lower(), (74, 85, 104))
    text_color = (26, 32, 44) if color_name.lower() in ("white", "silver") else (255, 255, 255)
    badge_color = (229, 62, 62) if item_type == "lost" else (56, 161, 105)

    img = Image.new("RGB", (360, 240), color=bg)
    draw = ImageDraw.Draw(img)
    draw.rectangle([(8, 8), (351, 231)], outline=(255, 255, 255), width=3)
    draw.rectangle([(18, 18), (112, 48)], fill=badge_color)

    font = ImageFont.load_default()
    draw.text((34, 27), item_type.upper(), fill=(255, 255, 255), font=font)

    words = label.split()
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if len(candidate) <= 24:
            current = candidate
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)

    y = 95
    for line in lines[:4]:
        draw.text((32, y), line, fill=text_color, font=font)
        y += 22

    img.save(path, format="PNG")
    return path


def _build_demo_records() -> list[dict[str, Any]]:
    now = datetime.now().replace(minute=0, second=0, microsecond=0)

    def ts(hours_ago: int) -> str:
        return (now - timedelta(hours=hours_ago)).isoformat(timespec="seconds")

    return [
        # --- 3 Clearly Matching Pairs (6 items) ---
        {
            "type": "lost",
            "reporter_name": "Rahul Verma",
            "contact_email": "rahul.verma@campus.edu",
            "location": "Library",
            "timestamp": ts(5),
            "description": "Black leather bifold wallet lost near the Library reading tables",
            "category": "wallet",
            "color": "black",
            "brand": "Woodland",
            "features": "leather bifold, slightly worn corners",
            "caption": "Black Woodland leather bifold wallet",
            "hidden_detail": None,
            "img_file": "demo_lost_wallet.png",
            "img_label": "Black Leather Wallet",
        },
        {
            "type": "found",
            "reporter_name": "Priya Nair",
            "contact_email": "priya.nair@campus.edu",
            "location": "Library",
            "timestamp": ts(3),
            "description": "Black leather wallet found on second floor desk at Library",
            "category": "wallet",
            "color": "black",
            "brand": "Woodland",
            "features": "leather bifold, slightly worn corners",
            "caption": "Black Woodland leather bifold wallet",
            "hidden_detail": "Contains a student ID card of Rahul and a movie ticket",
            "img_file": "demo_found_wallet.png",
            "img_label": "Black Leather Wallet",
        },
        {
            "type": "lost",
            "reporter_name": "Ananya Singh",
            "contact_email": "ananya.singh@campus.edu",
            "location": "Cafeteria",
            "timestamp": ts(8),
            "description": "Blue Samsung Galaxy smartphone left on a Cafeteria table",
            "category": "phone",
            "color": "blue",
            "brand": "Samsung",
            "features": "blue back case, slight scuff on bottom edge",
            "caption": "Blue Samsung smartphone with protective case",
            "hidden_detail": None,
            "img_file": "demo_lost_phone.png",
            "img_label": "Blue Samsung Phone",
        },
        {
            "type": "found",
            "reporter_name": "Karan Mehta",
            "contact_email": "karan.mehta@campus.edu",
            "location": "Cafeteria",
            "timestamp": ts(6),
            "description": "Blue Samsung phone found near Cafeteria coffee counter",
            "category": "phone",
            "color": "blue",
            "brand": "Samsung",
            "features": "blue back case, slight scuff on bottom edge",
            "caption": "Blue Samsung smartphone with protective case",
            "hidden_detail": "Wallpaper is a dog photo",
            "img_file": "demo_found_phone.png",
            "img_label": "Blue Samsung Phone",
        },
        {
            "type": "lost",
            "reporter_name": "Vikram Patel",
            "contact_email": "vikram.patel@campus.edu",
            "location": "Lab Block",
            "timestamp": ts(10),
            "description": "Silver aluminum laptop left in Lab Block workstation room",
            "category": "laptop",
            "color": "silver",
            "brand": "Apple",
            "features": "silver metal body, small corner ding",
            "caption": "Silver laptop computer in aluminum chassis",
            "hidden_detail": None,
            "img_file": "demo_lost_laptop.png",
            "img_label": "Silver Laptop",
        },
        {
            "type": "found",
            "reporter_name": "Neha Sharma",
            "contact_email": "neha.sharma@campus.edu",
            "location": "Lab Block",
            "timestamp": ts(8),
            "description": "Silver laptop found beside Lab Block bench 4",
            "category": "laptop",
            "color": "silver",
            "brand": "Apple",
            "features": "silver metal body, small corner ding",
            "caption": "Silver laptop computer in aluminum chassis",
            "hidden_detail": 'A "GEN Z" sticker on the lid',
            "img_file": "demo_found_laptop.png",
            "img_label": "Silver Laptop",
        },
        # --- 3 Lost Distractors ---
        {
            "type": "lost",
            "reporter_name": "Meera Joshi",
            "contact_email": "meera.joshi@campus.edu",
            "location": "Main Gate",
            "timestamp": ts(14),
            "description": "Red foldable compact umbrella dropped near Main Gate bus stop",
            "category": "umbrella",
            "color": "red",
            "brand": "unknown",
            "features": "wooden curved handle",
            "caption": "Red compact foldable umbrella",
            "hidden_detail": None,
            "img_file": "demo_lost_umbrella.png",
            "img_label": "Red Umbrella",
        },
        {
            "type": "lost",
            "reporter_name": "Arjun Das",
            "contact_email": "arjun.das@campus.edu",
            "location": "Sports Complex",
            "timestamp": ts(12),
            "description": "Green insulated metal water bottle left by basketball court",
            "category": "water bottle",
            "color": "green",
            "brand": "Yeti",
            "features": "matte green finish, black loop cap",
            "caption": "Green Yeti insulated water bottle",
            "hidden_detail": None,
            "img_file": "demo_lost_bottle.png",
            "img_label": "Green Water Bottle",
        },
        {
            "type": "lost",
            "reporter_name": "Sneha Rao",
            "contact_email": "sneha.rao@campus.edu",
            "location": "Hostel A",
            "timestamp": ts(9),
            "description": "White Apple AirPods charging case lost in Hostel A common room",
            "category": "headphones",
            "color": "white",
            "brand": "Apple",
            "features": "silicone carabiner sleeve",
            "caption": "White Apple AirPods charging case",
            "hidden_detail": None,
            "img_file": "demo_lost_airpods.png",
            "img_label": "White AirPods Case",
        },
        # --- 3 Found Distractors ---
        {
            "type": "found",
            "reporter_name": "Dev Kapoor",
            "contact_email": "dev.kapoor@campus.edu",
            "location": "Parking",
            "timestamp": ts(7),
            "description": "Brown canvas and leather backpack found near Parking bicycle rack",
            "category": "backpack",
            "color": "brown",
            "brand": "Herschel",
            "features": "brass buckles, front zip pocket",
            "caption": "Brown Herschel leather-trimmed backpack",
            "hidden_detail": "Contains a blue spiral notebook inside",
            "img_file": "demo_found_backpack.png",
            "img_label": "Brown Backpack",
        },
        {
            "type": "found",
            "reporter_name": "Tara Bose",
            "contact_email": "tara.bose@campus.edu",
            "location": "Hostel B",
            "timestamp": ts(11),
            "description": "Black Casio digital wristwatch found near Hostel B laundry room",
            "category": "watch",
            "color": "black",
            "brand": "Casio",
            "features": "resin strap, rectangular digital face",
            "caption": "Black Casio digital wristwatch",
            "hidden_detail": "Alarm set to 06:15 AM",
            "img_file": "demo_found_watch.png",
            "img_label": "Black Casio Watch",
        },
        {
            "type": "found",
            "reporter_name": "Rohan Iyer",
            "contact_email": "rohan.iyer@campus.edu",
            "location": "Library",
            "timestamp": ts(4),
            "description": "Blue hardcover algorithms textbook found on Library ground floor",
            "category": "book",
            "color": "blue",
            "brand": "MIT Press",
            "features": "yellow sticky tabs on chapter 4",
            "caption": "Blue hardcover algorithms textbook",
            "hidden_detail": "Owner initials RI penciled inside cover",
            "img_file": "demo_found_book.png",
            "img_label": "Blue Textbook",
        },
    ]


def seed_sample_data(*, reset_first: bool = True) -> dict[str, int]:
    """Populate SQLite with 12 demo items (6 lost, 6 found) and compute initial matches."""
    if reset_first:
        db.reset_db()
    else:
        db.init_db()

    records = _build_demo_records()
    lost_ids: list[int] = []
    inserted = 0

    for rec in records:
        image_path = _create_placeholder_image(
            filename=rec["img_file"],
            label=rec["img_label"],
            item_type=rec["type"],
            color_name=rec["color"],
        )
        semantic_text = " | ".join(
            [
                rec["caption"],
                f"Category: {rec['category']}",
                f"Color: {rec['color']}",
                f"Brand: {rec['brand']}",
                f"Features: {rec['features']}",
            ]
        )
        embedding = ai_utils.embed_text(semantic_text)
        item_id = db.insert_item(
            {
                "type": rec["type"],
                "reporter_name": rec["reporter_name"],
                "contact_email": rec["contact_email"],
                "image_path": image_path,
                "description": rec["description"],
                "timestamp": rec["timestamp"],
                "location": rec["location"],
                "category": rec["category"],
                "color": rec["color"],
                "brand": rec["brand"],
                "features": rec["features"],
                "caption": rec["caption"],
                "hidden_detail": rec["hidden_detail"],
                "embedding_json": embedding,
                "status": "open",
            }
        )
        inserted += 1
        if rec["type"] == "lost":
            lost_ids.append(item_id)

    # Compute initial top matches for the 3 matching pairs (items remain 'open' until verified)
    for lid in lost_ids[:3]:
        matching.find_matches(lid)

    return {"items": inserted, "matches": len(db.get_matches())}


def load_demo_data() -> dict[str, int]:
    """Reset and load the 12-item demo dataset."""
    return seed_sample_data(reset_first=True)


if __name__ == "__main__":
    summary = load_demo_data()
    print(f"Seeded {summary['items']} items and {summary['matches']} matches.")
