"""Seed a polished demo workspace when the studio database has no projects."""

from __future__ import annotations

import logging
from pathlib import Path

from app import db
from app.config import DB_PATH

logger = logging.getLogger("cartoon_studio.demo")

DEMO_CHARACTERS = [
    {
        "name": "Mira",
        "visual_prompt": "small orange fox wearing a teal scarf, bright curious eyes, cinematic 3D cartoon",
        "style_tag": "cinematic 3d",
        "voice_note": "warm, curious, youthful",
    },
    {
        "name": "Pip",
        "visual_prompt": "tiny lantern sprite made of amber glass and firefly light, floating beside Mira",
        "style_tag": "cinematic 3d",
        "voice_note": "soft, chiming, playful",
    },
    {
        "name": "Baker Owl",
        "visual_prompt": "round snowy owl baker in a flour-dusted apron, gold spectacles, gentle smile",
        "style_tag": "cinematic 3d",
        "voice_note": "kind, low, storyteller",
    },
]

DEMO_SCENES = [
    {
        "character_name": "Mira",
        "image_prompt": "Wide shot of Mira the fox on a moonlit rooftop, teal scarf moving in the wind, distant floating bakery lanterns, cinematic 3D",
        "motion_prompt": "slow push-in",
        "dialogue": "The bakery only appears after midnight.",
    },
    {
        "character_name": "Pip",
        "image_prompt": "Close-up of Pip the lantern sprite lighting a brass key above the city tiles, warm rim light, cinematic 3D",
        "motion_prompt": "orbit",
        "dialogue": "Follow the light, and do not look down.",
    },
    {
        "character_name": "Mira",
        "image_prompt": "Mira catching a floating pastry outside the bakery window, powdered sugar sparkle, cinematic 3D",
        "motion_prompt": "slow push-in",
        "dialogue": "I knew the map was real.",
    },
    {
        "character_name": "Baker Owl",
        "image_prompt": "Baker Owl offering Mira a warm loaf inside the floating bakery, lantern glow, cinematic 3D",
        "motion_prompt": "wide shot",
        "dialogue": "Every midnight recipe needs a brave guest.",
    },
]


def seed_demo_workspace(db_path: Path = DB_PATH) -> bool:
    """Create sample characters and a demo episode when no projects exist.

    Returns True when a demo project was created.
    """
    if db.list_projects(db_path=db_path):
        return False

    existing = {character["name"] for character in db.list_characters(db_path=db_path)}
    for character in DEMO_CHARACTERS:
        if character["name"] not in existing:
            db.create_character(**character, db_path=db_path)

    project = db.create_project(
        title="Midnight Bakery",
        idea="A fox follows lantern light to a floating bakery that only appears after midnight.",
        fmt="landscape",
        db_path=db_path,
    )
    db.replace_project_scenes(project["id"], DEMO_SCENES, db_path=db_path)
    logger.info("demo_workspace_seeded", extra={"path": project["id"]})
    return True
